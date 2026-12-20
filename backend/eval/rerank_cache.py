"""
backend/eval/rerank_cache.py

Cross-encoder scores cached on disk for the M7a `dev` grid. A score depends only on the
model file and the (query, text) pair, so every pool depth and both prior settings reuse
one scoring pass per model. Key = sha256 of (model key, revision, ONNX file, query,
text). Default file: data_pipeline/data/rerank_cache.sqlite (gitignored).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

DEFAULT_CACHE = (
    Path(__file__).resolve().parents[2] / "data_pipeline" / "data" / "rerank_cache.sqlite"
)


def _key(spec, query: str, text: str) -> str:
    blob = json.dumps([spec.key, spec.revision, spec.onnx_file, query, text], ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class ScoreCache:
    def __init__(self, path: Path = DEFAULT_CACHE) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path))
        self._db.execute("CREATE TABLE IF NOT EXISTS scores (key TEXT PRIMARY KEY, score REAL)")
        self._db.commit()

    def scores(self, reranker, query: str, texts: list[str]) -> list[float]:
        """Scores for `texts` in order; only the pairs not cached reach the model."""
        keys = [_key(reranker.spec, query, t) for t in texts]
        known: dict[str, float] = {}
        for i in range(0, len(keys), 500):  # sqlite's variable limit
            chunk = keys[i : i + 500]
            marks = ",".join("?" * len(chunk))
            rows = self._db.execute(f"SELECT key, score FROM scores WHERE key IN ({marks})", chunk)
            known.update(rows)
        missing: dict[str, str] = {}
        for k, t in zip(keys, texts, strict=True):
            if k not in known and k not in missing:
                missing[k] = t
        if missing:
            new = reranker.score(query, list(missing.values()))
            fresh = dict(zip(missing, new, strict=True))
            self._db.executemany("INSERT OR REPLACE INTO scores VALUES (?, ?)", fresh.items())
            self._db.commit()
            known.update(fresh)
        return [float(known[k]) for k in keys]
