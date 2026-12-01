"""OnnxEmbedder: the serving-time query embedder (ONNX Runtime, no torch).

It must reproduce sentence-transformers' bge-base-en-v1.5 behaviour: CLS pooling,
L2 normalisation, truncation at 512 tokens. Real-model parity is checked by
tests/serving/test_embedder_golden.py (marker `model`); here the ONNX session and
the tokenizer are fakes, so these tests pin the wiring around them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pytest

import core.embedder as embedder
from core.embedder import EMBED_MODEL_ID, EMBED_REVISION, MAX_TOKENS, OnnxEmbedder


@dataclass
class FakeEncoding:
    ids: list[int]
    attention_mask: list[int]
    type_ids: list[int]


@dataclass
class FakeTokenizer:
    truncation: dict | None = None
    padding_disabled: bool = False
    encoded: list[str] = field(default_factory=list)

    def enable_truncation(self, max_length, **kwargs):
        self.truncation = {"max_length": max_length, **kwargs}

    def no_padding(self):
        self.padding_disabled = True

    def encode(self, text):
        self.encoded.append(text)
        n = 4
        return FakeEncoding(ids=[101, 7, 8, 102][:n], attention_mask=[1] * n, type_ids=[0] * n)


@dataclass
class FakeInput:
    name: str


class FakeSession:
    """Returns a (1, seq, dim) hidden state whose rows are all different, so the
    test can tell which token was pooled."""

    def __init__(self, inputs=("input_ids", "attention_mask", "token_type_ids"), dim=3):
        self._inputs = [FakeInput(n) for n in inputs]
        self.dim = dim
        self.feeds: list[dict] = []

    def get_inputs(self):
        return self._inputs

    def run(self, output_names, feeds):
        self.feeds.append(feeds)
        seq = feeds["input_ids"].shape[1]
        hidden = np.arange(seq * self.dim, dtype=np.float32).reshape(1, seq, self.dim) + 3.0
        return [hidden]


def make(**session_kwargs):
    session = FakeSession(**session_kwargs)
    tokenizer = FakeTokenizer()
    return OnnxEmbedder(session=session, tokenizer=tokenizer), session, tokenizer


def test_cls_token_is_pooled():
    emb, _, _ = make()
    vec = emb.encode("who is ranni", normalize_embeddings=False)
    # row 0 of the fake hidden state is [3, 4, 5]; any other row would differ
    assert vec.tolist() == [3.0, 4.0, 5.0]


def test_output_is_l2_normalised():
    emb, _, _ = make()
    vec = emb.encode("who is ranni")
    assert vec.shape == (3,)
    assert vec.dtype == np.float32
    assert np.linalg.norm(vec) == pytest.approx(1.0, abs=1e-6)
    expected = np.array([3.0, 4.0, 5.0]) / np.linalg.norm([3.0, 4.0, 5.0])
    assert np.allclose(vec, expected, atol=1e-6)


def test_normalize_false_returns_raw_cls():
    emb, _, _ = make()
    assert np.linalg.norm(emb.encode("x", normalize_embeddings=False)) > 1.5


def test_only_declared_inputs_are_fed():
    emb, session, _ = make(inputs=("input_ids", "attention_mask"))
    emb.encode("x")
    assert set(session.feeds[0]) == {"input_ids", "attention_mask"}


def test_inputs_are_int64_batch_of_one():
    emb, session, tokenizer = make()
    emb.encode("who is ranni")
    assert tokenizer.encoded == ["who is ranni"]
    feeds = session.feeds[0]
    assert set(feeds) == {"input_ids", "attention_mask", "token_type_ids"}
    for arr in feeds.values():
        assert arr.dtype == np.int64
        assert arr.shape == (1, 4)
    assert feeds["input_ids"].tolist() == [[101, 7, 8, 102]]


def test_tokenizer_truncates_at_512_without_padding():
    _, _, tokenizer = make()
    assert MAX_TOKENS == 512
    assert tokenizer.truncation["max_length"] == 512
    assert tokenizer.padding_disabled


def test_model_files_are_pinned_to_the_revision(monkeypatch, tmp_path):
    calls = []

    def fake_download(repo_id, filename, revision):
        calls.append((repo_id, filename, revision))
        return str(tmp_path / filename)

    monkeypatch.setattr(embedder, "hf_hub_download", fake_download)
    onnx_path, tok_path = embedder.ensure_model_files()
    assert EMBED_MODEL_ID == "BAAI/bge-base-en-v1.5"
    assert EMBED_REVISION == "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"
    assert calls == [
        ("BAAI/bge-base-en-v1.5", "onnx/model.onnx", EMBED_REVISION),
        ("BAAI/bge-base-en-v1.5", "tokenizer.json", EMBED_REVISION),
    ]
    assert onnx_path.name == "model.onnx"
    assert tok_path.name == "tokenizer.json"


@pytest.mark.parametrize("threads", [None, 2])
def test_session_threads_and_cpu_provider(monkeypatch, threads):
    built = {}

    class RecordingSession:
        def __init__(self, path, sess_options=None, providers=None):
            built.update(path=path, options=sess_options, providers=providers)

    monkeypatch.setattr(embedder.ort, "InferenceSession", RecordingSession)
    embedder.build_session("model.onnx", threads=threads)
    assert built["path"] == "model.onnx"
    assert built["providers"] == ["CPUExecutionProvider"]
    if threads is None:
        assert built["options"].intra_op_num_threads == 0  # ONNX Runtime's default
    else:
        assert built["options"].intra_op_num_threads == 2
        assert built["options"].inter_op_num_threads == 1
