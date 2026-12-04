"""Retrieval metrics (eval/ir_metrics.py): definitions from eval/preregistration-v2.md.

A ranked list is the unit id of each retrieved chunk, best first (a unit = identical
section text). `grades` maps unit id → 0/1/2; a unit without a label counts as 0.
"""

import math

import pytest

from eval.ir_metrics import (
    bootstrap_ci,
    first_ranks,
    judged_at_k,
    kappa_ci,
    mrr_at_k,
    ndcg_at_k,
    paired_bootstrap,
    precision_at_k,
    quadratic_kappa,
    recall_at_k,
)

GRADES = {"a": 2, "b": 1, "c": 0, "d": 2}


def test_first_ranks_keeps_each_unit_once_in_rank_order():
    assert first_ranks(["a", "b", "a", "c", "b"], 4) == ["a", "b", "c"]
    assert first_ranks(["a", None, "b"], 3) == ["a", "b"]


def test_recall_counts_distinct_grade_two_units_in_the_top_k():
    assert recall_at_k(["a", "a", "b", "d"], GRADES, 2) == 0.5  # a only (repeat)
    assert recall_at_k(["a", "a", "b", "d"], GRADES, 4) == 1.0


def test_recall_is_none_without_a_grade_two_unit():
    assert recall_at_k(["b", "c"], {"b": 1, "c": 0}, 8) is None


def test_precision_counts_chunks_not_units():
    # 3 chunks returned: a, a (repeat, still relevant), c (grade 0) → 2/3
    assert precision_at_k(["a", "a", "c"], GRADES, 8) == pytest.approx(2 / 3)
    assert precision_at_k(["c", "x", "b", "a"], GRADES, 2) == 0.0  # unlabelled x = 0


def test_precision_of_an_empty_list_is_zero():
    assert precision_at_k([], GRADES, 8) == 0.0


def test_ndcg_gives_repeats_no_gain():
    # ranks: a(2) at 1, a again at 2 (gain 0), d(2) at 3
    dcg = 2 / math.log2(2) + 0 + 2 / math.log2(4)
    ideal = 2 / math.log2(2) + 2 / math.log2(3) + 1 / math.log2(4)  # 2, 2, 1 from all labels
    assert ndcg_at_k(["a", "a", "d"], GRADES, 3) == pytest.approx(dcg / ideal)


def test_ndcg_is_one_for_the_ideal_order_and_none_without_relevant_labels():
    assert ndcg_at_k(["a", "d", "b"], GRADES, 3) == pytest.approx(1.0)
    assert ndcg_at_k(["c"], {"c": 0}, 8) is None


def test_mrr_uses_the_first_grade_two_chunk():
    assert mrr_at_k(["c", "b", "d"], GRADES, 8) == pytest.approx(1 / 3)
    assert mrr_at_k(["c", "b", "d"], GRADES, 2) == 0.0
    assert mrr_at_k(["b"], {"b": 1}, 8) is None


def test_judged_share_counts_distinct_units_and_unmapped_chunks():
    # top 4: a (judged), x (not), a (repeat), None (an unmapped chunk: not judged)
    assert judged_at_k(["a", "x", "a", None], GRADES, 4) == pytest.approx(1 / 3)
    assert judged_at_k([], GRADES, 8) is None


def test_an_empty_list_scores_zero_when_the_question_has_answers():
    # needs_retrieval=False by mistake: nothing retrieved, still counted, scores 0
    assert recall_at_k([], GRADES, 8) == 0.0
    assert ndcg_at_k([], GRADES, 8) == 0.0
    assert mrr_at_k([], GRADES, 8) == 0.0


def test_bootstrap_ci_is_deterministic_and_brackets_the_mean():
    values = [0.0, 0.5, 1.0, 1.0, 0.25]
    mean, lo, hi = bootstrap_ci(values, n=2000, seed=7)
    assert mean == pytest.approx(0.55)
    assert lo <= mean <= hi
    assert bootstrap_ci(values, n=2000, seed=7) == (mean, lo, hi)


def test_bootstrap_ci_of_a_constant_is_a_point():
    assert bootstrap_ci([0.4, 0.4, 0.4], n=500, seed=1) == pytest.approx((0.4, 0.4, 0.4))


def test_paired_bootstrap_uses_shared_questions_only():
    a = {"q1": 0.9, "q2": 0.5, "q3": 0.7, "q4": None}
    b = {"q1": 0.4, "q2": 0.5, "q3": 0.2, "q5": 1.0}
    diff, lo, hi = paired_bootstrap(a, b, n=2000, seed=3)
    assert diff == pytest.approx((0.5 + 0.0 + 0.5) / 3)
    assert lo <= diff <= hi


def test_paired_bootstrap_of_identical_arms_is_exactly_zero():
    a = {"q1": 0.3, "q2": 0.8}
    assert paired_bootstrap(a, dict(a), n=500, seed=1) == (0.0, 0.0, 0.0)


def test_quadratic_kappa_matches_a_hand_computed_value():
    # Observed weighted disagreement 0.125, expected 0.34375 → 1 − 4/11 = 7/11
    assert quadratic_kappa([0, 1, 2, 2], [0, 2, 2, 1]) == pytest.approx(7 / 11)


def test_quadratic_kappa_is_one_for_perfect_agreement():
    assert quadratic_kappa([0, 1, 2, 1], [0, 1, 2, 1]) == pytest.approx(1.0)


def test_quadratic_kappa_penalises_far_disagreements_more():
    near = quadratic_kappa([0, 1, 2, 2, 0], [1, 1, 2, 2, 0])
    far = quadratic_kappa([0, 1, 2, 2, 0], [2, 1, 2, 2, 0])
    assert near > far


def test_kappa_ci_brackets_the_point_estimate():
    pairs = [(0, 0), (1, 1), (2, 2), (2, 1), (0, 1), (1, 1), (2, 2), (0, 0)] * 5
    k, lo, hi = kappa_ci(pairs, n=1000, seed=5)
    assert k == pytest.approx(quadratic_kappa([a for a, _ in pairs], [b for _, b in pairs]))
    assert lo <= k <= hi
