"""The dev-pool parity rule (eval/rerank_parity.py): same top 8 up to exact ties."""

from eval.rerank_parity import top_k_agrees


def test_same_top_k_passes():
    assert top_k_agrees([3.0, 2.0, 1.0, 0.5], [3.1, 2.1, 1.1, 0.4], k=2)


def test_a_swap_inside_the_top_k_fails():
    assert not top_k_agrees([3.0, 2.0, 1.0], [2.0, 3.0, 1.0], k=2)


def test_a_swap_below_the_top_k_is_ignored():
    assert top_k_agrees([3.0, 2.0, 1.0, 0.5], [3.0, 2.0, 0.4, 0.5], k=2)


def test_an_exact_tie_in_the_reference_may_come_in_either_order():
    # duplicate passages score exactly the same in torch; ONNX may order them either way
    assert top_k_agrees([2.0, 2.0, 1.0], [1.9, 2.1, 1.0], k=2)


def test_a_near_tie_is_not_an_exact_tie():
    assert not top_k_agrees([2.0, 1.9999, 1.0], [1.9, 2.1, 1.0], k=2)


def test_a_pool_smaller_than_k_compares_what_it_has():
    assert top_k_agrees([1.0, 2.0], [1.0, 2.0], k=8)
    assert not top_k_agrees([1.0, 2.0], [2.0, 1.0], k=8)
