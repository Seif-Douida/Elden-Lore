"""
backend/core/embedder.py

Serving-time query embedder: BAAI/bge-base-en-v1.5 on ONNX Runtime, no torch.

The corpus is embedded offline by data_pipeline/corpus/embed.py with sentence-transformers
(torch, GPU). Queries are embedded here with the SAME model, exported to ONNX by
BAAI themselves (full precision; fastembed's stock copy of this model is a
quantized export). The steps mirror sentence-transformers' config for this model:
tokenize (truncate at 512 tokens) → last hidden state → CLS token → L2-normalise.

Parity with the torch embedder is a pre-registered gate:
  - backend/eval/embed_parity.py (local): query/passage cosine + top-8 identity
  - tests/serving/test_embedder_golden.py (CI): committed torch vectors, cos ≥ 0.999

`encode(text, normalize_embeddings=True)` has the same call shape as
SentenceTransformer.encode for one string, so the retriever (and its test fakes)
don't care which one they hold.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download

EMBED_MODEL_ID = "BAAI/bge-base-en-v1.5"
# Pinned: a moved upstream file can't silently change our vectors.
EMBED_REVISION = "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"
ONNX_FILE = "onnx/model.onnx"
TOKENIZER_FILE = "tokenizer.json"
MAX_TOKENS = 512  # sentence-transformers' max_seq_length for this model


def ensure_model_files() -> tuple[Path, Path]:
    """Download (or reuse from the HF cache) the pinned ONNX model + tokenizer."""
    onnx_path = hf_hub_download(EMBED_MODEL_ID, ONNX_FILE, revision=EMBED_REVISION)
    tokenizer_path = hf_hub_download(EMBED_MODEL_ID, TOKENIZER_FILE, revision=EMBED_REVISION)
    return Path(onnx_path), Path(tokenizer_path)


def build_session(model_path: str | Path, threads: int | None = None) -> ort.InferenceSession:
    """CPU session. `threads` caps intra-op parallelism (the VM is shared);
    None keeps ONNX Runtime's default (all cores)."""
    options = ort.SessionOptions()
    if threads:
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
    return ort.InferenceSession(
        str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
    )


class OnnxEmbedder:
    """bge-base-en-v1.5 query embedder. `session` / `tokenizer` are injection
    points for tests; the defaults load the pinned model files."""

    def __init__(self, session=None, tokenizer=None, threads: int | None = None) -> None:
        if session is None or tokenizer is None:
            onnx_path, tokenizer_path = ensure_model_files()
        if tokenizer is None:
            from tokenizers import Tokenizer

            tokenizer = Tokenizer.from_file(str(tokenizer_path))
        if session is None:
            session = build_session(onnx_path, threads)
        tokenizer.enable_truncation(max_length=MAX_TOKENS)
        tokenizer.no_padding()  # one query at a time
        self._tokenizer = tokenizer
        self._session = session
        self._input_names = {i.name for i in session.get_inputs()}

    def encode(self, text: str, normalize_embeddings: bool = True) -> np.ndarray:
        enc = self._tokenizer.encode(text)
        candidates = {
            "input_ids": enc.ids,
            "attention_mask": enc.attention_mask,
            "token_type_ids": enc.type_ids,
        }
        feeds = {
            name: np.asarray([values], dtype=np.int64)
            for name, values in candidates.items()
            if name in self._input_names
        }
        hidden = self._session.run(None, feeds)[0]  # (1, seq_len, dim)
        vec = np.asarray(hidden[0, 0], dtype=np.float32)  # CLS pooling
        if normalize_embeddings:
            vec = vec / np.linalg.norm(vec)
        return vec
