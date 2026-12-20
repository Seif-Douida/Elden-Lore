"""OnnxReranker: the serving-time cross-encoder (ONNX Runtime, no torch).

It must score (query, passage) pairs the way sentence-transformers' CrossEncoder
does with max_length=512 and an identity activation: pair encoding, truncation
longest_first at 512 tokens, raw logit of the single output. Real-model parity
is tests/serving/test_reranker_golden.py (marker `model`); here the session and
the tokenizer are fakes, so these tests pin the wiring around them.
"""

from __future__ import annotations

from core.reranker import BATCH, MAX_TOKENS, RERANK_MODELS, OnnxReranker
from tests.helpers import FakeOnnxSession, FakePairTokenizer

SPEC = RERANK_MODELS["minilm6"]


def make(inputs=("input_ids", "attention_mask", "token_type_ids"), vocab=None, batch_size=BATCH):
    session = FakeOnnxSession(inputs=inputs)
    tokenizer = FakePairTokenizer(vocab=vocab)
    rr = OnnxReranker(SPEC, session=session, tokenizer=tokenizer, batch_size=batch_size)
    return rr, session, tokenizer


def test_score_returns_one_logit_per_passage_in_input_order():
    rr, _, tok = make()
    assert rr.score("q", ["a", "bbb", "cc"]) == [1.0, 3.0, 2.0]
    assert tok.batches == [[("q", "a"), ("q", "bbb"), ("q", "cc")]]


def test_default_scores_one_pair_per_call():
    # measured on the laptop (M7a log): unpadded single pairs beat batches of 16 by 2-3x
    assert BATCH == 1
    rr, session, _ = make()
    rr.score("q", ["a", "bb", "ccc"])
    assert [f["input_ids"].shape[0] for f in session.feeds] == [1, 1, 1]


def test_score_batches_by_batch_size():
    rr, session, _ = make(batch_size=16)
    scores = rr.score("q", ["x" * (i + 1) for i in range(33)])
    assert [f["input_ids"].shape[0] for f in session.feeds] == [16, 16, 1]
    assert scores == [float(i + 1) for i in range(33)]


def test_feeds_only_the_inputs_the_model_declares():
    rr, session, _ = make(inputs=("input_ids", "attention_mask"))
    rr.score("q", ["a"])
    assert set(session.feeds[0]) == {"input_ids", "attention_mask"}
    rr2, session2, _ = make()
    rr2.score("q", ["a"])
    assert set(session2.feeds[0]) == {"input_ids", "attention_mask", "token_type_ids"}
    assert session2.feeds[0]["token_type_ids"].tolist() == [[0, 1, 1]]


def test_empty_passages_never_call_the_session():
    rr, session, tok = make()
    assert rr.score("q", []) == []
    assert session.feeds == [] and tok.batches == []


def test_long_pair_is_truncated():
    _, _, tok = make()
    assert MAX_TOKENS == 512
    assert tok.truncation == {"max_length": 512, "strategy": "longest_first"}


def test_padding_is_batch_longest_with_the_models_pad_token():
    # gte's tokenizer.json ships Fixed(8000) padding: the reranker must replace it
    _, _, tok = make(vocab={"[PAD]": 50283})
    assert tok.padding == {"pad_id": 50283, "pad_token": "[PAD]", "length": None}


def test_models_are_pinned_to_a_revision_and_a_file():
    assert set(RERANK_MODELS) == {
        "minilm6",
        "minilm6_q8arm",
        "minilm12",
        "mxbai_xs",
        "mxbai_xs_q",
        "gte_mb",
        "gte_mb_q8",
    }
    for key, spec in RERANK_MODELS.items():
        assert spec.key == key
        assert len(spec.revision) == 40 and spec.onnx_file.startswith("onnx/")
        assert spec.quantized == (spec.onnx_file != "onnx/model.onnx")


def test_files_come_from_the_given_cache_dir(monkeypatch):
    import core.reranker as reranker

    calls = []
    monkeypatch.setattr(
        reranker,
        "hf_hub_download",
        lambda repo, name, revision, cache_dir=None: calls.append((name, cache_dir)) or name,
    )
    reranker.ensure_reranker_files(SPEC, cache_dir="/models")
    assert calls == [
        ("onnx/model.onnx", "/models"),
        ("tokenizer.json", "/models"),
        ("tokenizer_config.json", "/models"),
    ]


class _VaryingTokenizer(FakePairTokenizer):
    """Pads like the real tokenizer: every encoding has the batch's longest length,
    real tokens = 2 + len(passage), the rest pad id 0. ids[1] = len(passage)."""

    def encode_batch(self, pairs):
        self.batches.append(list(pairs))
        width = max(2 + len(p) for _, p in pairs)
        out = []
        for _, p in pairs:
            n = 2 + len(p)
            ids = [101, len(p)] + [7] * (n - 2)
            out.append(
                type(
                    "E",
                    (),
                    {
                        "ids": ids + [0] * (width - n),
                        "attention_mask": [1] * n + [0] * (width - n),
                        "type_ids": [0] * width,
                    },
                )()
            )
        return out


def test_batches_group_similar_lengths_and_trim_padding():
    # long passages must not make the short ones pay for their padding
    session = FakeOnnxSession()
    rr = OnnxReranker(SPEC, session=session, tokenizer=_VaryingTokenizer(), batch_size=16)
    lengths = [40, 3] * 16  # interleaved: in input order every batch would be 42 wide
    scores = rr.score("q", ["x" * n for n in lengths])
    assert scores == [float(n) for n in lengths]  # input order kept
    widths = sorted(f["input_ids"].shape[1] for f in session.feeds)
    assert widths == [5, 42]  # 16 short pairs in one batch, trimmed to their own width
