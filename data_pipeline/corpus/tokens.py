"""bge-base token counts (the embedder's own tokenizer at the server's pinned revision)."""

from __future__ import annotations

from functools import lru_cache

EMBED_MODEL = "BAAI/bge-base-en-v1.5"
EMBED_REVISION = "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"  # == core.embedder (LOCKED)

# Embedded text (prefix + content) without special tokens; [CLS]/[SEP] make it <= 482 < 512.
MAX_EMBED_TOKENS = 480


@lru_cache(maxsize=1)
def _tokenizer():
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(EMBED_MODEL, revision=EMBED_REVISION)
    tokenizer.model_max_length = 1_000_000  # we count long texts on purpose; no truncation
    return tokenizer


@lru_cache(maxsize=200_000)
def count_tokens(text: str) -> int:
    return len(_tokenizer().encode(text, add_special_tokens=False))


def count_with_special(text: str) -> int:
    return len(_tokenizer().encode(text, add_special_tokens=True))
