"""
backend/eval/score.py

Scores a lists run against the labels, under the rules of eval/preregistration-v2.md.
Refuses to run unless the pre-registration is committed and unmodified; its commit goes
into every summary and ledger row. No LLM and no Qdrant: lists are already saved.

  cd backend
  uv run python -m eval.score --run eval/runs/<ts>_<label>
      → metrics.jsonl, summary.json, report.md in the run dir + a row in
        eval/retrieval_ledger.jsonl

A second corpus (M4, preregistration-v4.md) is scored on every label file, merged in order:
--qrels repeats; --audit is rule G's round, given once; --spot-audit repeats and is applied after
it. M4c (preregistration-v5.md):

  uv run python -m eval.score --run eval/runs/<ts>_m4c
      --qrels eval/qrels/v2.jsonl --qrels eval/qrels/v2_m4.jsonl --qrels eval/qrels/v2_m4c.jsonl
      --audit eval/qrels/v2_audit2.jsonl --spot-audit eval/qrels/v2_m4_audit.jsonl
      --recheck eval/qrels/v2_m4c_recheck.jsonl     (one command line)

--out writes elsewhere, so re-scoring the M5a baseline leaves its published files as they are.
Scoring refuses to overwrite a record scored on other label files (pass --out instead).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from eval.ir_metrics import (
    SEED,
    bootstrap_ci,
    judged_at_k,
    mrr_at_k,
    ndcg_at_k,
    paired_bootstrap,
    precision_at_k,
    recall_at_k,
)

EVAL_DIR = Path(__file__).resolve().parent
PREREG_REL = "backend/eval/preregistration-v2.md"
PREREG_FILES = (
    PREREG_REL,
    "backend/eval/preregistration-v3.md",  # v3: changes after G failed
    "backend/eval/preregistration-v4.md",  # v4: the M4 corpus under rule C
    "backend/eval/preregistration-v5.md",  # v5: the M4c corpus, rule C + test gate
    "backend/eval/preregistration-v6.md",  # v6: M7a on the holdout, holdout rule + test gate
    "backend/eval/preregistration-v7.md",  # v7: decision model 2 against 1, same pools
)
LEDGER = EVAL_DIR / "retrieval_ledger.jsonl"
KS = (5, 8)
METRICS = {
    "recall": recall_at_k,
    "precision": precision_at_k,
    "ndcg": ndcg_at_k,
    "mrr": mrr_at_k,
    "judged": judged_at_k,
}
RULE_METRIC = "ndcg@8"
H2_MARGIN = -0.02
G_KAPPA = 0.60
RULES = {
    "H1": ("filters_actual", "vector"),
    "H2": ("boost_actual", "filters_actual"),
    "H3": ("rerank_actual", "boost_actual"),
}
HEADLINE = ["recall@8", "ndcg@8", "precision@8", "mrr@8", "judged@8"]


class PreregistrationError(RuntimeError):
    pass


def _git(*args: str) -> str:
    from eval.record import _git as git

    return git(*args)


def preregistration_commit(git=_git, rel: str = PREREG_REL) -> str:
    if not git("ls-files", "--", rel).strip():
        raise PreregistrationError(f"{rel} is not committed: commit it before scoring")
    if git("status", "--porcelain", "--", rel).strip():
        raise PreregistrationError(f"{rel} is modified since its commit")
    return git("log", "-1", "--format=%H", "--", rel).strip()


def preregistration_commits(git=None, files: tuple[str, ...] = PREREG_FILES) -> dict[str, str]:
    """file name → the commit it was read from; every file must be committed and unmodified."""
    git = git or _git
    return {f.rsplit("/", 1)[-1]: preregistration_commit(git, f) for f in files}


def scoring_code(git=None) -> dict:
    """The commit the scoring code ran from, and whether a tracked file under backend/eval
    differed from it (untracked run outputs don't count)."""
    git = git or _git
    status = git("status", "--porcelain", "--untracked-files=no", "--", "backend/eval")
    return {"sha": git("rev-parse", "HEAD"), "dirty": bool(status.strip())}


def out_conflict(out_dir: Path, label_files: dict, default_labels: bool) -> str | None:
    """Why scoring must not write into `out_dir`, or None. A scored record is never overwritten
    by a scoring on other label files. M5a's records predate `label_files`; they were scored on
    the default labels, so only those may re-score them in place."""
    path = out_dir / "summary.json"
    if not path.exists():
        return None
    recorded = json.loads(path.read_text(encoding="utf-8")).get("inputs", {}).get("label_files")
    if (recorded is None and default_labels) or recorded == label_files:
        return None
    return f"{path} was scored on other label files; pass --out <a new dir>"


def label_file_hashes(paths) -> dict[str, str | None]:
    """Repo-relative path → sha256 as git stores it (None if the file is missing)."""
    from eval.sections import committed_sha256, repo_relative

    return {repo_relative(p): committed_sha256(p) for p in paths}


def load_labels(qrels_paths, audit_paths) -> tuple[list[dict], list[dict], list[dict]]:
    """(grader rows, maintainer answers, final labels): every qrels file in order, then the
    maintainer's answers of every audit file in order (a later answer replaces an earlier one)."""
    from eval.audit import merged
    from eval.grade import read_jsonl

    qrels_rows = [r for p in qrels_paths for r in read_jsonl(Path(p))]
    audit_rows = [r for p in audit_paths for r in read_jsonl(Path(p))]
    return qrels_rows, audit_rows, merged(qrels_rows, audit_rows)


def grades_of(labels: list[dict]) -> dict[str, dict[str, int]]:
    """qid → unit → grade; a later label for the same pair wins."""
    grades: dict[str, dict[str, int]] = {}
    for r in labels:
        grades.setdefault(r["qid"], {})[r["unit"]] = r["grade"]
    return grades


def score_rows(lists_rows: list[dict], questions: dict[str, dict], grades: dict) -> list[dict]:
    """One metrics row per question of a lists run."""
    rows = []
    for lr in lists_rows:
        q = questions[lr["qid"]]
        rows.append(
            {
                "qid": q["id"],
                "split": q["split"],
                "kind": q["kind"],
                "tags": q.get("tags", []),
                "intent": (q.get("gold") or {}).get("intent"),
                "metrics": score_question(lr["lists"], grades.get(q["id"], {})),
            }
        )
    return rows


def with_g(report: dict) -> dict:
    """Rule G on an agreement report: the kappa point estimate against G_KAPPA."""
    if report.get("n"):
        return {**report, "G": "pass" if report["kappa"] >= G_KAPPA else "fail"}
    return report


def score_question(lists: dict[str, list], grades: dict[str, int]) -> dict[str, dict]:
    return {
        name: {f"{m}@{k}": fn(units, grades, k) for m, fn in METRICS.items() for k in KS}
        for name, units in lists.items()
    }


# ── verdicts ─────────────────────────────────────────────────────────────────


def h1_verdict(lo: float) -> str:
    return "pass" if lo > 0 else "fail"


def h2_verdict(lo: float, hi: float) -> str:
    if lo > 0:
        return "helps"
    if hi < 0:
        return "hurts"
    if lo > H2_MARGIN:
        return "harmless"
    return "inconclusive"


def h3_verdict(lo: float) -> str:
    return "reopen" if lo > 0 else "stands"


# ── summary ──────────────────────────────────────────────────────────────────


def _ci(values: list[float], n_boot: int, seed: int) -> dict:
    mean, lo, hi = bootstrap_ci(values, n=n_boot, seed=seed)
    return {"mean": mean, "lo": lo, "hi": hi, "n": len(values)}


def _slice(rows: list[dict], n_boot: int, seed: int) -> dict:
    names = sorted({n for r in rows for n in r["metrics"]})
    keys = [f"{m}@{k}" for m in METRICS for k in KS]
    out: dict = {}
    for name in names:
        out[name] = {}
        for key in keys:
            vals = [r["metrics"][name][key] for r in rows if name in r["metrics"]]
            vals = [v for v in vals if v is not None]
            if vals:
                out[name][key] = _ci(vals, n_boot, seed)
    return out


def _paired(rows, a, b, n_boot, seed) -> dict | None:
    if not rows or a not in rows[0]["metrics"] or b not in rows[0]["metrics"]:
        return None
    va = {r["qid"]: r["metrics"][a][RULE_METRIC] for r in rows}
    vb = {r["qid"]: r["metrics"][b][RULE_METRIC] for r in rows}
    shared = [q for q in va if va[q] is not None and vb.get(q) is not None]
    if not shared:
        return None
    diff, lo, hi = paired_bootstrap(va, vb, n=n_boot, seed=seed)
    return {
        "a": a,
        "b": b,
        "metric": RULE_METRIC,
        "diff": diff,
        "lo": lo,
        "hi": hi,
        "n": len(shared),
    }


def summarise(rows: list[dict], n_boot: int = 10_000, seed: int = SEED) -> dict:
    slices: dict = {}
    for split in ("dev", "test", "all"):
        for kind in ("passage", "roster"):
            part = [
                r for r in rows if r["kind"] == kind and (split == "all" or r["split"] == split)
            ]
            if part:
                slices[f"{split}|{kind}"] = _slice(part, n_boot, seed)

    main = [r for r in rows if r["split"] == "dev" and r["kind"] == "passage"]
    rules: dict = {}
    for name, (a, b) in RULES.items():
        res = _paired(main, a, b, n_boot, seed)
        if res is None:
            rules[name] = {"a": a, "b": b, "verdict": "not run"}
            continue
        if name == "H1":
            res["verdict"] = h1_verdict(res["lo"])
        elif name == "H2":
            res["verdict"] = h2_verdict(res["lo"], res["hi"])
        else:
            res["verdict"] = h3_verdict(res["lo"])
        rules[name] = res
    routing_cost = {
        arm: _paired(main, f"{arm}_oracle", f"{arm}_actual", n_boot, seed)
        for arm in ("filters", "boost", "rerank")
    }

    first = (lambda r: next(iter(r["metrics"].values()), {})) if main else None
    excluded = {
        "no_grade_2": sorted(r["qid"] for r in main if first(r).get("recall@8") is None),
        "no_grade_1": sorted(r["qid"] for r in main if first(r).get("ndcg@8") is None),
    }

    passage = [r for r in rows if r["kind"] == "passage"]
    tags: dict = {}
    for tag in sorted({t for r in passage for t in r.get("tags", [])}):
        part = [r for r in passage if tag in r.get("tags", [])]
        tags[tag] = {
            name: _ci(vals, n_boot, seed)
            for name in ("boost_actual", "boost_oracle")
            if (
                vals := [
                    r["metrics"][name][RULE_METRIC]
                    for r in part
                    if name in r["metrics"] and r["metrics"][name][RULE_METRIC] is not None
                ]
            )
        }
    return {
        "slices": slices,
        "rules": rules,
        "routing_cost": routing_cost,
        "excluded": excluded,
        "tags": tags,
    }


# ── report ───────────────────────────────────────────────────────────────────


def _fmt(cell: dict | None) -> str:
    if not cell:
        return "–"
    return f"{cell['mean']:.3f} [{cell['lo']:.3f}, {cell['hi']:.3f}]"


def _rule_line(name: str, r: dict) -> str:
    if r.get("verdict") == "not run":
        return f"| {name} | `{r['a']}` − `{r['b']}` | – | not run |"
    return (
        f"| {name} | `{r['a']}` − `{r['b']}` | {r['diff']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}]"
        f" (n={r['n']}) | **{r['verdict']}** |"
    )


def render_report(s: dict) -> str:
    out = ["# Retrieval evaluation v2", ""]
    if s.get("prereg_commits"):
        files = ", ".join(f"{name} `{sha[:7]}`" for name, sha in s["prereg_commits"].items())
        out.append(f"Pre-registration (eval/): {files}")
    elif s.get("prereg_commit"):
        out.append(f"Pre-registration: `{s['prereg_commit'][:7]}` (eval/preregistration-v2.md)")
    if s.get("run"):
        out.append(f"Run: `{s['run']}`")
    out += ["", "## Grader (rule G)", ""]
    g = s.get("grader") or {}
    if g.get("n"):
        out.append(
            f"Quadratic-weighted kappa {g['kappa']:.2f} [{g['kappa_lo']:.2f}, {g['kappa_hi']:.2f}] "
            f"on {g['n']} audited units → **{g.get('G', '?')}** (threshold {G_KAPPA:.2f})."
        )
        if "raw_agreement" in g:
            per_grade = ", ".join(
                f"{grade}: {'n/a' if v is None else f'{v:.2f}'}"
                for grade, v in g["per_grade"].items()
            )
            out.append(
                f"Raw agreement {g['raw_agreement']:.2f}; reweighted to the pool's grade mix "
                f"{g['reweighted_agreement']:.2f}; per grader grade {per_grade}."
            )
    else:
        out.append("Audit not run: results are unvalidated.")
    for a in s.get("spot_audits") or []:
        if a.get("n"):
            out.append(
                f"Spot audit `{a['file']}`: kappa {a['kappa']:.2f} "
                f"[{a['kappa_lo']:.2f}, {a['kappa_hi']:.2f}] on {a['n']} units (reported; no rule)."
            )
    for c in s.get("self_consistency") or []:
        if c.get("n"):
            out.append(
                f"Self-consistency `{c['file']}`: quadratic kappa {c['kappa']:.2f} "
                f"(exact agreement {c['exact']:.2f}) on {c['n']} re-graded labels."
            )
    for e in s.get("grader_earlier") or []:
        if e.get("n"):
            out.append(
                f"Earlier round `{e['file']}`: kappa {e['kappa']:.2f} "
                f"[{e['kappa_lo']:.2f}, {e['kappa_hi']:.2f}] on {e['n']} units → **{e['G']}** "
                "(not used for the labels; see the pre-registration's amendments)."
            )
    out += [
        "",
        f"## Rules (dev, passage, actual routing, {RULE_METRIC}, paired 95% CI)",
        "",
        "| rule | comparison | difference | verdict |",
        "| --- | --- | --- | --- |",
    ]
    out += [_rule_line(name, r) for name, r in s["rules"].items()]
    for label, key in (
        ("dev passage", "dev|passage"),
        ("test passage", "test|passage"),
        ("dev roster", "dev|roster"),
    ):
        sl = s["slices"].get(key)
        if not sl:
            continue
        out += [
            "",
            f"## {label} (mean [95% CI])",
            "",
            "| list | " + " | ".join(HEADLINE) + " |",
            "|" + " --- |" * (len(HEADLINE) + 1),
        ]
        for name, cells in sl.items():
            out.append(f"| `{name}` | " + " | ".join(_fmt(cells.get(m)) for m in HEADLINE) + " |")
    out += ["", "## Routing cost (oracle − actual, dev passage, nDCG@8; descriptive)", ""]
    for arm, r in s["routing_cost"].items():
        if r:
            out.append(f"- {arm}: {r['diff']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] (n={r['n']})")
    router = s.get("router") or {}
    if router:
        r1 = router.get("repeat_1", {})
        out += ["", "## Router layer (repeat 1)", ""]
        out.append(
            ", ".join(f"{k} {v:.2f}" if isinstance(v, float) else f"{k} {v}" for k, v in r1.items())
        )
        if router.get("flip_rate") is not None:
            out.append(f"Flip rate across repeats: {router['flip_rate']:.2f}")
    out += [
        "",
        "## By tag (passage, both splits, nDCG@8)",
        "",
        "| tag | boost_actual | boost_oracle |",
        "| --- | --- | --- |",
    ]
    for tag, cells in s["tags"].items():
        out.append(
            f"| {tag} | {_fmt(cells.get('boost_actual'))} | {_fmt(cells.get('boost_oracle'))} |"
        )
    ex = s["excluded"]
    out += [
        "",
        "## No answer in the pool (dev passage; corpus-gap signal for M4)",
        "",
        f"- no grade-2 unit ({len(ex['no_grade_2'])}): {', '.join(ex['no_grade_2']) or '–'}",
        f"- no grade ≥ 1 unit ({len(ex['no_grade_1'])}): {', '.join(ex['no_grade_1']) or '–'}",
    ]
    return "\n".join(out) + "\n"


# ── CLI ──────────────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    from eval.audit import AUDIT, EARLIER_AUDITS, agreement
    from eval.grade import QRELS, RECHECK, read_jsonl, self_consistency
    from eval.questionset import SET_V2, load_set
    from eval.record import REPO_ROOT, _write_json
    from eval.routing import read_records, router_layer
    from eval.sections import committed_sha256, repo_relative

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", type=Path, required=True, help="run dir with lists.jsonl")
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument(
        "--qrels",
        type=Path,
        action="append",
        help=f"grader labels, repeatable, merged in order (default {QRELS.name})",
    )
    ap.add_argument(
        "--audit",
        type=Path,
        action="append",
        help=f"rule G's round of the maintainer's answers, given once (default {AUDIT.name})",
    )
    ap.add_argument(
        "--spot-audit",
        type=Path,
        action="append",
        help="a spot audit's answers, repeatable, applied in order after --audit (no rule)",
    )
    ap.add_argument(
        "--earlier-audit",
        type=Path,
        action="append",
        help="answer file of an earlier, superseded round, reported only (default: round 1)",
    )
    ap.add_argument(
        "--recheck",
        type=Path,
        action="append",
        help=f"grader's re-grades, for self-consistency, repeatable (default {RECHECK.name})",
    )
    ap.add_argument("--out", type=Path, help="write the results here (default: the run dir)")
    ap.add_argument("--no-ledger", action="store_true")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles can't print every char
    if args.audit and len(args.audit) > 1:
        print(
            "refusing to score: --audit is rule G's round and is given once; "
            "pass later answer files with --spot-audit"
        )
        return 2

    try:
        prereg_commits = preregistration_commits()
    except PreregistrationError as e:
        print(f"refusing to score: {e}")
        return 2

    qrels_paths = args.qrels or [QRELS]
    audit_paths = [*(args.audit or [AUDIT]), *(args.spot_audit or [])]
    earlier_paths = args.earlier_audit or list(EARLIER_AUDITS)
    recheck_paths = args.recheck or [RECHECK]
    out_dir = args.out or args.run
    label_files = label_file_hashes([*qrels_paths, *audit_paths, *earlier_paths, *recheck_paths])
    default_labels = args.qrels is None and args.audit is None and args.spot_audit is None
    conflict = out_conflict(out_dir, label_files, default_labels)
    if conflict:
        print(f"refusing to score: {conflict}")
        return 2

    manifest = json.loads((args.run / "manifest.json").read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in load_set(args.set)["questions"]}
    qrels_rows, audit_rows, labels = load_labels(qrels_paths, audit_paths)
    rows = score_rows(read_jsonl(args.run / "lists.jsonl"), questions, grades_of(labels))

    summary = summarise(rows)
    summary["prereg_commit"] = prereg = prereg_commits["preregistration-v2.md"]
    summary["prereg_commits"] = prereg_commits
    summary["run"] = args.run.name
    rule_g_round = read_jsonl(audit_paths[0])
    grader = with_g(agreement(qrels_rows, rule_g_round)) if rule_g_round else {"n": 0}
    summary["grader"] = grader
    summary["spot_audits"] = [
        {"file": p.name, **agreement(qrels_rows, read_jsonl(p))}
        for p in audit_paths[1:]
        if read_jsonl(p)
    ]
    summary["grader_earlier"] = [
        {"file": p.name, **with_g(agreement(qrels_rows, read_jsonl(p)))}
        for p in earlier_paths
        if read_jsonl(p)
    ]
    summary["self_consistency"] = [
        {"file": p.name, **self_consistency(qrels_rows, read_jsonl(p))}
        for p in recheck_paths
        if read_jsonl(p)
    ]
    routing_path = Path(manifest["routing"]["path"])
    if not routing_path.is_absolute():
        routing_path = REPO_ROOT / routing_path
    if routing_path.exists():
        summary["router"] = router_layer(read_records(routing_path), list(questions.values()))
    summary["inputs"] = {
        "set_sha256": committed_sha256(args.set),
        "lists_sha256": committed_sha256(args.run / "lists.jsonl"),
        "label_files": label_files,
        "scoring_code": scoring_code(),
        "labels": len(labels),
        "maintainer_labels": sum(1 for r in labels if r["source"] == "maintainer"),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "metrics.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    _write_json(out_dir / "summary.json", summary)
    (out_dir / "report.md").write_text(render_report(summary), encoding="utf-8")
    if not args.no_ledger:
        dev = summary["slices"].get("dev|passage", {})
        ledger_row = {
            "run": args.run.name,
            "out": repo_relative(out_dir),
            "scored_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "git_sha": (manifest.get("system", {}).get("git") or {}).get("sha"),
            "prereg_commit": prereg,
            "prereg_commits": prereg_commits,
            "corpus_points": manifest.get("system", {}).get("corpus", {}).get("points"),
            "G": grader.get("G", "not run"),
            "verdicts": {k: v.get("verdict") for k, v in summary["rules"].items()},
            "dev_passage_ndcg@8": {n: c.get(RULE_METRIC, {}).get("mean") for n, c in dev.items()},
            **summary["inputs"],
        }
        with LEDGER.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ledger_row) + "\n")
    print(render_report(summary))
    print(f"→ {out_dir}  (repo {REPO_ROOT.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
