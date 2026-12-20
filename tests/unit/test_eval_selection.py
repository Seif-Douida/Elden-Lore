"""M7a selection (eval/selection.py): dev quality per grid arm against the VM latency bench."""

import pytest

from eval.selection import arm_table, bench_p95, render, select

BENCH = {
    "parity": {"minilm6": {"pass": True}, "minilm12": {"pass": True}, "q8": {"pass": False}},
    "results": {
        "minilm6": {
            "threads": {
                "2": {"sizes": {"20": {"p95": 700.0}, "40": {"p95": 1400.0}}},
                "4": {"sizes": {"20": {"p95": 1500.0}}},
            }
        },
        "minilm12": {"threads": {"2": {"sizes": {"20": {"p95": 790.0}}}}},
        "q8": {"threads": {"2": {"sizes": {"20": {"p95": 100.0}}}}},
    },
}


def test_bench_uses_the_smallest_measured_size_at_or_above_the_pool():
    assert bench_p95(BENCH, "minilm6", 20, threads=2) == 700.0
    assert bench_p95(BENCH, "minilm6", 21, threads=2) == 1400.0
    assert bench_p95(BENCH, "minilm6", 40, threads=2) == 1400.0
    assert bench_p95(BENCH, "minilm6", 20, threads=4) == 1500.0


def test_no_bench_entry_means_no_latency():
    assert bench_p95(BENCH, "minilm6", 41, threads=2) is None  # stopped early below 41
    assert bench_p95(BENCH, "minilm12", 20, threads=4) is None  # threads not measured
    assert bench_p95(BENCH, "mxbai_xs", 20, threads=2) is None  # model not benched
    assert bench_p95(BENCH, "q8", 20, threads=2) is None  # failed laptop-vs-VM parity


def entry(arm, ndcg, p95):
    return {"arm": arm, "ndcg@8": ndcg, "bench_p95": p95}


def test_an_arm_over_budget_is_never_chosen():
    table = [entry("a", 0.9, 900.0), entry("b", 0.5, 700.0)]
    assert select(table, budget_ms=800) == "b"
    assert select(table, budget_ms=1000) == "a"


def test_an_arm_without_latency_is_out():
    assert select([entry("a", 0.9, None), entry("b", 0.5, 700.0)], budget_ms=800) == "b"


def test_a_tie_goes_to_the_faster_arm():
    table = [entry("slow", 0.7, 790.0), entry("fast", 0.7, 600.0)]
    assert select(table, budget_ms=800) == "fast"


def test_nothing_within_budget_selects_nothing():
    assert select([entry("a", 0.9, 1900.0)], budget_ms=800) is None


def score_row(qid, intent, metrics):
    return {"qid": qid, "intent": intent, "metrics": metrics}


def m(ndcg, recall=0.5, judged=1.0):
    return {"ndcg@8": ndcg, "recall@8": recall, "judged@8": judged}


ROWS = [
    score_row(
        "q1",
        "lore",
        {
            "boost_actual": m(0.4),
            "rr_f20_minilm6_p0_actual": m(0.6),
            "rr_f20_minilm6_p0_oracle": m(0.7),
            "rr_fu40_minilm12_p1_actual": m(0.8, judged=0.75),
            "rr_fu40_minilm12_p1_oracle": m(0.9),
        },
    ),
    score_row(
        "q2",
        "location",
        {
            "boost_actual": m(0.6),
            "rr_f20_minilm6_p0_actual": m(0.6),
            "rr_f20_minilm6_p0_oracle": m(0.6),
            "rr_fu40_minilm12_p1_actual": m(None),
            "rr_fu40_minilm12_p1_oracle": m(0.5),
        },
    ),
]
LISTS = [
    {"qid": "q1", "pool_sizes": {"f20_actual": 20, "fu40_actual": 30}},
    {"qid": "q2", "pool_sizes": {"f20_actual": 18, "fu40_actual": 41}},
]


def test_arm_table_scores_each_arm_on_actual_routing_with_its_pool_and_latency():
    table = {t["arm"]: t for t in arm_table(ROWS, LISTS, BENCH, threads=2, budget_ms=800)}
    assert set(table) == {"f20_minilm6_p0", "fu40_minilm12_p1"}
    f20 = table["f20_minilm6_p0"]
    assert f20["ndcg@8"] == pytest.approx(0.6)
    assert f20["oracle_ndcg@8"] == pytest.approx(0.65)
    assert f20["gain"] == pytest.approx(0.1)  # vs boost_actual, the production ranking
    assert f20["pool_p95"] == 20
    assert f20["bench_p95"] == 700.0 and f20["within_budget"] is True
    fu40 = table["fu40_minilm12_p1"]
    assert fu40["ndcg@8"] == pytest.approx(0.8)  # None (no gold) is left out of the mean
    assert fu40["judged@8"] == pytest.approx(0.875)  # (0.75 + 1.0) / 2
    assert fu40["pool_p95"] == 41  # ceil of the 95th percentile of the pool sizes
    assert fu40["bench_p95"] is None and fu40["within_budget"] is False


def test_render_names_the_choice_or_says_none_fits():
    table = arm_table(ROWS, LISTS, BENCH, threads=2, budget_ms=800)
    text = render(table, ROWS, budget_ms=800, threads=2)
    assert "f20_minilm6_p0" in text and "Chosen: `f20_minilm6_p0`" in text
    text = render(table, ROWS, budget_ms=500, threads=2)
    assert "Chosen: none" in text
