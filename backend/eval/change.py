"""
backend/eval/change.py

Rule C (eval/preregistration-v2.md; the M4 corpus: preregistration-v4.md): a change to the
corpus or retrieval against a baseline run. Both runs are scored on ONE label set (every qrels
file, then every audit file, merged in order), so they share the nDCG ideal and the Recall
denominator. Population: `dev` passage questions, saved actual routing, the production arm.

Passes when Recall@8 and nDCG@8 are not significantly worse (the paired CI is not entirely
below 0), no point estimate drops by more than 0.02, the target slice improves (all dev passage
questions: nDCG@8's point estimate above the baseline's) and judged@8 >= 0.95 in both runs.
Whether the gain is significant (CI entirely above 0), and the per-intent and DLC slices, are
reported only. Refuses to run unless every pre-registration file is committed and unmodified,
and unless both runs used the same routing, depth and question set (their manifest.json).

v5 (preregistration-v5.md, the M4c corpus) adds a test gate (--test-gate): on `test` passage
questions, neither metric is significantly worse and judged@8 >= 0.95 in both runs. v5 passes
when rule C and the test gate both pass.

v6 (preregistration-v6.md, M7a) judges production against the reranked stack on the fresh
holdout (--holdout): on its passage questions, nDCG@8's paired CI lies above 0, Recall@8 is not
significantly worse and judged@8 >= 0.95 in both runs. The test gate runs on two `v2` runs
(--test-base, --test-new) with their own labels. v6 passes when both pass. The two runs may list
different arms (--base-arm, --new-arm). With the maintainer's audit answers, a read-out of the
audit (agreement, bias, the gain on corrected grades; eval/dm_audit.py's method) is reported,
never deciding.

  cd backend   # each command is one line
  uv run python -m eval.change --base eval/runs/20261203-1652_baseline --new eval/runs/<run>
      --qrels eval/qrels/v2.jsonl --qrels eval/qrels/v2_m4.jsonl
      --audit eval/qrels/v2_audit2.jsonl --audit eval/qrels/v2_m4_audit.jsonl --out <dir>
  # sensitivity check: the same comparison on the grader's labels alone
  uv run python -m eval.change ... --grader-only --out <dir>
  # v5 (M4c): the labels add v2_m4c, and the test gate decides with rule C
  uv run python -m eval.change --base eval/runs/20261203-1652_baseline --new eval/runs/<run>
      --qrels eval/qrels/v2.jsonl --qrels eval/qrels/v2_m4.jsonl --qrels eval/qrels/v2_m4c.jsonl
      --audit eval/qrels/v2_audit2.jsonl --audit eval/qrels/v2_m4_audit.jsonl --test-gate
      --out <dir>
  # v6 (M7a): the holdout rule + the test gate (one command line)
  uv run python -m eval.change --holdout --base <holdout base run> --new <holdout new run>
      --set eval/sets/holdout1.json --qrels eval/qrels/holdout1.jsonl
      --audit eval/qrels/holdout1_audit.jsonl --test-base eval/runs/20261203-1652_baseline
      --test-new <v2 test run> --test-qrels <each v2 labels file> --test-audit <each v2 audit>
      --new-arm rr_fu40_dmyes_p0_actual --out <dir>
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from statistics import fmean

from eval.ir_metrics import SEED, paired_bootstrap

ARM = "boost_actual"
V6_SEED = 20261216  # v6's bootstrap and audit seed (preregistration-v6.md)
C_METRICS = ("recall@8", "ndcg@8")
SLICE_METRIC = "ndcg@8"
DROP_MARGIN = -0.02
JUDGED_MIN = 0.95
CHECK_TEXT = {
    "not_worse": "not significantly worse (paired CI upper bound >= 0, Recall@8 and nDCG@8)",
    "no_drop": f"no point estimate drops by more than {-DROP_MARGIN:.2f}",
    "slice_improves": "the target slice improves (nDCG@8 point estimate above the baseline)",
    "judged": f"judged@8 >= {JUDGED_MIN:.2f} in both runs",
    "gain": "nDCG@8 better (paired CI lower bound > 0)",
    "recall_not_worse": "Recall@8 not significantly worse (paired CI upper bound >= 0)",
}


COMPARED = ("routing", "depth", "question_set")


def comparable(base: dict, new: dict) -> str | None:
    """Why two runs' manifests can't be compared under rule C, or None when they can: both
    must have used the same routing (path, sha256, repeat), depth and question set."""
    for name, manifest in (("base", base), ("new", new)):
        missing = [k for k in COMPARED if k not in manifest]
        if missing:
            return f"the {name} run's manifest has no {', '.join(missing)}"
    for key in ("path", "sha256", "repeat"):
        if base["routing"].get(key) != new["routing"].get(key):
            return f"the runs used different routing ({key})"
    if base["depth"] != new["depth"]:
        return f"the runs listed to different depths ({base['depth']} and {new['depth']})"
    if base["question_set"].get("sha256") != new["question_set"].get("sha256"):
        return "the runs used different question sets (question_set sha256)"
    return None


def _passage(rows: list[dict], split: str) -> dict[str, dict]:
    return {r["qid"]: r for r in rows if r["split"] == split and r["kind"] == "passage"}


def _values(rows: dict[str, dict], key: str, arm: str = ARM) -> dict[str, float | None]:
    return {q: r["metrics"][arm][key] for q, r in rows.items() if arm in r["metrics"]}


def _compare(
    base: dict,
    new: dict,
    key: str,
    n_boot: int,
    seed: int,
    base_arm: str = ARM,
    new_arm: str = ARM,
) -> dict | None:
    """Means over the questions both runs define, and the paired new − base CI."""
    vb, vn = _values(base, key, base_arm), _values(new, key, new_arm)
    shared = sorted(q for q in vb.keys() & vn.keys() if vb[q] is not None and vn[q] is not None)
    if not shared:
        return None
    diff, lo, hi = paired_bootstrap(vn, vb, n=n_boot, seed=seed)
    return {
        "base": fmean(vb[q] for q in shared),
        "new": fmean(vn[q] for q in shared),
        "diff": diff,
        "lo": lo,
        "hi": hi,
        "n": len(shared),
    }


def _mean_judged(rows: dict[str, dict], arm: str = ARM) -> float | None:
    vals = [v for v in _values(rows, "judged@8", arm).values() if v is not None]
    return fmean(vals) if vals else None


def _not_worse(metrics: dict[str, dict]) -> bool:
    return all(m["hi"] >= 0 for m in metrics.values())


def _judged_ok(judged: dict[str, float | None]) -> bool:
    return all(v is not None and v >= JUDGED_MIN for v in judged.values())


def rule_c(
    base_rows: list[dict],
    new_rows: list[dict],
    n_boot: int = 10_000,
    seed: int = SEED,
    base_arm: str = ARM,
    new_arm: str = ARM,
) -> dict:
    """Rule C on two runs' metrics rows (eval.score.score_rows), dev passage questions only."""
    base, new = _passage(base_rows, "dev"), _passage(new_rows, "dev")
    arms = {"base_arm": base_arm, "new_arm": new_arm}
    metrics = {key: _compare(base, new, key, n_boot, seed, **arms) for key in C_METRICS}
    if any(m is None for m in metrics.values()):
        raise ValueError(f"rule C needs dev passage questions scored on {new_arm} in both runs")
    judged = {"base": _mean_judged(base, base_arm), "new": _mean_judged(new, new_arm)}
    target = metrics[SLICE_METRIC]
    checks = {
        "not_worse": _not_worse(metrics),
        "no_drop": all(m["diff"] >= DROP_MARGIN for m in metrics.values()),
        "slice_improves": target["new"] > target["base"],
        "judged": _judged_ok(judged),
    }

    groups: dict[str, set[str]] = {}
    for qid, r in base.items():
        groups.setdefault(f"intent:{r.get('intent') or 'none'}", set()).add(qid)
        if "dlc" in r.get("tags", []):
            groups.setdefault("dlc", set()).add(qid)
    slices = {}
    for name in sorted(groups):
        part = groups[name]
        res = _compare(
            {q: base[q] for q in part},
            {q: new[q] for q in part if q in new},
            SLICE_METRIC,
            n_boot,
            seed,
            **arms,
        )
        if res:
            slices[name] = res

    return {
        "arm": new_arm,
        "arms": {"base": base_arm, "new": new_arm},
        "population": "dev|passage",
        "metrics": metrics,
        "judged": judged,
        "checks": checks,
        "slice_significant": target["lo"] > 0,
        "pass": all(checks.values()),
        "slices": slices,
        "unpaired": sorted(base.keys() ^ new.keys()),
    }


def test_gate(
    base_rows: list[dict],
    new_rows: list[dict],
    n_boot: int = 10_000,
    seed: int = SEED,
    base_arm: str = ARM,
    new_arm: str = ARM,
) -> dict:
    """v5's test gate (also v6's): `test` passage questions, metrics and thresholds as rule C.
    Passes when neither metric is significantly worse and both runs are judged."""
    base, new = _passage(base_rows, "test"), _passage(new_rows, "test")
    metrics = {key: _compare(base, new, key, n_boot, seed, base_arm, new_arm) for key in C_METRICS}
    if any(m is None for m in metrics.values()):
        raise ValueError(
            f"the test gate needs test passage questions scored on {new_arm} in both runs"
        )
    judged = {"base": _mean_judged(base, base_arm), "new": _mean_judged(new, new_arm)}
    checks = {"not_worse": _not_worse(metrics), "judged": _judged_ok(judged)}
    return {
        "arm": new_arm,
        "arms": {"base": base_arm, "new": new_arm},
        "population": "test|passage",
        "metrics": metrics,
        "judged": judged,
        "checks": checks,
        "pass": all(checks.values()),
        "unpaired": sorted(base.keys() ^ new.keys()),
    }


def holdout_rule(
    base_rows: list[dict],
    new_rows: list[dict],
    base_arm: str,
    new_arm: str,
    n_boot: int = 10_000,
    seed: int = V6_SEED,
) -> dict:
    """v6's primary rule on the holdout's passage questions: nDCG@8's paired CI lies above 0,
    Recall@8's upper bound is >= 0, and judged@8 >= 0.95 in both runs."""
    base = {r["qid"]: r for r in base_rows if r["kind"] == "passage"}
    new = {r["qid"]: r for r in new_rows if r["kind"] == "passage"}
    metrics = {key: _compare(base, new, key, n_boot, seed, base_arm, new_arm) for key in C_METRICS}
    if any(m is None for m in metrics.values()):
        raise ValueError(
            f"the holdout rule needs passage questions scored on {base_arm} and {new_arm}"
        )
    judged = {"base": _mean_judged(base, base_arm), "new": _mean_judged(new, new_arm)}
    checks = {
        "gain": metrics["ndcg@8"]["lo"] > 0,
        "recall_not_worse": metrics["recall@8"]["hi"] >= 0,
        "judged": _judged_ok(judged),
    }
    return {
        "arm": new_arm,
        "arms": {"base": base_arm, "new": new_arm},
        "population": "holdout|passage",
        "metrics": metrics,
        "judged": judged,
        "checks": checks,
        "pass": all(checks.values()),
        "unpaired": sorted(base.keys() ^ new.keys()),
    }


def audit_readout(
    base_lists: list[dict],
    new_lists: list[dict],
    base_arm: str,
    new_arm: str,
    questions: dict[str, dict],
    grader_rows: list[dict],
    answers: list[dict],
    k: int = 8,
    n_boot: int = 10_000,
    seed: int = V6_SEED,
) -> dict:
    """Reported only (v6): the maintainer's audit of the pairs in exactly one run's top k, read
    as in the `dev` audit of the decision model (eval/dm_audit.py): agreement with the grader,
    the grader's bias on promoted (new only) against demoted (base only) pairs, and the nDCG@k
    gain on corrected grades (each unaudited pair gets its (side, grader grade) cell's mean)."""
    from eval import dm_audit
    from eval.audit import agreement, discordant_pairs, latest, merged
    from eval.score import grades_of

    side_of = discordant_pairs(base_lists, base_arm, new_lists, new_arm, questions, k=k)
    sides = {
        "promoted": {p for p, s in side_of.items() if s == "new"},
        "demoted": {p for p, s in side_of.items() if s == "base"},
    }
    grader_rows = [r for r in grader_rows if r.get("source") == "grader"]
    grader = {(r["qid"], r["unit"]): r["grade"] for r in grader_rows}
    mine = {p: g for p, g in latest(answers).items() if p in side_of}
    after = grades_of(merged(grader_rows, answers))
    c = dm_audit.cells(mine, sides, grader)
    mix = dm_audit.grade_mix(sides, grader)
    new_by_q = {r["qid"]: r for r in new_lists}
    paired = [  # both runs' lists side by side, in dm_audit's shape (base arm = dm_audit.BASE)
        {
            "qid": r["qid"],
            "lists": {
                dm_audit.BASE: r["lists"][base_arm],
                "new": new_by_q[r["qid"]]["lists"][new_arm],
            },
        }
        for r in base_lists
        if r["qid"] in new_by_q and questions[r["qid"]]["kind"] == "passage"
    ]
    shown = [a for a in answers if (a["qid"], a["unit"]) in side_of]
    corr = dm_audit.corrected_gain(
        paired,
        after,
        sides,
        grader,
        c,
        set(latest(answers)),
        "new",
        k=k,
        n_boot=n_boot,
        seed=seed,
    )
    return {
        "n": len(mine),
        "pairs": {s: len(sides[s]) for s in dm_audit.SIDES},
        "agreement": agreement(grader_rows, shown),
        "maintainer_mean": dm_audit.plain(c, mix),
        "bias": dm_audit._ci(dm_audit.bias_ci(c, mix, n_boot=n_boot, seed=seed)),
        "corrected": dm_audit._ci(corr),
    }


def label_grades(qrels_paths, audit_paths, grader_only: bool = False) -> dict:
    """qid → unit → grade: every qrels file, then (unless grader_only) every audit file."""
    from eval.score import grades_of, load_labels

    return grades_of(load_labels(qrels_paths, [] if grader_only else audit_paths)[2])


# ── report ───────────────────────────────────────────────────────────────────


def _row(name: str, m: dict) -> str:
    return (
        f"| {name} | {m['n']} | {m['base']:.3f} | {m['new']:.3f} | "
        f"{m['diff']:+.3f} [{m['lo']:+.3f}, {m['hi']:+.3f}] |"
    )


def render_change(result: dict) -> str:
    c = result["rule_c"]
    labels = (
        "grader-only (sensitivity check)"
        if result["labels"] == "grader-only"
        else "audited (the maintainer's audit grades replace the grader's)"
    )
    out = [f"# Rule C: `{result['new']}` against `{result['base']}`", ""]
    if result.get("prereg_commits"):
        files = ", ".join(f"{n} `{sha[:7]}`" for n, sha in result["prereg_commits"].items())
        out.append(f"Pre-registration (eval/): {files}")
    out += [
        f"Labels: {labels}",
        f"Population: dev passage questions, saved actual routing, arm `{c['arm']}`.",
        "",
        "| metric | n | base | new | new − base [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ]
    out += [_row(name, m) for name, m in c["metrics"].items()]
    j = c["judged"]
    fmt = lambda v: "–" if v is None else f"{v:.3f}"  # noqa: E731
    out += ["", f"judged@8: base {fmt(j['base'])}, new {fmt(j['new'])}", ""]
    out += ["| check | result |", "| --- | --- |"]
    out += [f"| {CHECK_TEXT[k]} | {'pass' if v else 'fail'} |" for k, v in c["checks"].items()]
    out += [
        "",
        "Significant gain (nDCG@8 paired CI entirely above 0; reported only): "
        + ("yes" if c["slice_significant"] else "no"),
        "",
        f"**Rule C: {'pass' if c['pass'] else 'fail'}**",
    ]
    if c["unpaired"]:
        out += ["", f"Questions in only one run: {', '.join(c['unpaired'])}"]
    if "test_gate" in result:
        g = result["test_gate"]
        out += [
            "",
            "## Test gate (v5)",
            "",
            "Population: test passage questions, same routing and arm.",
            "",
            "| metric | n | base | new | new − base [95% CI] |",
            "| --- | --- | --- | --- | --- |",
        ]
        out += [_row(name, m) for name, m in g["metrics"].items()]
        gj = g["judged"]
        out += ["", f"judged@8: base {fmt(gj['base'])}, new {fmt(gj['new'])}", ""]
        out += ["| check | result |", "| --- | --- |"]
        out += [f"| {CHECK_TEXT[k]} | {'pass' if v else 'fail'} |" for k, v in g["checks"].items()]
        if g["unpaired"]:
            out += ["", f"Questions in only one run: {', '.join(g['unpaired'])}"]
        out += [
            "",
            f"**v5: {'pass' if result['verdict']['pass'] else 'fail'}** (rule C and the test gate)",
        ]
    out += [
        "",
        "## Slices (nDCG@8; reported only)",
        "",
        "| slice | n | base | new | new − base [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ]
    out += [_row(name, m) for name, m in c["slices"].items()]
    return "\n".join(out) + "\n"


def _rule_block(g: dict, title: str, population: str) -> list[str]:
    fmt = lambda v: "–" if v is None else f"{v:.3f}"  # noqa: E731
    out = [
        "",
        f"## {title}",
        "",
        f"Population: {population}; arms `{g['arms']['base']}` (base) and `{g['arms']['new']}`.",
        "",
        "| metric | n | base | new | new − base [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ]
    out += [_row(name, m) for name, m in g["metrics"].items()]
    j = g["judged"]
    out += ["", f"judged@8: base {fmt(j['base'])}, new {fmt(j['new'])}", ""]
    out += ["| check | result |", "| --- | --- |"]
    out += [f"| {CHECK_TEXT[k]} | {'pass' if v else 'fail'} |" for k, v in g["checks"].items()]
    if g["unpaired"]:
        out += ["", f"Questions in only one run: {', '.join(g['unpaired'])}"]
    return out


def render_v6(result: dict) -> str:
    labels = (
        "grader-only (sensitivity check)"
        if result["labels"] == "grader-only"
        else "audited (the maintainer's audit grades replace the grader's)"
    )
    files = ", ".join(f"{n} `{sha[:7]}`" for n, sha in result["prereg_commits"].items())
    out = [
        f"# v6: `{result['new']}` against `{result['base']}` on the holdout",
        "",
        f"Pre-registration (eval/): {files}",
        f"Labels: {labels}. Bootstrap seed {result['seed']}.",
    ]
    out += _rule_block(result["holdout"], "Holdout rule (v6)", "holdout passage questions")
    out += _rule_block(
        result["test_gate"],
        "Test gate (v6)",
        f"`v2` test passage questions (`{result['test_base']}` against `{result['test_new']}`)",
    )
    out += [
        "",
        f"**v6: {'pass' if result['verdict']['pass'] else 'fail'}** (holdout rule and test gate)",
    ]
    r = result.get("audit_readout")
    if r:
        ci = lambda t: f"{t['point']:+.3f} [{t['lo']:+.3f}, {t['hi']:+.3f}]"  # noqa: E731
        a = r["agreement"]
        kappa = (
            f"{a['kappa']:.3f} [{a['kappa_lo']:.3f}, {a['kappa_hi']:.3f}]" if a.get("n") else "–"
        )
        out += [
            "",
            "## Maintainer's audit (reported only)",
            "",
            f"Audited pairs: {r['n']} (in exactly one top 8: promoted {r['pairs']['promoted']}, "
            f"demoted {r['pairs']['demoted']}).",
            f"- Agreement with the grader: kappa {kappa}",
            f"- Grader bias, promoted minus demoted: {ci(r['bias'])}",
            f"- nDCG@8 gain on corrected grades: {ci(r['corrected'])}",
        ]
    return "\n".join(out) + "\n"


# ── CLI ──────────────────────────────────────────────────────────────────────


def _manifest(run: Path) -> dict:
    path = run / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _main_v6(args, prereg_commits: dict) -> int:
    """v6: the holdout rule on --base/--new, the test gate on --test-base/--test-new."""
    from eval import score
    from eval.audit import AUDIT
    from eval.grade import read_jsonl
    from eval.questionset import load_set
    from eval.record import _write_json
    from eval.sections import committed_sha256

    if not (args.test_base and args.test_new and args.test_qrels and args.qrels):
        print("refusing: v6 needs --qrels, --test-base, --test-new and --test-qrels")
        return 2
    pairs = {"holdout": (args.base, args.new), "test": (args.test_base, args.test_new)}
    manifests = {name: [_manifest(p) for p in runs] for name, runs in pairs.items()}
    for name, (base_m, new_m) in manifests.items():
        reason = comparable(base_m, new_m)
        if reason:
            print(f"refusing to compare the {name} runs: {reason}")
            return 2

    audit_paths = [] if args.grader_only else (args.audit or [])
    test_audits = [] if args.grader_only else (args.test_audit or [AUDIT])
    labels = {"holdout": (args.qrels, audit_paths), "test": (args.test_qrels, test_audits)}
    sets = {"holdout": args.set, "test": args.test_set}
    questions = {n: {q["id"]: q for q in load_set(sets[n])["questions"]} for n in pairs}
    lists = {n: [read_jsonl(p / "lists.jsonl") for p in runs] for n, runs in pairs.items()}
    scored = {}
    for name in pairs:
        grades = label_grades(*labels[name])
        scored[name] = [score.score_rows(rows, questions[name], grades) for rows in lists[name]]
    arms = {"base_arm": args.base_arm, "new_arm": args.new_arm}
    holdout = holdout_rule(*scored["holdout"], **arms)
    gate = test_gate(*scored["test"], seed=V6_SEED, **arms)
    result = {
        "base": args.base.name,
        "new": args.new.name,
        "test_base": args.test_base.name,
        "test_new": args.test_new.name,
        "labels": "grader-only" if args.grader_only else "audited",
        "seed": V6_SEED,
        "scored_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "prereg_commits": prereg_commits,
        "holdout": holdout,
        "test_gate": gate,
        "verdict": {"rule": "v6", "pass": holdout["pass"] and gate["pass"]},
        "inputs": {
            "set_sha256": committed_sha256(args.set),
            "test_set_sha256": committed_sha256(args.test_set),
            **{
                f"{name}_lists_sha256": [committed_sha256(p / "lists.jsonl") for p in runs]
                for name, runs in pairs.items()
            },
            "label_files": score.label_file_hashes([*args.qrels, *audit_paths]),
            "test_label_files": score.label_file_hashes([*args.test_qrels, *test_audits]),
            "scoring_code": score.scoring_code(),
            "routing": manifests["holdout"][0]["routing"],
            "test_routing": manifests["test"][0]["routing"],
            "depth": manifests["holdout"][0]["depth"],
        },
    }
    answers = [r for p in audit_paths for r in read_jsonl(p)]
    if answers:
        result["audit_readout"] = audit_readout(
            *lists["holdout"],
            args.base_arm,
            args.new_arm,
            questions["holdout"],
            [r for p in args.qrels for r in read_jsonl(p)],
            answers,
        )
    args.out.mkdir(parents=True, exist_ok=True)
    _write_json(args.out / "change.json", result)
    text = render_v6(result)
    (args.out / "change.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    from eval import score
    from eval.audit import AUDIT
    from eval.grade import QRELS, read_jsonl
    from eval.questionset import SET_V2, load_set
    from eval.record import _write_json
    from eval.sections import committed_sha256

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--base", type=Path, required=True, help="baseline run dir (lists.jsonl)")
    ap.add_argument("--new", type=Path, required=True, help="new run dir (lists.jsonl)")
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument("--qrels", type=Path, action="append", help="repeatable, merged in order")
    ap.add_argument("--audit", type=Path, action="append", help="repeatable, applied in order")
    ap.add_argument("--grader-only", action="store_true", help="ignore every audit file")
    ap.add_argument("--test-gate", action="store_true", help="add v5's test gate and verdict")
    ap.add_argument("--holdout", action="store_true", help="v6: --base/--new are holdout runs")
    ap.add_argument("--base-arm", default=ARM, help=f"the base run's arm (default {ARM})")
    ap.add_argument("--new-arm", default=ARM, help=f"the new run's arm (default {ARM})")
    ap.add_argument("--test-base", type=Path, help="v6 test gate: the base `v2` run")
    ap.add_argument("--test-new", type=Path, help="v6 test gate: the new `v2` run")
    ap.add_argument("--test-set", type=Path, default=SET_V2)
    ap.add_argument("--test-qrels", type=Path, action="append", help="v6 test gate labels")
    ap.add_argument("--test-audit", type=Path, action="append", help="v6 test gate audits")
    ap.add_argument("--out", type=Path, required=True, help="writes change.json + change.md")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles can't print every char

    try:
        prereg_commits = score.preregistration_commits()
    except score.PreregistrationError as e:
        print(f"refusing to score: {e}")
        return 2

    if args.holdout:
        return _main_v6(args, prereg_commits)

    manifests = [_manifest(path) for path in (args.base, args.new)]
    reason = comparable(*manifests)
    if reason:
        print(f"refusing to compare: {reason}")
        return 2

    qrels_paths = args.qrels or [QRELS]
    audit_paths = [] if args.grader_only else (args.audit or [AUDIT])
    questions = {q["id"]: q for q in load_set(args.set)["questions"]}
    grades = label_grades(qrels_paths, audit_paths)
    runs = {
        name: score.score_rows(read_jsonl(path / "lists.jsonl"), questions, grades)
        for name, path in (("base", args.base), ("new", args.new))
    }
    arms = {"base_arm": args.base_arm, "new_arm": args.new_arm}
    result = {
        "base": args.base.name,
        "new": args.new.name,
        "labels": "grader-only" if args.grader_only else "audited",
        "scored_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "prereg_commits": prereg_commits,
        "rule_c": rule_c(runs["base"], runs["new"], **arms),
        "inputs": {
            "set_sha256": committed_sha256(args.set),
            "base_lists_sha256": committed_sha256(args.base / "lists.jsonl"),
            "new_lists_sha256": committed_sha256(args.new / "lists.jsonl"),
            "label_files": score.label_file_hashes([*qrels_paths, *audit_paths]),
            "scoring_code": score.scoring_code(),
            "routing": manifests[0]["routing"],
            "depth": manifests[0]["depth"],
        },
    }
    if args.test_gate:
        result["test_gate"] = test_gate(runs["base"], runs["new"], **arms)
        passed = result["rule_c"]["pass"] and result["test_gate"]["pass"]
        result["verdict"] = {"rule": "v5", "pass": passed}
    args.out.mkdir(parents=True, exist_ok=True)
    _write_json(args.out / "change.json", result)
    text = render_change(result)
    (args.out / "change.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
