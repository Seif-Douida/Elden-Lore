"""
backend/eval/selection.py

M7a selection (dev-docs/M7a-design.md §2): per grid arm, `dev` quality on actual routing
(nDCG@8, Recall@8, judged@8; oracle nDCG@8 reported), the gain over production (`boost_actual`)
with a paired bootstrap CI, the 95th percentile pool size, and the VM bench p95 at the smallest
measured size at or above that pool. The chosen arm: highest nDCG@8 within the budget; a tie
goes to the lower bench p95. An arm with no bench entry (size not reached, model not benched,
failed laptop-vs-VM parity) is out.

  cd backend
  uv run python -m eval.selection --run eval/runs/<ts>_m7a_dev \
      --bench eval/bench/m7a_vm_<date>.json \
      --qrels eval/qrels/v2.jsonl --qrels … --budget-ms 800 --threads 2
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from pathlib import Path

from eval.ir_metrics import paired_bootstrap

BASELINE = "boost_actual"
METRIC = "ndcg@8"
ARM_LIST = re.compile(r"^rr_(?P<arm>(?P<pool>[a-z]+\d+)_(?P<model>.+)_p[01])_actual$")


def bench_p95(bench: dict, key: str, size: int, threads: int) -> float | None:
    """p95 ms at the smallest measured size >= size, or None when there is no such entry."""
    if not bench.get("parity", {}).get(key, {}).get("pass"):
        return None
    sizes = bench.get("results", {}).get(key, {}).get("threads", {}).get(str(threads), {})
    measured = sorted((int(s), v["p95"]) for s, v in sizes.get("sizes", {}).items())
    return next((p95 for s, p95 in measured if s >= size), None)


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return statistics.fmean(values) if values else None


def _p95(values: list[int]) -> int:
    if len(values) == 1:
        return values[0]
    return math.ceil(statistics.quantiles(values, n=100, method="inclusive")[94])


def _per_question(rows: list[dict], name: str, metric: str = METRIC) -> dict:
    return {r["qid"]: r["metrics"].get(name, {}).get(metric) for r in rows}


def arm_table(
    rows: list[dict], lists_rows: list[dict], bench: dict, threads: int, budget_ms: float
) -> list[dict]:
    """One entry per grid arm found in the scored rows, best nDCG@8 first."""
    names = sorted({n for r in rows for n in r["metrics"] if ARM_LIST.match(n)})
    base = _per_question(rows, BASELINE)
    table = []
    for name in names:
        g = ARM_LIST.match(name)
        arm, pool, model = g["arm"], g["pool"], g["model"]
        sizes = [lr["pool_sizes"][f"{pool}_actual"] for lr in lists_rows if lr.get("pool_sizes")]
        pool_p95 = _p95(sizes) if sizes else None
        latency = bench_p95(bench, model, pool_p95, threads) if pool_p95 else None
        ndcg = _per_question(rows, name)
        shared = [q for q in ndcg if ndcg[q] is not None and base.get(q) is not None]
        gain = paired_bootstrap(ndcg, base) if shared else (None, None, None)
        table.append(
            {
                "arm": arm,
                "pool": pool,
                "model": model,
                "prior": arm.endswith("_p1"),
                "ndcg@8": _mean(ndcg.values()),
                "recall@8": _mean(_per_question(rows, name, "recall@8").values()),
                "judged@8": _mean(_per_question(rows, name, "judged@8").values()),
                "oracle_ndcg@8": _mean(
                    _per_question(rows, name[: -len("actual")] + "oracle").values()
                ),
                "gain": gain[0],
                "gain_lo": gain[1],
                "gain_hi": gain[2],
                "pool_p95": pool_p95,
                "bench_p95": latency,
                "within_budget": latency is not None and latency <= budget_ms,
            }
        )
    return sorted(table, key=lambda t: -(t["ndcg@8"] or 0))


def select(table: list[dict], budget_ms: float) -> str | None:
    """Highest nDCG@8 among arms whose bench p95 is within budget; a tie goes to the faster."""
    ok = [t for t in table if t["bench_p95"] is not None and t["bench_p95"] <= budget_ms]
    if not ok:
        return None
    return min(ok, key=lambda t: (-t["ndcg@8"], t["bench_p95"]))["arm"]


def _f(v, fmt=".3f") -> str:
    return "-" if v is None else format(v, fmt)


def render(table: list[dict], rows: list[dict], budget_ms: float, threads: int) -> str:
    chosen = select(table, budget_ms)
    base = _mean(_per_question(rows, BASELINE).values())
    lines = [
        "# M7a selection (`dev`, actual routing)",
        "",
        f"Production (`{BASELINE}`) nDCG@8: {_f(base)}. Budget: bench p95 <= {budget_ms:g} ms "
        f"at {threads} threads. Chosen: " + (f"`{chosen}`" if chosen else "none within budget"),
        "",
        "| arm | nDCG@8 | gain vs prod [95% CI] | Recall@8 | judged@8 | oracle nDCG@8 "
        "| pool p95 | bench p95 ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for t in table:
        lines.append(
            f"| {t['arm']} | {_f(t['ndcg@8'])} | {_f(t['gain'], '+.3f')} "
            f"[{_f(t['gain_lo'], '+.3f')}, {_f(t['gain_hi'], '+.3f')}] | {_f(t['recall@8'])} "
            f"| {_f(t['judged@8'])} | {_f(t['oracle_ndcg@8'])} | {_f(t['pool_p95'], 'd')} "
            f"| {_f(t['bench_p95'], '.0f')} |"
        )
    top = [t["arm"] for t in table[:5]]
    intents = sorted({r.get("intent") or "?" for r in rows})
    lines += ["", "## nDCG@8 by intent (top 5 arms)", ""]
    lines += ["| intent | n | prod | " + " | ".join(top) + " |", "|---" * (len(top) + 3) + "|"]
    for intent in intents:
        sub = [r for r in rows if (r.get("intent") or "?") == intent]
        cells = [_f(_mean(_per_question(sub, f"rr_{a}_actual").values())) for a in top]
        prod = _f(_mean(_per_question(sub, BASELINE).values()))
        lines.append(f"| {intent} | {len(sub)} | {prod} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    from eval.grade import read_jsonl
    from eval.questionset import SET_V2, load_set
    from eval.record import _write_json
    from eval.score import grades_of, load_labels, score_rows

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", type=Path, required=True, help="grid run dir with lists.jsonl")
    ap.add_argument("--bench", type=Path, required=True, help="VM bench JSON")
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument("--qrels", type=Path, action="append", required=True)
    ap.add_argument("--audit", type=Path, action="append", default=[])
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--budget-ms", type=float, default=800.0)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")

    questions = {q["id"]: q for q in load_set(args.set)["questions"]}
    _, _, labels = load_labels(args.qrels, args.audit)
    lists_rows = read_jsonl(args.run / "lists.jsonl")
    rows = score_rows(lists_rows, questions, grades_of(labels))
    bench = json.loads(args.bench.read_text(encoding="utf-8"))
    table = arm_table(rows, lists_rows, bench, args.threads, args.budget_ms)
    text = render(table, rows, args.budget_ms, args.threads)
    (args.run / "selection.md").write_text(text, encoding="utf-8")
    _write_json(
        args.run / "selection.json",
        {
            "budget_ms": args.budget_ms,
            "threads": args.threads,
            "chosen": select(table, args.budget_ms),
            "baseline": BASELINE,
            "arms": table,
        },
    )
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
