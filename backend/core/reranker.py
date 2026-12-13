"""
backend/core/reranker.py

Serving-time cross-encoder on ONNX Runtime, no torch (M7a).

Scores (query, passage) pairs the way sentence-transformers' CrossEncoder does with
max_length=512 and an identity activation: the pair is encoded by the model's own
tokenizer, truncated longest_first at 512 tokens, padded to the longest pair in the
batch with the model's pad token, and the single output logit is the score.

Every model is pinned to a revision and an ONNX file. Parity with the torch model:
  - backend/eval/rerank_parity.py (local): synthetic pairs, max |diff| <= 1e-3
  - tests/serving/test_reranker_golden.py (CI, marker `model`): committed torch scores
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from huggingface_hub import hf_hub_download

from core.embedder import build_session

MAX_TOKENS = 512  # CrossEncoder(max_length=512), as in M4c's H3
# One pair per call: no padding at all. Measured on the laptop (M7a log), a profile-shaped
# pool of 40 took 1.19 s at batch 1 and 2.74 s at batch 16 (MiniLM-L-6, 4 threads).
BATCH = 1
TOKENIZER_FILE = "tokenizer.json"
TOKENIZER_CONFIG_FILE = "tokenizer_config.json"


@dataclass(frozen=True)
class RerankerSpec:
    key: str
    model_id: str
    revision: str
    onnx_file: str
    quantized: bool


def _spec(key: str, model_id: str, revision: str, onnx_file: str = "onnx/model.onnx"):
    return RerankerSpec(key, model_id, revision, onnx_file, onnx_file != "onnx/model.onnx")


_MINILM6 = ("cross-encoder/ms-marco-MiniLM-L-6-v2", "c5ee24cb16019beea0893ab7796b1df96625c6b8")
_MINILM12 = ("cross-encoder/ms-marco-MiniLM-L-12-v2", "7b0235231ca2674cb8ca8f022859a6eba2b1c968")
_MXBAI_XS = ("mixedbread-ai/mxbai-rerank-xsmall-v1", "b5c6e9da73abc3711f593f705371cdbe9e0fe422")
_GTE_MB = ("Alibaba-NLP/gte-reranker-modernbert-base", "f7481e6055501a30fb19d090657df9ec1f79ab2c")

# The servable files (design §3): each model's fp32 export plus the named quantized file.
RERANK_MODELS: dict[str, RerankerSpec] = {
    s.key: s
    for s in (
        _spec("minilm6", *_MINILM6),
        _spec("minilm6_q8arm", *_MINILM6, "onnx/model_qint8_arm64.onnx"),
        _spec("minilm12", *_MINILM12),
        _spec("mxbai_xs", *_MXBAI_XS),
        _spec("mxbai_xs_q", *_MXBAI_XS, "onnx/model_quantized.onnx"),
        _spec("gte_mb", *_GTE_MB),
        _spec("gte_mb_q8", *_GTE_MB, "onnx/model_int8.onnx"),
    )
}


def ensure_reranker_files(
    spec: RerankerSpec, cache_dir: str | None = None
) -> tuple[Path, Path, Path]:
    """Download (or reuse from the HF cache) the pinned ONNX file, tokenizer.json and
    tokenizer_config.json (where the pad token is named). `cache_dir` overrides
    HF_HOME's cache (the VM bench keeps reranker files apart from the image's)."""
    paths = [
        hf_hub_download(spec.model_id, name, revision=spec.revision, cache_dir=cache_dir)
        for name in (spec.onnx_file, TOKENIZER_FILE, TOKENIZER_CONFIG_FILE)
    ]
    return Path(paths[0]), Path(paths[1]), Path(paths[2])


def _pad_token(tokenizer_config: Path) -> str:
    token = json.loads(tokenizer_config.read_text(encoding="utf-8")).get("pad_token")
    if isinstance(token, dict):  # AddedToken form
        token = token.get("content")
    return token or "[PAD]"


class OnnxReranker:
    """Cross-encoder scorer. `session` / `tokenizer` are injection points for tests;
    the defaults load the pinned files of `spec`."""

    def __init__(
        self,
        spec: RerankerSpec,
        session=None,
        tokenizer=None,
        threads: int | None = None,
        pad_token: str = "[PAD]",
        cache_dir: str | None = None,
        batch_size: int = BATCH,
    ) -> None:
        self.spec = spec
        self.batch_size = batch_size
        if session is None or tokenizer is None:
            onnx_path, tokenizer_path, config_path = ensure_reranker_files(spec, cache_dir)
        if tokenizer is None:
            from tokenizers import Tokenizer

            tokenizer = Tokenizer.from_file(str(tokenizer_path))
            pad_token = _pad_token(config_path)
        if session is None:
            session = build_session(onnx_path, threads)
        pad_id = tokenizer.token_to_id(pad_token)
        if pad_id is None:
            raise ValueError(f"{spec.key}: pad token {pad_token!r} not in the vocabulary")
        tokenizer.enable_truncation(max_length=MAX_TOKENS, strategy="longest_first")
        # length=None = pad to the longest pair in the batch. Some exports ship a fixed
        # padding (gte: 8000 tokens), which this replaces.
        tokenizer.enable_padding(pad_id=pad_id, pad_token=pad_token, length=None)
        self._tokenizer = tokenizer
        self._session = session
        self._input_names = {i.name for i in session.get_inputs()}

    def score(self, query: str, passages: list[str]) -> list[float]:
        """Raw logits, one per passage, in input order.

        The pool is tokenized once (right-padded to its longest pair), then scored in
        batches of `batch_size` pairs of similar length, each trimmed to its own longest
        pair, so short passages never pay for a long one's padding. Padding is masked:
        the scores don't depend on the batching (golden test)."""
        if not passages:
            return []
        encs = self._tokenizer.encode_batch([(query, p) for p in passages])
        arrays = {
            "input_ids": np.asarray([e.ids for e in encs], dtype=np.int64),
            "attention_mask": np.asarray([e.attention_mask for e in encs], dtype=np.int64),
            "token_type_ids": np.asarray([e.type_ids for e in encs], dtype=np.int64),
        }
        lengths = arrays["attention_mask"].sum(axis=1)
        order = np.argsort(-lengths, kind="stable")
        scores = np.zeros(len(passages), dtype=np.float64)
        for start in range(0, len(passages), self.batch_size):
            idx = order[start : start + self.batch_size]
            width = int(lengths[idx].max())
            feeds = {
                name: values[idx, :width]
                for name, values in arrays.items()
                if name in self._input_names
            }
            logits = np.asarray(self._session.run(None, feeds)[0])
            scores[idx] = logits[:, 0]
        return [float(x) for x in scores]
