"""Permanent parity guard: the ONNX serving cross-encoder vs committed torch scores.

tests/serving/data/rerank_golden.json was written by
`backend/eval/rerank_parity.py --key <key> --write-golden` (sentence-transformers'
CrossEncoder on torch, fp32, identity activation, max_length 512). Rule (design §3):
every score within 1e-3, same order. Marker `model`: downloads the pinned ONNX file
on first run. Until rollout the golden model is minilm6; rollout switches it to the
selected model.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.reranker import RERANK_MODELS, OnnxReranker

pytestmark = pytest.mark.model

GOLDEN = json.loads((Path(__file__).parent / "data" / "rerank_golden.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def reranker():
    return OnnxReranker(RERANK_MODELS[GOLDEN["key"]])


def test_golden_file_matches_the_pinned_model():
    spec = RERANK_MODELS[GOLDEN["key"]]
    assert (GOLDEN["model"], GOLDEN["revision"], GOLDEN["onnx_file"]) == (
        spec.model_id,
        spec.revision,
        spec.onnx_file,
    )
    assert not spec.quantized
    assert GOLDEN["max_abs_diff"] == 1e-3
    assert len(GOLDEN["pairs"]) == len(GOLDEN["torch_scores"]) >= 30


def test_onnx_scores_match_torch(reranker):
    got = [reranker.score(q, [p])[0] for q, p in GOLDEN["pairs"]]
    ref = GOLDEN["torch_scores"]
    worst = max(abs(a - b) for a, b in zip(ref, got, strict=True))
    assert worst <= GOLDEN["max_abs_diff"]
    assert sorted(range(len(ref)), key=lambda i: -ref[i]) == sorted(
        range(len(got)), key=lambda i: -got[i]
    )


def test_batched_scores_match_one_at_a_time():
    # batch_size > 1 pads within a batch; padding must not move a score
    reranker = OnnxReranker(RERANK_MODELS[GOLDEN["key"]], batch_size=16)
    by_query: dict[str, list[int]] = {}
    for i, (q, _) in enumerate(GOLDEN["pairs"]):
        by_query.setdefault(q, []).append(i)
    ref = GOLDEN["torch_scores"]
    for q, idx in by_query.items():
        got = reranker.score(q, [GOLDEN["pairs"][i][1] for i in idx])
        assert max(abs(ref[i] - g) for i, g in zip(idx, got, strict=True)) <= 1e-3
