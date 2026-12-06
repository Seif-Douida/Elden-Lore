"""Fresh routing minus routing of record: `boost_actual` on the M4c corpus (findings.md,
"Fresh routing"). Descriptive, no rule.

Both runs are scored on the same labels, v5's plus `v2_m4_routing.jsonl` and
`v2_m4c_routing.jsonl` (each summary.json lists them):
  fresh:  ../../20261206-1121_m4c_routing/metrics.jsonl
  record: ../routing_labels/metrics.jsonl

  cd backend; uv run python eval/runs/20261206-1111_m4c/analysis/fresh_routing.py
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))  # backend/
from eval.ir_metrics import paired_bootstrap  # noqa: E402


def per_question(path: Path, split: str, metric: str) -> dict[str, float | None]:
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    return {
        r["qid"]: r["metrics"]["boost_actual"][metric]
        for r in rows
        if r["split"] == split and r["kind"] == "passage"
    }


def main() -> None:
    fresh = HERE.parents[1] / "20261206-1121_m4c_routing" / "metrics.jsonl"
    record = HERE.parent / "routing_labels" / "metrics.jsonl"
    print("fresh routing minus routing of record, boost_actual, paired 95% CI")
    for split in ("dev", "test"):
        for metric in ("ndcg@8", "recall@8"):
            a, b = per_question(fresh, split, metric), per_question(record, split, metric)
            mean, lo, hi = paired_bootstrap(a, b)
            print(f"  {split:4s} {metric:9s} {mean:+.3f} [{lo:+.3f}, {hi:+.3f}]")


if __name__ == "__main__":
    main()
