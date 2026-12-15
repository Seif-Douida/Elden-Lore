"""
backend/eval/dm_audit.py

The maintainer's blind `dev` audit of the decision-model arm (dev-docs/M7a-design.md, addendum
2026-12-14). The grader and the decision model are both Gemini, so the DM gain could partly be
two models agreeing. The pairs that decide the gain are the ones where the rankings disagree:

  promoted: in a DM arm's top k, not in production's (`boost_actual`) top k
  demoted:  in production's top k, missing from a DM arm's top k

The sample: half from each side, each half stratified by the grader's grade (eval/audit.py
`sample`), never a pair the maintainer already graded, shuffled with a fixed seed. It is
written once to a frozen items file that holds only (qid, unit) pairs: no side, no grade.
The audit tools read it with `--items`; the answers go to their own file.

  cd backend
  uv run python -m eval.dm_audit --run eval/runs/20261214-1742_m7a_dm \\
      --qrels eval/qrels/v2.jsonl --qrels eval/qrels/v2_m4.jsonl --qrels eval/qrels/v2_m4c.jsonl \\
      --qrels eval/qrels/v2_m7a.jsonl --qrels eval/qrels/v2_m7a_dm.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from eval.audit import GRADES, agreement, audited, latest, load_items, merged, sample
from eval.grade import QRELS, read_jsonl
from eval.ir_metrics import SEED, ndcg_at_k
from eval.sections import REPO_ROOT

BASE = "boost_actual"
ARMS = ("rr_fu80_dmyes_p0_actual", "rr_f40_dmyes_p0_actual")
K = 8
N = 100
ITEMS = QRELS.with_name("v2_m7a_dm_audit_items.json")
ANSWERS = QRELS.with_name("v2_m7a_dm_audit.jsonl")
APPLIED_AUDITS = tuple(QRELS.with_name(f) for f in ("v2_audit2.jsonl", "v2_m4_audit.jsonl"))
MAINTAINER_AUDITS = tuple(
    QRELS.with_name(f) for f in ("v2_audit.jsonl", "v2_audit2.jsonl", "v2_m4_audit.jsonl")
)
SIDES = ("promoted", "demoted")
CE_BEST_GAIN = 0.088  # best cross-encoder gain by the grader (fu80 MiniLM-L-6, 2026-12-14)
N_BOOT = 2000

Pair = tuple[str, str]
Cells = dict[tuple[str, int], list[int]]


def disagreements(
    lists_rows: list[dict], arms=ARMS, base: str = BASE, k: int = K
) -> dict[str, set[tuple[str, str]]]:
    """The (qid, unit) pairs where a DM arm's top k and production's top k disagree."""
    out: dict[str, set[tuple[str, str]]] = {s: set() for s in SIDES}
    for r in lists_rows:
        top = set(r["lists"][base][:k])
        for arm in arms:
            dm = set(r["lists"][arm][:k])
            out["promoted"] |= {(r["qid"], u) for u in dm - top}
            out["demoted"] |= {(r["qid"], u) for u in top - dm}
    return out


def draw(
    rows: list[dict],
    sides: dict[str, set[tuple[str, str]]],
    n: int = N,
    seed: int = SEED,
    exclude: set | frozenset = frozenset(),
) -> list[tuple[str, str]]:
    """Half of `n` from each side, each half stratified by the grader's grade; one shuffled
    list, so the order says nothing about the side or the grade."""
    latest = {(r["qid"], r["unit"]): r for r in rows}  # a later label for a pair wins
    rows = list(latest.values())
    halves = (n // 2, n - n // 2)
    picked = [
        p
        for side, half in zip(SIDES, halves, strict=True)
        for p in sample(rows, n=half, seed=seed, exclude=exclude, only=sides[side])
    ]
    random.Random(f"{seed}|dm_audit|order").shuffle(picked)
    return picked


# ── the read-out (design addendum, fixed before the draw) ────────────────────


def _side(pair: Pair, sides: dict[str, set[Pair]]) -> str | None:
    return next((s for s in SIDES if pair in sides[s]), None)


def cells(audited_: dict[Pair, int], sides: dict[str, set[Pair]], grader: dict[Pair, int]) -> Cells:
    """The maintainer's grades of the audited pairs, by (side, grader grade)."""
    out: Cells = {(s, g): [] for s in SIDES for g in GRADES}
    for pair, grade in sorted(audited_.items()):
        side = _side(pair, sides)
        if side is not None:
            out[(side, grader[pair])].append(grade)
    return out


def cell_means(c: Cells) -> dict[tuple[str, int], float | None]:
    return {key: sum(v) / len(v) if v else None for key, v in c.items()}


def corrected(
    grades_by_q: dict[str, dict[str, float]],
    sides: dict[str, set[Pair]],
    grader: dict[Pair, int],
    means: dict[tuple[str, int], float | None],
    exact,
) -> dict[str, dict[str, float]]:
    """Every disagreement pair without a maintainer grade gets its cell's mean maintainer
    grade; a cell with no audited pair keeps the grader's grade."""
    out = {q: dict(gs) for q, gs in grades_by_q.items()}
    for side in SIDES:
        for pair in sides[side]:
            if pair in exact or pair not in grader:
                continue
            mean = means.get((side, grader[pair]))
            if mean is not None:
                out.setdefault(pair[0], {})[pair[1]] = mean
    return out


def diffs(
    lists_rows: list[dict], grades_by_q: dict, arm: str, base: str = BASE, k: int = K
) -> dict[str, float]:
    """nDCG@k of the arm minus production's, per question where both are defined."""
    out = {}
    for r in lists_rows:
        g = grades_by_q.get(r["qid"], {})
        a, b = ndcg_at_k(r["lists"][arm], g, k), ndcg_at_k(r["lists"][base], g, k)
        if a is not None and b is not None:
            out[r["qid"]] = a - b
    return out


def grade_mix(sides: dict[str, set[Pair]], grader: dict[Pair, int]) -> dict[str, dict[int, float]]:
    """Each side's share of grader grades: the weights that undo the stratified draw."""
    out = {}
    for side in SIDES:
        counts = Counter(grader[p] for p in sides[side] if p in grader)
        total = sum(counts.values()) or 1
        out[side] = {g: counts[g] / total for g in GRADES}
    return out


def _weighted(c: Cells, mix: dict, side: str, f) -> float | None:
    known = [g for g in GRADES if c[(side, g)] and mix[side][g] > 0]
    weight = sum(mix[side][g] for g in known)
    if not weight:
        return None
    return sum(mix[side][g] * f(g, c[(side, g)]) for g in known) / weight


def plain(c: Cells, mix: dict) -> dict[str, float | None]:
    """The maintainer's mean grade per side, reweighted to the side's grader-grade mix."""
    return {s: _weighted(c, mix, s, lambda g, v: sum(v) / len(v)) for s in SIDES}


def bias(c: Cells, mix: dict) -> float | None:
    """Mean (grader - maintainer) on promoted pairs minus the same on demoted pairs."""
    over = {s: _weighted(c, mix, s, lambda g, v: g - sum(v) / len(v)) for s in SIDES}
    if over["promoted"] is None or over["demoted"] is None:
        return None
    return over["promoted"] - over["demoted"]


def _resample(c: Cells, rng) -> Cells:
    return {
        key: [v[i] for i in rng.integers(0, len(v), len(v))] if v else [] for key, v in c.items()
    }


def bias_ci(c: Cells, mix: dict, n_boot: int = N_BOOT, seed: int = SEED):
    """(point, 2.5th, 97.5th): the audited pairs resampled within their cells."""
    rng = np.random.default_rng(seed)
    reps = [b for b in (bias(_resample(c, rng), mix) for _ in range(n_boot)) if b is not None]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return bias(c, mix), float(lo), float(hi)


def corrected_gain(
    lists_rows: list[dict],
    grades_by_q: dict,
    sides: dict[str, set[Pair]],
    grader: dict[Pair, int],
    c: Cells,
    exact,
    arm: str,
    k: int = K,
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> tuple[float, float, float]:
    """The arm's nDCG@k gain over production on corrected grades, (point, 2.5th, 97.5th).
    Each resample redraws the audited pairs within their cells and the questions."""

    def mean_gain(cc: Cells, rng=None) -> float:
        d = diffs(
            lists_rows, corrected(grades_by_q, sides, grader, cell_means(cc), exact), arm, k=k
        )
        vals = [d[q] for q in sorted(d)]
        if rng is not None:
            vals = [vals[i] for i in rng.integers(0, len(vals), len(vals))]
        return sum(vals) / len(vals)

    rng = np.random.default_rng(seed)
    reps = [mean_gain(_resample(c, rng), rng) for _ in range(n_boot)]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return mean_gain(c), float(lo), float(hi)


def verdict(gain: tuple[float, float, float], bar: float = CE_BEST_GAIN) -> str:
    """The proposed rule: CI lower bound above 0 and point above the best cross-encoder."""
    point, lo, _ = gain
    return "holds" if lo > 0 and point > bar else "does not hold"


def _ci(t: tuple) -> dict:
    return {"point": t[0], "lo": t[1], "hi": t[2]}


def report(args) -> dict:
    """The read-out on the real files: written to the run folder as audit.json + audit.md."""
    from eval.ir_metrics import paired_bootstrap
    from eval.score import grades_of

    lists_rows = read_jsonl(args.run / "lists.jsonl")
    arms = args.arms.split(",")
    sides = disagreements(lists_rows, arms=arms, k=args.k)
    rows = [r for p in args.qrels for r in read_jsonl(p) if r.get("source") == "grader"]
    grader = {(r["qid"], r["unit"]): r["grade"] for r in rows}
    earlier = [r for p in (args.audit or APPLIED_AUDITS) if p.exists() for r in read_jsonl(p)]
    answers = read_jsonl(args.answers)
    items = set(load_items(args.items))
    mine = {pair: g for pair, g in latest(answers).items() if pair in items}
    exact = set(latest(earlier + answers))
    before = grades_of(merged(rows, earlier))
    after = grades_of(merged(rows, earlier + answers))
    c = cells(mine, sides, grader)
    mix = grade_mix(sides, grader)
    agree = agreement(rows, [r for r in answers if (r["qid"], r["unit"]) in items])
    side_agree = {}
    for side in SIDES:
        pairs = [(grader[p], g) for p, g in mine.items() if p in sides[side]]
        side_agree[side] = sum(a == b for a, b in pairs) / len(pairs) if pairs else None
    out_arms = {}
    for arm in arms:
        d = diffs(lists_rows, before, arm, k=args.k)
        grader_gain = paired_bootstrap(d, dict.fromkeys(d, 0.0), n=args.n_boot)
        d_mine = diffs(lists_rows, after, arm, k=args.k)
        mine_gain = paired_bootstrap(d_mine, dict.fromkeys(d_mine, 0.0), n=args.n_boot)
        corr = corrected_gain(
            lists_rows, after, sides, grader, c, exact, arm, k=args.k, n_boot=args.n_boot
        )
        out_arms[arm] = {
            "grader": _ci(grader_gain),
            "audited_only": _ci(mine_gain),
            "corrected": _ci(corr),
            "verdict": verdict(corr),
        }
    result = {
        "kind": "m7a-dm-audit-report",
        "items": _rel(args.items),
        "answers": _rel(args.answers),
        "n": len(mine),
        "skips": sum(1 for p in items if p not in mine),
        "k": args.k,
        "n_boot": args.n_boot,
        "pairs": {s: len(sides[s]) for s in SIDES},
        "agreement": agree,
        "raw_agreement_by_side": side_agree,
        "cells": {f"{s}|{g}": c[(s, g)] for s in SIDES for g in GRADES},
        "grade_mix": {s: {str(g): mix[s][g] for g in GRADES} for s in SIDES},
        "maintainer_mean": plain(c, mix),
        "maintainer_mean_raw": {
            s: (sum(v) / len(v) if (v := [g for p, g in mine.items() if p in sides[s]]) else None)
            for s in SIDES
        },
        "bias": _ci(bias_ci(c, mix, n_boot=args.n_boot)),
        "bar": CE_BEST_GAIN,
        "arms": out_arms,
    }
    (args.run / "audit.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    (args.run / "audit.md").write_text(render(result), encoding="utf-8")
    return result


def _f(v, fmt="+.3f") -> str:
    return "-" if v is None else format(v, fmt)


def render(r: dict) -> str:
    a = r["agreement"]
    lines = [
        "# Blind `dev` audit of the decision-model arm",
        "",
        f"{r['n']} pairs graded by the maintainer ({r['skips']} skipped), drawn from "
        f"{r['pairs']['promoted']} promoted + {r['pairs']['demoted']} demoted pairs "
        f"(DM top {r['k']} vs production). Read-out fixed in the design addendum before the draw.",
        "",
        "## Agreement with the grader",
        "",
        f"- kappa {_f(a.get('kappa'), '.3f')} [{_f(a.get('kappa_lo'), '.3f')}, "
        f"{_f(a.get('kappa_hi'), '.3f')}], exact {_f(a.get('raw_agreement'), '.3f')}",
        f"- exact on promoted {_f(r['raw_agreement_by_side']['promoted'], '.3f')}, "
        f"on demoted {_f(r['raw_agreement_by_side']['demoted'], '.3f')}",
        f"- confusion (rows grader 0/1/2, columns maintainer 0/1/2): {a.get('confusion')}",
        "",
        "## Same-family bias",
        "",
        f"- (grader - maintainer) on promoted minus on demoted: {_f(r['bias']['point'])} "
        f"[{_f(r['bias']['lo'])}, {_f(r['bias']['hi'])}] (positive = the grader overrates "
        "what the DM promotes)",
        f"- maintainer's mean grade, reweighted to each side's grade mix: promoted "
        f"{_f(r['maintainer_mean']['promoted'], '.2f')}, demoted "
        f"{_f(r['maintainer_mean']['demoted'], '.2f')} (raw "
        f"{_f(r['maintainer_mean_raw']['promoted'], '.2f')} / "
        f"{_f(r['maintainer_mean_raw']['demoted'], '.2f')})",
        "",
        "## nDCG@8 gain over production",
        "",
        "| Arm | Grader labels | + maintainer's 100 | Corrected [95% CI] | Rule |",
        "|---|---|---|---|---|",
    ]
    for arm, v in r["arms"].items():
        g, m, c = v["grader"], v["audited_only"], v["corrected"]
        lines.append(
            f"| {arm} | {_f(g['point'])} [{_f(g['lo'])}, {_f(g['hi'])}] | {_f(m['point'])} | "
            f"{_f(c['point'])} [{_f(c['lo'])}, {_f(c['hi'])}] | {v['verdict']} |"
        )
    lines += [
        "",
        f"Rule (proposed before grading): holds if the corrected CI lower bound > 0 and the "
        f"point > {r['bar']:+.3f} (best cross-encoder gain by the grader).",
        "",
        "Cells (side|grader grade: maintainer grades): "
        + "; ".join(f"{k}: {dict(sorted(Counter(v).items()))}" for k, v in r["cells"].items()),
        "",
    ]
    return "\n".join(lines)


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.name


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", type=Path, required=True, help="the DM run folder (lists.jsonl)")
    ap.add_argument("--qrels", type=Path, action="append", required=True)
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--k", type=int, default=K)
    ap.add_argument("--n", type=int, default=N)
    ap.add_argument("--exclude", type=Path, action="append", help="the maintainer's answer files")
    ap.add_argument("--out", type=Path, default=ITEMS)
    ap.add_argument("--report", action="store_true", help="the read-out, once graded")
    ap.add_argument("--items", type=Path, default=ITEMS)
    ap.add_argument("--answers", type=Path, default=ANSWERS)
    ap.add_argument("--audit", type=Path, action="append", help="earlier audits applied as labels")
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    args = ap.parse_args(argv)

    if args.report:
        report(args)
        print((args.run / "audit.md").read_text(encoding="utf-8"))
        return 0
    if args.out.exists():
        sys.exit(f"{args.out} exists: the sample is frozen once drawn")
    arms = args.arms.split(",")
    sides = disagreements(read_jsonl(args.run / "lists.jsonl"), arms=arms, k=args.k)
    rows = [r for p in args.qrels for r in read_jsonl(p) if r.get("source") == "grader"]
    labelled = {(r["qid"], r["unit"]) for r in rows}
    exclude_paths = args.exclude or list(MAINTAINER_AUDITS)
    exclude = audited([p for p in exclude_paths if p.exists()])
    items = draw(rows, sides, n=args.n, exclude=exclude)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "kind": "m7a-dm-audit-sample",
                "run": _rel(args.run),
                "base": BASE,
                "arms": arms,
                "k": args.k,
                "n": args.n,
                "seed": SEED,
                "qrels": [_rel(p) for p in args.qrels],
                "exclude": [_rel(p) for p in exclude_paths],
                "answers": _rel(ANSWERS),
                "items": [list(p) for p in items],
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    found = Counter(s for s in SIDES for p in items if p in sides[s])
    print(
        json.dumps(
            {
                "pairs": {s: len(sides[s]) for s in SIDES},
                "unlabelled": {s: len(sides[s] - labelled) for s in SIDES},
                "already_audited": {s: len(sides[s] & exclude) for s in SIDES},
                "drawn": dict(found),
                "out": _rel(args.out),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
