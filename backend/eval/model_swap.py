"""
backend/eval/model_swap.py

One decision model against another on the same pools (eval/preregistration-v7.md): does
gemini-decision-2 rank the passages better than gemini-decision-1, which serves today?

Both lists come from the same `eval.decision_rerank --models …` runs, so the question, the
routing, the pool and the request are the same and only the model id differs. The population is
every passage question of `v2` (dev, test) and `holdout1`, together; each set is also shown.

  draw    the maintainer's blind yes/no audit: half from the pairs only in the new model's
          top 8, half from the pairs only in the old one's, never a pair already audited. The
          frozen items file holds (qid, unit) pairs only: no side, no grade.
  score   the rule, on the final labels; refuses while an audit item is unanswered or a
          pre-registration file is uncommitted. The same rule on the grader's labels alone, the
          audit's agreement, decision 1 against its own earlier run and the latency are
          reported, never deciding.

  cd backend   # each command is one line
  uv run python -m eval.model_swap draw --run dev=<run> --run test=<run> --run holdout=<run>
  uv run --with streamlit==1.68.0 streamlit run eval/audit_app.py -- --yes-no
      --set eval/sets/v2.json --set eval/sets/holdout1.json --payloads <m7a payloads>
      --items eval/qrels/m7b_audit_items.json --out eval/qrels/m7b_audit.jsonl
  uv run python -m eval.model_swap score --run dev=<run> … --earlier dev=<M7a's run> …
      --out eval/runs/<ts>_m7b_swap
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from eval.audit import audited, load_items
from eval.change import C_METRICS, DROP_MARGIN, _compare, _judged_ok, _mean_judged
from eval.decision_rerank import arm_name, score_key
from eval.dm_audit import SIDES, disagreements, draw
from eval.grade import QRELS, read_jsonl

BASE_MODEL, NEW_MODEL = "gemini-decision-1", "gemini-decision-2"
BASE_ARM, NEW_ARM = (arm_name("fu40", m, "yes") for m in (BASE_MODEL, NEW_MODEL))
V7_SEED = 20261223
N_AUDIT = 60
ITEMS = QRELS.with_name("m7b_audit_items.json")
ANSWERS = QRELS.with_name("m7b_audit.jsonl")
LABELS = tuple(
    QRELS.with_name(f"{n}.jsonl")
    for n in (
        *("v2", "v2_m4", "v2_m4c", "v2_m7a", "v2_m7a_dm", "v2_m7b"),
        *("holdout1", "holdout1_m7b"),
    )
)
AUDITS = tuple(
    QRELS.with_name(f"{n}.jsonl")
    for n in ("v2_audit2", "v2_m4_audit", "v2_m7a_dm_audit", "holdout1_audit")
)
EARLIER_ROUNDS = (QRELS.with_name("v2_audit.jsonl"), *AUDITS)  # every pair ever shown
SET_FILES = ("v2.json", "holdout1.json")

Pair = tuple[str, str]


def prereg_commits() -> dict[str, str]:
    from eval.score import preregistration_commits

    return preregistration_commits()


# ── the rule ─────────────────────────────────────────────────────────────────


def _metrics(rows: dict[str, dict], n_boot: int, seed: int) -> dict:
    return {k: _compare(rows, rows, k, n_boot, seed, BASE_ARM, NEW_ARM) for k in C_METRICS}


def _counts(rows: dict[str, dict]) -> dict[str, int]:
    out = {"better": 0, "worse": 0, "same": 0}
    for r in rows.values():
        a, b = (r["metrics"][arm]["ndcg@8"] for arm in (NEW_ARM, BASE_ARM))
        if a is not None and b is not None:
            out["same" if abs(a - b) < 1e-9 else "better" if a > b else "worse"] += 1
    return out


def swap_rule(rows: list[dict], n_boot: int = 10_000, seed: int = V7_SEED) -> dict:
    """The quality half of v7 on metrics rows (eval.score.score_rows + "set"): `better`,
    `level` (too close to call, a loss over 0.02 nDCG@8 ruled out), `keep`, or `not judged`."""
    passage = {r["qid"]: r for r in rows if r["kind"] == "passage"}
    metrics = _metrics(passage, n_boot, seed)
    if any(m is None for m in metrics.values()):
        raise ValueError(f"v7 needs passage questions scored on {BASE_ARM} and {NEW_ARM}")
    judged = {
        "base": _mean_judged(passage, BASE_ARM),
        "new": _mean_judged(passage, NEW_ARM),
    }
    checks = {
        "gain": metrics["ndcg@8"]["lo"] > 0,
        "loss_ruled_out": metrics["ndcg@8"]["lo"] > DROP_MARGIN,
        "recall_not_worse": metrics["recall@8"]["hi"] >= 0,
        "judged": _judged_ok(judged),
    }
    if not checks["judged"]:
        quality = "not judged"
    elif not checks["recall_not_worse"] or not checks["loss_ruled_out"]:
        quality = "keep"
    else:
        quality = "better" if checks["gain"] else "level"
    groups: dict[str, dict[str, dict]] = {}
    for qid, r in passage.items():
        groups.setdefault(r["set"], {})[qid] = r
    return {
        "arms": {"base": BASE_ARM, "new": NEW_ARM},
        "quality": quality,
        "checks": checks,
        "metrics": metrics,
        "judged": judged,
        "counts": _counts(passage),
        "by_set": {name: _metrics(part, n_boot, seed) for name, part in groups.items()},
    }


# ── the maintainer's yes/no audit ────────────────────────────────────────────


def _said(answers: list[dict]) -> dict[Pair, bool]:
    """(qid, unit) → the last yes/no answer; a later skip withdraws it."""
    out: dict[Pair, bool | None] = {}
    for r in answers:
        out[(r["qid"], r["unit"])] = None if r.get("skip") else r["yes"]
    return {p: v for p, v in out.items() if v is not None}


def with_answers(labels: list[dict], answers: list[dict]) -> list[dict]:
    """Final labels. The question asked is the rubric's line for a 2, so "yes" makes a pair a 2
    and "no" takes a 2 down to 1; "no" on a 0 or 1 agrees with the grader and changes nothing."""
    said = _said(answers)
    out = []
    for r in labels:
        pair = (r["qid"], r["unit"])
        if pair in said:
            grade = 2 if said[pair] else min(r["grade"], 1)
            r = {**r, "grader_grade": r["grade"], "grade": grade, "source": "maintainer"}
        out.append(r)
    return out


def _pair_sides(lists_rows: list[dict], questions: dict[str, dict]) -> dict[str, set[Pair]]:
    """promoted: only in the new model's top 8; demoted: only in the old one's."""
    rows = [r for r in lists_rows if questions[r["qid"]]["kind"] == "passage"]
    return disagreements(rows, arms=(NEW_ARM,), base=BASE_ARM)


def draw_items(
    lists_rows: list[dict],
    questions: dict[str, dict],
    labels: list[dict],
    exclude: set | frozenset = frozenset(),
    n: int = N_AUDIT,
    seed: int = V7_SEED,
) -> list[Pair]:
    """Half from each side, each half spread over the grader's grades, in a shuffled order."""
    return draw(labels, _pair_sides(lists_rows, questions), n=n, seed=seed, exclude=exclude)


def open_items(items: list[Pair], answers: list[dict]) -> list[Pair]:
    """The items never answered (a skip counts as an answer)."""
    seen = {(r["qid"], r["unit"]) for r in answers}
    return [p for p in items if p not in seen]


def audit_readout(labels: list[dict], answers: list[dict], sides: dict[str, set[Pair]]) -> dict:
    """Per side: pairs answered, the maintainer's and the grader's yes (grade 2), agreement."""
    grader = {(r["qid"], r["unit"]): r["grade"] == 2 for r in labels if r["source"] == "grader"}
    said = _said(answers)
    out = {}
    for side in SIDES:
        pairs = sorted(p for p in sides[side] if p in said and p in grader)
        out[side] = {
            "n": len(pairs),
            "yes": sum(said[p] for p in pairs),
            "grader_yes": sum(grader[p] for p in pairs),
            "agree": sum(said[p] == grader[p] for p in pairs),
        }
    return out


# ── latency (reported; the VM decides) ───────────────────────────────────────


def _percentiles(ms: list[int]) -> dict:
    """Nearest-rank p50 / p95 and max."""
    s = sorted(ms)
    at = lambda p: s[max(int(np.ceil(p * len(s))) - 1, 0)]  # noqa: E731
    return {"p50": at(0.5), "p95": at(0.95), "max": s[-1]}


def latency(score_rows: list[dict], n_boot: int = 10_000, seed: int = V7_SEED) -> dict:
    """The two models' call times on the questions both answered, and the median of the
    per-question differences (new - base) with its bootstrap interval."""
    by_model: dict[str, dict[Pair, dict]] = {BASE_MODEL: {}, NEW_MODEL: {}}
    for r in score_rows:
        qid, pool, model = score_key(r)
        if model in by_model:
            by_model[model][(qid, pool)] = r
    keys = sorted(by_model[BASE_MODEL].keys() & by_model[NEW_MODEL].keys())
    if not keys:
        return {"n": 0}
    ms = {m: [sum(rows[k]["ms"]) for k in keys] for m, rows in by_model.items()}
    diffs = np.array(ms[NEW_MODEL]) - np.array(ms[BASE_MODEL])
    rng = np.random.default_rng(seed)
    reps = np.median(diffs[rng.integers(0, len(diffs), size=(n_boot, len(diffs)))], axis=1)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    retries = {}
    for m, rows in by_model.items():
        total: collections.Counter = collections.Counter()
        for k in keys:
            total.update(rows[k].get("retries") or {})
        retries[m] = dict(total)
    return {
        "n": len(keys),
        **{m: _percentiles(v) for m, v in ms.items()},
        "median_diff": {"point": float(np.median(diffs)), "lo": float(lo), "hi": float(hi)},
        "retries": retries,
    }


# ── decision 1 against its own earlier run (reported) ────────────────────────


def repeatability(earlier: list[dict], now: list[dict], n_boot: int = 10_000) -> dict:
    """How far the same model moves between two runs: metrics rows of both, today's arm."""
    then = {r["qid"]: r for r in earlier if r["kind"] == "passage"}
    today = {r["qid"]: r for r in now if r["kind"] == "passage"}
    return {k: _compare(then, today, k, n_boot, V7_SEED, BASE_ARM, BASE_ARM) for k in C_METRICS}


# ── report ───────────────────────────────────────────────────────────────────

QUALITY_TEXT = {
    "better": "clearly better: switch if the VM check stays within the 2 s limit",
    "level": "too close to call, a loss over 0.02 ruled out: switch only if also faster on the VM",
    "keep": "keep gemini-decision-1",
    "not judged": "no verdict: judged@8 is under 0.95",
}


def _row(name: str, m: dict | None) -> str:
    if m is None:
        return f"| {name} | 0 | - | - | - |"
    return (
        f"| {name} | {m['n']} | {m['base']:.3f} | {m['new']:.3f} | "
        f"{m['diff']:+.3f} [{m['lo']:+.3f}, {m['hi']:+.3f}] |"
    )


def _verdict_block(title: str, r: dict) -> list[str]:
    head = ["| metric | n | decision 1 | decision 2 | difference [95% CI] |"]
    head.append("| --- | --- | --- | --- | --- |")
    out = ["", f"## {title}", "", *head]
    out += [_row(k, m) for k, m in r["metrics"].items()]
    for name, metrics in r["by_set"].items():
        out += [_row(f"{k}, {name} only", m) for k, m in metrics.items()]
    c, j = r["counts"], r["judged"]
    out += [
        "",
        f"nDCG@8 per question: decision 2 higher on {c['better']}, lower on {c['worse']}, "
        f"equal on {c['same']}. judged@8: {j['base']:.3f} and {j['new']:.3f}.",
        "",
        *(f"- {k}: {'yes' if v else 'no'}" for k, v in r["checks"].items()),
        "",
        f"**Quality: {r['quality']}** ({QUALITY_TEXT[r['quality']]})",
    ]
    return out


def render(result: dict) -> str:
    files = ", ".join(f"{n} `{sha[:7]}`" for n, sha in result["prereg_commits"].items())
    out = [
        "# v7: gemini-decision-2 against gemini-decision-1 on the same pools",
        "",
        f"Pre-registration (eval/): {files}",
        f"Runs: {', '.join(f'{k} `{v}`' for k, v in result['runs'].items())}. "
        f"Seed {result['seed']}.",
    ]
    out += _verdict_block("Primary: the maintainer's answers applied", result["primary"])
    out += _verdict_block("Sensitivity check: the grader's labels alone", result["grader_only"])
    out += ["", "## The yes/no audit (reported)", ""]
    for side, name in (("promoted", "only in decision 2's"), ("demoted", "only in decision 1's")):
        a = result["audit"][side]
        out.append(
            f"- Pairs {name} top 8: {a['n']} answered, yes on {a['yes']} "
            f"(the grader: {a['grader_yes']}), agreement on {a['agree']}"
        )
    if result.get("repeatability"):
        out += ["", "## Decision 1 today against its M7a run (reported)", ""]
        out += ["| metric | n | then | today | difference [95% CI] |"]
        out += ["| --- | --- | --- | --- | --- |"]
        out += [_row(k, m) for k, m in result["repeatability"].items()]
    lat = result["latency"]
    if lat["n"]:
        out += ["", f"## Laptop latency, {lat['n']} questions (reported)", ""]
        out += ["| model | p50 | p95 | max | failed tries |", "| --- | --- | --- | --- | --- |"]
        for m in (BASE_MODEL, NEW_MODEL):
            v = lat[m]
            out.append(
                f"| {m} | {v['p50']} ms | {v['p95']} ms | {v['max']} ms | "
                f"{lat['retries'][m] or 'none'} |"
            )
        d = lat["median_diff"]
        out += [
            "",
            f"Median per-question difference (2 - 1): {d['point']:+.0f} ms "
            f"[{d['lo']:+.0f}, {d['hi']:+.0f}]",
        ]
    return "\n".join(out) + "\n"


# ── CLI ──────────────────────────────────────────────────────────────────────


def _named(text: str) -> tuple[str, Path]:
    name, sep, path = text.partition("=")
    if not sep:
        raise argparse.ArgumentTypeError(f"{text!r}: expected <set name>=<run folder>")
    return name, Path(path)


def _questions() -> dict[str, dict]:
    from eval.questionset import SET_V2, load_set

    return {q["id"]: q for f in SET_FILES for q in load_set(SET_V2.with_name(f))["questions"]}


def _lists(runs: dict[str, Path]) -> dict[str, list[dict]]:
    return {name: read_jsonl(path / "lists.jsonl") for name, path in runs.items()}


def _scored(lists: dict[str, list[dict]], questions: dict, grades: dict) -> list[dict]:
    from eval.score import score_rows

    return [
        {**r, "set": name}
        for name, rows in lists.items()
        for r in score_rows(rows, questions, grades)
    ]


def _labels(audits) -> list[dict]:
    from eval.score import load_labels

    return load_labels(LABELS, audits)[2]


def _draw(args) -> int:
    if args.items.exists():
        print(f"refusing: {args.items} exists, the sample is frozen once drawn")
        return 2
    questions = _questions()
    rows = [r for part in _lists(dict(args.run)).values() for r in part]
    labels = _labels([])
    sides = _pair_sides(rows, questions)
    known = {(r["qid"], r["unit"]) for r in labels}
    if missing := set().union(*sides.values()) - known:
        print(f"refusing: {len(missing)} pairs in the top 8s are not graded yet")
        return 2
    exclude = audited(EARLIER_ROUNDS)
    items = draw_items(rows, questions, labels, exclude, n=args.n)
    body = {
        "kind": "m7b-yes-no-audit-sample",
        "runs": {name: path.name for name, path in args.run},
        "arms": {"base": BASE_ARM, "new": NEW_ARM},
        "n": len(items),
        "seed": V7_SEED,
        "items": [list(p) for p in items],
    }
    args.items.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    counts = {s: len(sides[s]) for s in SIDES}
    done = {s: len(sides[s] & exclude) for s in SIDES}
    print(json.dumps({"pairs": counts, "already_audited": done, "drawn": len(items)}))
    return 0


def _score(args) -> int:
    from eval.record import _write_json
    from eval.score import grades_of, label_file_hashes, scoring_code
    from eval.sections import committed_sha256

    commits = prereg_commits()
    items = load_items(args.items)
    answers = read_jsonl(args.answers)
    if still := open_items(items, answers):
        print(f"refusing: {len(still)} of {len(items)} audit items are not answered yet")
        return 2
    runs = dict(args.run)
    if set(runs) != {"dev", "test", "holdout"}:
        print("refusing: v7 is scored on the dev, test and holdout runs together (--run)")
        return 2
    questions = _questions()
    lists = _lists(runs)
    raw = _labels([])
    grades = grades_of(with_answers(_labels(AUDITS), answers))
    scored = _scored(lists, questions, grades)
    result = {
        "rule": "v7",
        "runs": {name: path.name for name, path in runs.items()},
        "seed": V7_SEED,
        "scored_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "prereg_commits": commits,
        "primary": swap_rule(scored),
        "grader_only": swap_rule(_scored(lists, questions, grades_of(raw))),
        "audit": audit_readout(
            raw, answers, _pair_sides([r for part in lists.values() for r in part], questions)
        ),
        "latency": latency([r for p in runs.values() for r in read_jsonl(p / "dm_scores.jsonl")]),
        "inputs": {
            "lists_sha256": {n: committed_sha256(p / "lists.jsonl") for n, p in runs.items()},
            "label_files": label_file_hashes([*LABELS, *AUDITS, args.items, args.answers]),
            "scoring_code": scoring_code(),
        },
    }
    if args.earlier:
        earlier = _scored(_lists(dict(args.earlier)), questions, grades)
        result["repeatability"] = repeatability(earlier, scored)
        result["earlier_runs"] = {name: path.name for name, path in args.earlier}
    args.out.mkdir(parents=True, exist_ok=True)
    _write_json(args.out / "swap.json", result)
    text = render(result)
    (args.out / "swap.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("draw", "score"):
        p = sub.add_parser(name)
        p.add_argument("--run", type=_named, action="append", default=[], help="<set>=<folder>")
        p.add_argument("--items", type=Path, default=ITEMS)
    sub.choices["draw"].add_argument("--n", type=int, default=N_AUDIT)
    p = sub.choices["score"]
    p.add_argument("--answers", type=Path, default=ANSWERS)
    p.add_argument("--earlier", type=_named, action="append", default=[], help="M7a's DM runs")
    p.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")
    return _draw(args) if args.cmd == "draw" else _score(args)


if __name__ == "__main__":
    sys.exit(main())
