"""Load a build into its own Qdrant collection; the alias `elden_ring_live` names the served one.

A collection is never overwritten: loading into an existing name is refused, and so is a build
whose embeddings/meta.json is missing, failed its checks, or no longer matches chunks.jsonl.
Switching the alias is one request (delete + create), so readers see the old target or the new
one, never neither; switching back is the rollback. Snapshots are taken after green only.

Only the local Qdrant is contacted (QDRANT_HOST/PORT, as upload.py did); never the wiki.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

import numpy as np

from corpus import embed, paths

ALIAS = "elden_ring_live"
UPSERT_BATCH = 256
UPSERT_RETRIES = 5
WAIT_CEILING_SEC = 1200  # 20 min
WAIT_POLL_SEC = 10

# Payload indexes as (field, schema-type name), moved verbatim from upload.py. The integration
# tests build their throwaway collection with the exact production schema (ensure_payload_indexes).
PAYLOAD_INDEXES: list[tuple[str, str]] = [
    ("category", "KEYWORD"),
    ("chunk_type", "KEYWORD"),
    ("doc_type", "KEYWORD"),
    ("entities", "KEYWORD"),
    ("breadcrumb", "KEYWORD"),
    ("title", "KEYWORD"),
    # ── facets (structured-stats overhaul) ──
    ("subject", "KEYWORD"),
    ("weapon_type", "KEYWORD"),
    ("dlc", "BOOL"),
    ("scaling_str", "KEYWORD"),
    ("scaling_dex", "KEYWORD"),
    ("scaling_int", "KEYWORD"),
    ("scaling_fai", "KEYWORD"),
    ("scaling_arc", "KEYWORD"),
    ("weak_to", "KEYWORD"),
    ("weight", "FLOAT"),
    ("fp_cost", "INTEGER"),
]


class LoadRefused(Exception):
    """The load or switch would overwrite, or would serve a build that doesn't match its files."""


def ensure_payload_indexes(client, collection_name: str) -> int:
    """Create every payload index (idempotent: existing ones are skipped)."""
    from qdrant_client.models import PayloadSchemaType

    for field, schema in PAYLOAD_INDEXES:
        try:
            client.create_payload_index(
                collection_name, field_name=field, field_schema=PayloadSchemaType[schema]
            )
        except Exception:
            pass  # index already exists
    return len(PAYLOAD_INDEXES)


def collection_name(build_id: str) -> str:
    if not paths.BUILD_ID_RE.fullmatch(build_id or ""):
        raise ValueError(f"build id must match {paths.BUILD_ID_RE.pattern}: {build_id!r}")
    return f"elden_ring_{build_id}"


def read_build(build_dir: Path) -> tuple[dict, np.ndarray, np.ndarray, list[dict]]:
    """meta, vectors, ids, payloads of a finished embedding; LoadRefused if anything disagrees."""
    emb = build_dir / "embeddings"
    meta_path = emb / "meta.json"
    if not meta_path.exists():
        raise LoadRefused(f"{meta_path} is missing: run `embed --build {build_dir.name}` first")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if not meta.get("ok"):
        raise LoadRefused(f"the embedding of {build_dir.name} failed its checks: {meta['checks']}")
    if (meta.get("model"), meta.get("revision")) != (embed.EMBED_MODEL, embed.EMBED_REVISION):
        raise LoadRefused(
            f"embedded with {meta.get('model')}@{meta.get('revision')}, "
            f"the server queries {embed.EMBED_MODEL}@{embed.EMBED_REVISION}"
        )
    chunks_sha = hashlib.sha256((build_dir / "chunks.jsonl").read_bytes()).hexdigest()
    if meta.get("chunks_sha256") != chunks_sha:
        raise LoadRefused("chunks.jsonl changed after embedding: embed again")
    vectors = np.load(emb / "vectors.npy")
    ids = np.load(emb / "ids.npy")
    with (emb / "payloads.jsonl").open(encoding="utf-8") as f:
        payloads = [json.loads(line) for line in f if line.strip()]
    rows = {len(vectors), len(ids), len(payloads)}
    if rows != {meta.get("count")} or vectors.shape[1] != embed.VECTOR_DIM:
        raise LoadRefused(
            f"meta count {meta.get('count')} vs vectors {len(vectors)}, ids {len(ids)}, "
            f"payloads {len(payloads)}, dim {vectors.shape[1]}"
        )
    return meta, vectors, ids, payloads


def wait_for_green(
    client, collection: str, target: int, sleep: Callable[[float], None] = time.sleep
) -> None:
    # Gate on points_count (all rows stored), NOT indexed_vectors_count: Qdrant only
    # HNSW-indexes a segment past indexing_threshold, so indexed can plateau below points.
    waited = 0.0
    while waited <= WAIT_CEILING_SEC:
        info = client.get_collection(collection)
        points = info.points_count or 0
        if str(info.status).lower().endswith("green") and points >= target:
            return
        print(f"  {waited:4.0f}s  status={info.status}  points={points}/{target}", flush=True)
        sleep(WAIT_POLL_SEC)
        waited += WAIT_POLL_SEC
    raise TimeoutError(f"{collection} not green with {target} points after {WAIT_CEILING_SEC}s")


def load_build(
    client, build_dir: Path, collection: str, *, sleep: Callable[[float], None] = time.sleep
) -> int:
    from qdrant_client.models import Distance, OptimizersConfigDiff, PointStruct, VectorParams

    if client.collection_exists(collection):
        raise LoadRefused(f"collection {collection} exists; a build loads into a new name")
    _, vectors, ids, payloads = read_build(build_dir)
    client.create_collection(
        collection_name=collection,
        vectors_config=VectorParams(size=embed.VECTOR_DIM, distance=Distance.COSINE),
        # Hardening (upload.py): one optimization thread = minimal concurrent-write window.
        optimizers_config=OptimizersConfigDiff(max_optimization_threads=1),
    )
    ensure_payload_indexes(client, collection)
    n = len(ids)
    for start in range(0, n, UPSERT_BATCH):
        end = min(start + UPSERT_BATCH, n)
        points = [
            PointStruct(id=int(ids[i]), vector=vectors[i].tolist(), payload=payloads[i])
            for i in range(start, end)
        ]
        for attempt in range(1, UPSERT_RETRIES + 1):
            try:
                client.upsert(collection, points=points, wait=True)
                break
            except Exception as e:
                if attempt == UPSERT_RETRIES:
                    raise
                backoff = min(2**attempt, 30)
                print(f"batch {start}-{end}: {type(e).__name__}, retry in {backoff}s", flush=True)
                sleep(backoff)
    wait_for_green(client, collection, n, sleep)
    return n


def alias_target(client, alias: str = ALIAS) -> str | None:
    for row in client.get_aliases().aliases:
        if row.alias_name == alias:
            return row.collection_name
    return None


def switch_alias(client, collection: str, alias: str = ALIAS) -> str | None:
    """Point `alias` at `collection` in one request; returns the previous target (or None)."""
    from qdrant_client.models import (
        CreateAlias,
        CreateAliasOperation,
        DeleteAlias,
        DeleteAliasOperation,
    )

    if collection == alias or not client.collection_exists(collection):
        raise LoadRefused(f"no collection named {collection}")
    previous = alias_target(client, alias)
    ops = []
    if previous is not None:
        ops.append(DeleteAliasOperation(delete_alias=DeleteAlias(alias_name=alias)))
    ops.append(
        CreateAliasOperation(create_alias=CreateAlias(collection_name=collection, alias_name=alias))
    )
    client.update_collection_aliases(change_aliases_operations=ops)
    return previous


def qdrant_settings() -> dict:
    """Connection settings from the environment, as upload.py read them."""
    https = os.getenv("QDRANT_HTTPS", "").strip().lower() in ("1", "true", "yes", "on")
    return {
        "host": os.getenv("QDRANT_HOST", "localhost"),
        "port": int(os.getenv("QDRANT_PORT", "6333")),
        "api_key": os.getenv("QDRANT_API_KEY") or None,
        "https": https,
    }


def connect(timeout: int = 120):
    from qdrant_client import QdrantClient

    s = qdrant_settings()
    client = QdrantClient(
        host=s["host"],
        port=s["port"],
        api_key=s["api_key"],
        https=s["https"],
        check_compatibility=False,
        timeout=timeout,
    )
    return client, f"{'https' if s['https'] else 'http'}://{s['host']}:{s['port']}"


def create_snapshot(
    client, collection: str, out_dir: Path, base_url: str, api_key: str | None = None
) -> dict:
    """Snapshot `collection`, download it to out_dir, check Qdrant's checksum, then delete the
    server copy (it would pile up in the named volume). Returns file, bytes, sha256."""
    snap = client.create_snapshot(collection_name=collection, wait=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / snap.name
    part = dest.with_name(dest.name + ".part")
    request = urllib.request.Request(
        f"{base_url}/collections/{collection}/snapshots/{snap.name}",
        headers={"api-key": api_key} if api_key else {},
    )
    sha, size = hashlib.sha256(), 0
    with urllib.request.urlopen(request, timeout=600) as response, part.open("wb") as f:
        for block in iter(lambda: response.read(1 << 20), b""):
            sha.update(block)
            f.write(block)
            size += len(block)
    digest = sha.hexdigest()
    if getattr(snap, "checksum", None) and snap.checksum != digest:
        part.unlink()
        raise OSError(f"downloaded snapshot sha256 {digest} != Qdrant's {snap.checksum}")
    part.replace(dest)
    client.delete_snapshot(collection_name=collection, snapshot_name=snap.name, wait=True)
    return {"file": str(dest), "bytes": size, "sha256": digest}
