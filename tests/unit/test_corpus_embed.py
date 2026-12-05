"""Embed stage: payloads, the content cache and meta.json (data_pipeline/corpus/embed.py)."""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pytest

from corpus import build, embed, load
from corpus.chunk import Chunk

WIKI = "https://eldenring.wiki.fextralife.com"
CONTRACT = {
    "text",
    "raw_text",
    "url",
    "title",
    "category",
    "doc_type",
    "breadcrumb",
    "section_heading",
    "chunk_type",
    "entities",
    "image_url",
    "source_type",
    "stats",
}


def chunk(title: str, raw: str, section: str = "Overview", **facets) -> dict:
    url = f"{WIKI}/{title.replace(' ', '+')}"
    return Chunk(
        chunk_id=hashlib.sha1(f"{url}|{section}|{raw}".encode()).hexdigest()[:16],
        text=f"[{title}]\n{raw}",
        raw_text=raw,
        url=url,
        title=title,
        category="item",
        doc_type="page",
        breadcrumb=["Equipment & Magic"],
        section_heading=section,
        chunk_type="body",
        entities=[title],
        image_url=None,
        facets={"dlc": False, "subject": title, **facets},
    ).to_dict()


class FakeEncoder:
    """Deterministic unit vectors per text; records every text it is asked to encode."""

    def __init__(self, bad: set[str] = frozenset()):
        self.seen: list[str] = []
        self.bad = bad

    def __call__(self, texts: list[str]) -> np.ndarray:
        self.seen.extend(texts)
        rows = []
        for text in texts:
            seed = int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)
            v = np.random.default_rng(seed).normal(size=embed.VECTOR_DIM).astype(np.float32)
            rows.append(np.full(embed.VECTOR_DIM, np.nan, np.float32) if text in self.bad else v)
        out = np.stack(rows)
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        return np.where(np.isnan(out), out, out / norms).astype(np.float32)


@pytest.fixture
def make_build(tmp_path):
    def _make(rows: list[dict], build_id: str = "m4_test"):
        out = tmp_path / "builds" / build_id
        out.mkdir(parents=True, exist_ok=True)
        build.write_jsonl(out / "chunks.jsonl", rows)
        return out

    return _make


@pytest.fixture
def cache(tmp_path):
    c = embed.EmbedCache(tmp_path / "embed_cache.sqlite")
    yield c
    c.close()


def test_payload_keeps_the_contract():
    row = chunk("Moonveil", "A katana.", weapon_type="Katanas", scaling_int="B", weight=6.5)
    payload = embed.to_payload(row)
    facet_keys = {"dlc", "subject", "weapon_type", "scaling_int", "weight"}
    assert set(payload) == CONTRACT | facet_keys
    assert payload["weapon_type"] == "Katanas" and payload["source_type"] == "wiki"
    assert embed.point_id(row["chunk_id"]) == int(row["chunk_id"], 16)


def test_revision_matches_the_server():
    from core.embedder import EMBED_MODEL_ID, EMBED_REVISION

    assert embed.EMBED_REVISION == EMBED_REVISION
    assert embed.EMBED_MODEL == EMBED_MODEL_ID


def test_cached_texts_are_not_re_encoded(make_build, cache):
    rows = [chunk("Moonveil", "A katana."), chunk("Malenia", "A boss."), chunk("Ranni", "A witch.")]
    first = FakeEncoder()
    embed.embed_build(make_build(rows), first, cache)
    assert sorted(first.seen) == sorted(r["text"] for r in rows)

    changed = [rows[0], rows[1], chunk("Ranni", "A witch who wants the stars.")]
    second = FakeEncoder()
    out = make_build(changed, "m4_next")
    meta = embed.embed_build(out, second, cache)
    assert second.seen == [changed[2]["text"]]
    assert meta["ok"] and meta["count"] == 3
    # a cached vector is the vector the first build encoded
    vectors = np.load(out / "embeddings" / "vectors.npy")
    assert np.array_equal(vectors[:2], FakeEncoder()([rows[0]["text"], rows[1]["text"]]))


def test_meta_records_the_chunks_sha256(make_build, cache):
    rows = [chunk("Moonveil", "A katana."), chunk("Moonveil", "Hold it.", "Notes")]
    out = make_build(rows)
    meta = embed.embed_build(out, FakeEncoder(), cache)
    expected = hashlib.sha256((out / "chunks.jsonl").read_bytes()).hexdigest()
    assert meta["chunks_sha256"] == expected
    assert (meta["model"], meta["revision"]) == (embed.EMBED_MODEL, embed.EMBED_REVISION)
    assert (meta["build_id"], meta["count"], meta["vector_dim"]) == ("m4_test", 2, 768)
    assert meta["ok"] is True
    emb = out / "embeddings"
    assert json.loads((emb / "meta.json").read_text(encoding="utf-8")) == meta
    assert np.load(emb / "vectors.npy").shape == (2, 768)
    assert np.load(emb / "ids.npy").tolist() == [embed.point_id(r["chunk_id"]) for r in rows]
    payloads = build.read_jsonl(emb / "payloads.jsonl")
    assert [p["raw_text"] for p in payloads] == ["A katana.", "Hold it."]


def test_chunks_rewritten_during_embedding_are_refused_at_load(make_build, cache):
    # meta must hash the bytes that were embedded, not the file as it is when embedding ends
    rows = [chunk("Moonveil", "A katana."), chunk("Malenia", "A boss.")]
    out = make_build(rows)
    embedded = hashlib.sha256((out / "chunks.jsonl").read_bytes()).hexdigest()
    encoder = FakeEncoder()

    def encode_then_rebuild(texts):
        build.write_jsonl(out / "chunks.jsonl", [chunk("Ranni", "A witch.")] * 2)
        return encoder(texts)

    meta = embed.embed_build(out, encode_then_rebuild, cache)
    assert meta["chunks_sha256"] == embedded
    with pytest.raises(load.LoadRefused, match="changed after embedding"):
        load.read_build(out)


def test_bad_vectors_make_meta_not_ok(make_build, cache):
    rows = [chunk("Moonveil", "A katana."), chunk("Malenia", "A boss.")]
    meta = embed.embed_build(make_build(rows), FakeEncoder(bad={rows[1]["text"]}), cache)
    assert meta["ok"] is False
    assert meta["checks"]["rows_with_nan"] == 1
    # a bad vector never enters the cache: the next build encodes that text again
    again = FakeEncoder()
    meta = embed.embed_build(make_build(rows, "m4_next"), again, cache)
    assert again.seen == [rows[1]["text"]] and meta["ok"] is True


def test_id_collisions_make_meta_not_ok(make_build, cache):
    twin = chunk("Moonveil", "A katana.")
    other = {**chunk("Moonveil", "Hold it.", "Notes"), "chunk_id": twin["chunk_id"]}
    meta = embed.embed_build(make_build([twin, other]), FakeEncoder(), cache)
    assert meta["ok"] is False and meta["checks"]["id_collisions"] == 1


def test_a_stale_meta_is_removed_before_embedding(make_build, cache):
    out = make_build([chunk("Moonveil", "A katana.")])
    (out / "embeddings").mkdir()
    (out / "embeddings" / "meta.json").write_text('{"ok": true}', encoding="utf-8")

    def broken(texts):
        raise RuntimeError("GPU out of memory")

    with pytest.raises(RuntimeError):
        embed.embed_build(out, broken, cache)
    assert not (out / "embeddings" / "meta.json").exists()
