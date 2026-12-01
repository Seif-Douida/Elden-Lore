"""
backend/eval/compare.py

Print a markdown table comparing evaluation runs from eval/ledger.jsonl (one column per run).

    cd backend
    uv run python -m eval.compare                      # every run in the ledger
    uv run python -m eval.compare <run_id> <run_id>    # selected runs, in that order

Retrieval numbers are interim and page level (see eval/metrics.py); latencies are medians /
p95 over answered questions, measured on the dev machine.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_LEDGER = Path(__file__).resolve().parent / "ledger.jsonl"

# (ledger key, label, format)
METRICS = [
    ("answer_rate", "Answered", "pct"),
    ("first_word_p50", "First word, median", "s"),
    ("first_word_p95", "First word, p95", "s"),
    ("total_p50", "Full answer, median", "s"),
    ("total_p95", "Full answer, p95", "s"),
    ("router_p50", "Router, median", "s"),
    ("intent_acc", "Question type correct", "pct"),
    ("entity_acc", "Entity correct", "pct"),
    ("hit@1", "Expected page ranked first", "pct"),
    ("hit@5", "Expected page in top 5", "pct"),
    ("mrr@8", "MRR@8 (page)", "3f"),
]


def _fmt(value, kind: str) -> str:
    if value is None:
        return "—"
    if kind == "pct":
        return f"{value * 100:.0f}%"
    if kind == "s":
        return f"{value / 1000:.1f} s"
    return f"{value:.3f}"


def table(rows: list[dict]) -> str:
    head = "| Metric | " + " | ".join(f"{r['label']} ({r['started_at'][:10]})" for r in rows) + " |"
    lines = [head, "| --- |" + " --- |" * len(rows)]
    for key, label, kind in METRICS:
        lines.append(f"| {label} | " + " | ".join(_fmt(r.get(key), kind) for r in rows) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compare evaluation runs from the ledger.")
    p.add_argument("runs", nargs="*", help="run ids (default: all)")
    p.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    args = p.parse_args(argv)

    rows = [json.loads(x) for x in args.ledger.read_text(encoding="utf-8").splitlines() if x]
    if args.runs:
        by_id = {r["run_id"]: r for r in rows}
        rows = [by_id[r] for r in args.runs]
    if len({r.get("set_sha256") for r in rows}) > 1:
        print("WARNING: these runs used different question sets; compare with care.\n")
    print(table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
