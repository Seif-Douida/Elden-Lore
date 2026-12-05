"""Embed a build's chunks: builds/<id>/embeddings/{vectors.npy, ids.npy, payloads.jsonl, meta.json}.

Every chunk's `text` is embedded with bge-base-en-v1.5 (sentence-transformers, GPU, normalised) at
the server's pinned revision. A content cache (sqlite, key = sha256 of model, revision and text)
means a rebuild encodes only texts it has not seen; it replaces merge_embeddings.py and
--skip-existing, which keyed on positions or ids and could reuse stale vectors. The cache commits
after every batch, so an interrupted run resumes where it stopped.

meta.json is written last and removed first: a build whose embedding did not finish has none, and
loading refuses it.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np

from corpus.build import write_json

EMBED_MODEL = "BAAI/bge-base-en-v1.5"
# The server's pinned revision (backend/core/embedder.py); a test keeps the two equal.
EMBED_REVISION = "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"
VECTOR_DIM = 768
EMBED_BATCH = 32  # fits the 4 GB card

Encoder = Callable[[list[str]], np.ndarray]


def point_id(chunk_id: str) -> int:
    """16-char hex chunk_id → uint64 point id (deterministic, idempotent)."""
    return int(chunk_id, 16)


def to_payload(chunk: dict) -> dict:
    payload = {
        "text": chunk["text"],
        "raw_text": chunk["raw_text"],
        "url": chunk["url"],
        "title": chunk["title"],
        "category": chunk["category"],
        "doc_type": chunk["doc_type"],
        "breadcrumb": chunk["breadcrumb"],
        "section_heading": chunk["section_heading"],
        "chunk_type": chunk["chunk_type"],
        "entities": chunk["entities"],
        "image_url": chunk["image_url"],
        "source_type": chunk.get("source_type", "wiki"),
        "stats": chunk.get("stats", {}),  # full stat card (grounding, Stats chunk)
    }
    # Flat facets (dlc, subject, weapon_type, scaling_*, weight, fp_cost, weak_to)
    # are spread to top-level keys so Qdrant can index + filter them.
    payload.update(chunk.get("facets", {}))
    return payload


def text_key(text: str) -> str:
    return hashlib.sha256(f"{EMBED_MODEL}\x00{EMBED_REVISION}\x00{text}".encode()).hexdigest()


class EmbedCache:
    """sqlite map: text key → float32 vector bytes."""

    _SELECT_BATCH = 500  # stays under sqlite's bound-variable limit

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, vec BLOB)")
        self._db.commit()

    def get_many(self, keys: Iterable[str]) -> dict[str, np.ndarray]:
        keys = list(dict.fromkeys(keys))
        found: dict[str, np.ndarray] = {}
        for start in range(0, len(keys), self._SELECT_BATCH):
            part = keys[start : start + self._SELECT_BATCH]
            marks = ",".join("?" * len(part))
            rows = self._db.execute(f"SELECT key, vec FROM vectors WHERE key IN ({marks})", part)
            found.update((k, np.frombuffer(v, dtype=np.float32).copy()) for k, v in rows)
        return found

    def put_many(self, items: Iterable[tuple[str, np.ndarray]]) -> None:
        rows = [(k, np.asarray(v, dtype=np.float32).tobytes()) for k, v in items]
        self._db.executemany("INSERT OR REPLACE INTO vectors (key, vec) VALUES (?, ?)", rows)
        self._db.commit()

    def close(self) -> None:
        self._db.close()


def _usable(vec: np.ndarray) -> bool:
    return bool(np.isfinite(vec).all() and np.linalg.norm(vec) >= 1e-6)


def check_vectors(vectors: np.ndarray, ids: np.ndarray) -> tuple[dict, bool]:
    """The sanity checks of the old embed.py, plus: an empty build is not ok."""
    n = len(vectors)
    norms = np.linalg.norm(vectors, axis=1) if n else np.zeros(0)
    unique_ids = len(np.unique(ids))
    checks = {
        "rows": n,
        "vector_dim": int(vectors.shape[1]),
        "rows_with_nan": int(np.isnan(vectors).any(axis=1).sum()),
        "rows_with_inf": int(np.isinf(vectors).any(axis=1).sum()),
        "zero_norm_rows": int((norms < 1e-6).sum()),
        "unique_ids": unique_ids,
        "id_collisions": n - unique_ids,
        "norm_min": float(np.nanmin(norms)) if n else None,
        "norm_max": float(np.nanmax(norms)) if n else None,
    }
    ok = (
        n > 0
        and checks["rows_with_nan"] == 0
        and checks["rows_with_inf"] == 0
        and checks["zero_norm_rows"] == 0
        and checks["id_collisions"] == 0
        and checks["vector_dim"] == VECTOR_DIM
    )
    return checks, ok


def embed_build(
    build_dir: Path, encode: Encoder, cache: EmbedCache, batch: int = EMBED_BATCH
) -> dict:
    out = build_dir / "embeddings"
    out.mkdir(parents=True, exist_ok=True)
    (out / "meta.json").unlink(missing_ok=True)

    # Parse and hash the same bytes: a chunks.jsonl rewritten mid-run then fails load's sha check.
    raw = (build_dir / "chunks.jsonl").read_bytes()
    chunks = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    keys = [text_key(c["text"]) for c in chunks]
    found = cache.get_many(keys)

    todo: dict[str, str] = {}  # key → text, unique, in chunk order
    for key, c in zip(keys, chunks):
        if key not in found:
            todo.setdefault(key, c["text"])
    pending = list(todo.items())
    for start in range(0, len(pending), batch):
        part = pending[start : start + batch]
        vecs = np.asarray(encode([text for _, text in part]), dtype=np.float32)
        fresh = dict(zip((k for k, _ in part), vecs))
        found.update(fresh)
        cache.put_many((k, v) for k, v in fresh.items() if _usable(v))  # never cache a bad vector

    vectors = np.stack([found[k] for k in keys]) if keys else np.zeros((0, VECTOR_DIM), np.float32)
    ids = np.array([point_id(c["chunk_id"]) for c in chunks], dtype=np.uint64)
    checks, ok = check_vectors(vectors, ids)

    np.save(out / "vectors.npy", vectors.astype(np.float32))
    np.save(out / "ids.npy", ids)
    with (out / "payloads.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for c in chunks:
            f.write(json.dumps(to_payload(c), ensure_ascii=False) + "\n")

    meta = {
        "model": EMBED_MODEL,
        "revision": EMBED_REVISION,
        "vector_dim": VECTOR_DIM,
        "count": len(chunks),
        "chunks_sha256": hashlib.sha256(raw).hexdigest(),
        "build_id": build_dir.name,
        "encoded": len(pending),
        "checks": checks,
        "ok": ok,
    }
    write_json(out / "meta.json", meta)
    return meta


def select_device() -> str:
    forced = os.getenv("EMBED_DEVICE")
    if forced:
        return forced
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


def sentence_transformer_encoder(batch: int = EMBED_BATCH, device: str | None = None) -> Encoder:
    """The production encoder: bge-base at the pinned revision, normalised, float32."""
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(
        EMBED_MODEL, revision=EMBED_REVISION, device=device or select_device()
    )

    def encode(texts: list[str]) -> np.ndarray:
        return model.encode(
            texts,
            batch_size=batch,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        ).astype(np.float32)

    return encode
