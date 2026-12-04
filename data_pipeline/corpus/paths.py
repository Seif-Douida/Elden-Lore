"""File locations for the corpus build, anchored on this package (not the cwd)."""

from __future__ import annotations

import re
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent.parent  # .../data_pipeline
DATA_DIR = PIPELINE_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"
BUILDS_DIR = DATA_DIR / "builds"
DISCOVERED_FILE = DATA_DIR / "discovered_urls.jsonl"
OLD_CHUNKS_FILE = DATA_DIR / "chunks.jsonl"  # today's corpus, for the report's diff
EMBED_CACHE_FILE = DATA_DIR / "embed_cache.sqlite"
SNAPSHOTS_DIR = DATA_DIR / "snapshots"  # gitignored, like all of data/

BUILD_ID_RE = re.compile(r"^[a-z0-9_]+$")


def build_dir(build_id: str) -> Path:
    """`builds/<build_id>`; the id also names the Qdrant collection, so it is restricted."""
    if not BUILD_ID_RE.fullmatch(build_id or ""):
        raise ValueError(f"build id must match {BUILD_ID_RE.pattern}: {build_id!r}")
    return BUILDS_DIR / build_id
