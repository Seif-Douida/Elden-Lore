"""Ranking headroom on this run's lists (findings.md, "After the run"). Descriptive, read
after the v5 verdict; no rule.

For each passage question with labels: nDCG@8 of the arms, and two ceilings, the best
order of `boost_actual`'s own top 20 and the best order of the four `actual` arms' top 20s
together. Ceilings are optimistic: labels exist only for pooled sections. Labels are v5's
final set (qrels v2, v2_m4, v2_m4c; audits v2_audit2, then v2_m4_audit).

  cd backend; uv run python eval/runs/20261206-1111_m4c/analysis/headroom.py
"""

import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[3]
sys.path.insert(0, str(BACKEND))
from eval.ir_metrics import first_ranks, ndcg_at_k  # noqa: E402
from eval.score import grades_of, load_labels  # noqa: E402

QRELS = BACKEND / "eval" / "qrels"
ARMS = ("vector", "filters_actual", "boost_actual", "rerank_actual")


def final_grades() -> dict[str, dict[str, int]]:
    qrels = [QRELS / f for f in ("v2.jsonl", "v2_m4.jsonl", "v2_m4c.jsonl")]
    audits = [QRELS / "v2_audit2.jsonl", QRELS / "v2_m4_audit.jsonl"]
    return grades_of(load_labels(qrels, audits)[2])


def best_order(pool: list, grades: dict[str, int]) -> float | None:
    units = sorted(dict.fromkeys(u for u in pool if u), key=lambda u: -grades.get(u, 0))
    return ndcg_at_k(units, grades, 8)


def main() -> None:
    grades = final_grades()
    questions = json.load((BACKEND / "eval" / "sets" / "v2.json").open(encoding="utf-8"))
    by_id = {q["id"]: q for q in questions["questions"]}
    rows = [json.loads(line) for line in (HERE.parent / "lists.jsonl").open(encoding="utf-8")]
    for split in ("dev", "test"):
        means: dict[str, list[float]] = defaultdict(list)
        by_intent: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        where: Counter = Counter()
        for r in rows:
            q = by_id[r["qid"]]
            g = grades.get(r["qid"], {})
            if q["kind"] != "passage" or q["split"] != split or ndcg_at_k([], g, 8) is None:
                continue
            lists = r["lists"]
            pool = [u for arm in ARMS for u in lists[arm][:20]]
            cells = {arm: ndcg_at_k(lists[arm], g, 8) for arm in ARMS}
            cells["best order, boost top 20"] = best_order(lists["boost_actual"][:20], g)
            cells["best order, 4-arm pool"] = best_order(pool, g)
            intent = str((q.get("gold") or {}).get("intent"))
            for name, value in cells.items():
                means[name].append(value)
                by_intent[intent][name].append(value)
            boost = first_ranks(lists["boost_actual"], 20)
            for u in dict.fromkeys(u for u in pool if u and g.get(u) == 2):
                where["top 8" if u in boost[:8] else "9-20" if u in boost else "not in top 20"] += 1
        n = len(means["boost_actual"])
        print(f"{split} passage questions with labels: {n}; mean nDCG@8")
        for name, values in means.items():
            print(f"  {name:26s} {statistics.mean(values):.3f}")
        total = sum(where.values())
        print(f"  grade-2 sections in any arm's top 20 ({total}), by boost_actual rank:")
        for k in ("top 8", "9-20", "not in top 20"):
            print(f"    {k:14s} {where[k]:4d} ({where[k] / total:.0%})")
        if split == "dev":
            print("  by gold intent: n | boost | rerank | best boost top 20 | best pool")
            for intent, d in sorted(by_intent.items(), key=lambda x: -len(x[1]["boost_actual"])):
                vals = [
                    statistics.mean(d[k])
                    for k in (
                        "boost_actual",
                        "rerank_actual",
                        "best order, boost top 20",
                        "best order, 4-arm pool",
                    )
                ]
                cells_text = " | ".join(f"{v:.3f}" for v in vals)
                print(f"    {intent:9s} {len(d['boost_actual']):3d} | {cells_text}")


if __name__ == "__main__":
    main()
