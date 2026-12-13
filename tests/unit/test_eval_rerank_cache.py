"""Cross-encoder scores cached on disk (eval/rerank_cache.py): a (model file, query, text)
pair is scored once, however many pools and arms contain it."""

from __future__ import annotations

from core.reranker import RerankerSpec
from eval.rerank_cache import ScoreCache
from tests.helpers import FakeReranker


def test_a_cached_pair_is_not_scored_again(tmp_path):
    cache, rr = ScoreCache(tmp_path / "c.sqlite"), FakeReranker()
    assert cache.scores(rr, "q", ["a", "bb"]) == [1.0, 2.0]
    assert cache.scores(rr, "q", ["bb", "a"]) == [2.0, 1.0]
    assert rr.calls == [("q", ["a", "bb"])]


def test_only_misses_are_scored_once_each(tmp_path):
    cache, rr = ScoreCache(tmp_path / "c.sqlite"), FakeReranker()
    cache.scores(rr, "q", ["a"])
    assert cache.scores(rr, "q", ["a", "ccc", "ccc"]) == [1.0, 3.0, 3.0]
    assert rr.calls[1] == ("q", ["ccc"])


def test_keys_differ_by_model_file_and_query(tmp_path):
    cache, rr = ScoreCache(tmp_path / "c.sqlite"), FakeReranker()
    other = FakeReranker(scores=lambda q, ps: [9.0] * len(ps))
    other.spec = RerankerSpec("other", "fake/reranker", "0" * 40, "onnx/model_quantized.onnx", True)
    cache.scores(rr, "q", ["a"])
    assert cache.scores(other, "q", ["a"]) == [9.0]
    assert cache.scores(rr, "another q", ["a"]) == [1.0]
    assert len(rr.calls) == 2 and len(other.calls) == 1


def test_the_cache_survives_a_reopen(tmp_path):
    rr = FakeReranker()
    ScoreCache(tmp_path / "c.sqlite").scores(rr, "q", ["a"])
    assert ScoreCache(tmp_path / "c.sqlite").scores(rr, "q", ["a"]) == [1.0]
    assert len(rr.calls) == 1


def test_empty_texts(tmp_path):
    rr = FakeReranker()
    assert ScoreCache(tmp_path / "c.sqlite").scores(rr, "q", []) == [] and rr.calls == []
