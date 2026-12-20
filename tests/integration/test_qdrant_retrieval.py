"""Retriever against a REAL Qdrant (filters, rosters, vector search).

Runs only with `-m integration`. Uses a throwaway collection built with the
production payload-index schema (data_pipeline/corpus/load.py) and SYNTHETIC points,
with no wiki text, and deletes it afterwards. It refuses to touch any collection
not named `elden_ring_test_*`, so it is safe next to the real `elden_ring`.

    docker compose up -d
    uv run pytest -m integration
"""

from __future__ import annotations

import os
import uuid

import numpy as np
import pytest

from core.retriever import Retriever
from tests.helpers import FakeVectorModel

pytestmark = pytest.mark.integration

DIM = 16
TEST_PREFIX = "elden_ring_test_"

WEAPONS = ["Equipment & Magic", "Weapons", "Katanas"]
ARMOR = ["Equipment & Magic", "Armor"]
SORCERIES = ["Equipment & Magic", "Magic", "Sorceries"]

# (title, section, extra payload). Every point gets its own unit vector.
DOCS: list[tuple[str, str, dict]] = [
    (
        "Moonveil",
        "Overview",
        dict(
            breadcrumb=WEAPONS,
            weapon_type="Katanas",
            scaling_dex="B",
            scaling_int="C",
            weight=6.5,
            dlc=False,
        ),
    ),
    (
        "Moonveil",
        "Stats",
        dict(
            breadcrumb=WEAPONS,
            weapon_type="Katanas",
            scaling_dex="B",
            scaling_int="C",
            weight=6.5,
            dlc=False,
        ),
    ),
    (
        "Uchigatana",
        "Overview",
        dict(
            breadcrumb=WEAPONS,
            weapon_type="Katanas",
            scaling_dex="C",
            scaling_str="D",
            weight=5.5,
            dlc=False,
        ),
    ),
    (
        "Uchigatana +1",
        "Overview",
        dict(breadcrumb=WEAPONS, weapon_type="Katanas", scaling_dex="C", weight=5.5, dlc=False),
    ),
    (
        "Star-Lined Sword",
        "Overview",
        dict(breadcrumb=WEAPONS, weapon_type="Katanas", scaling_dex="A", weight=7.0, dlc=True),
    ),
    # A consumable that ALSO carries a scaling grade: must never count as a weapon.
    (
        "Hefty Rock Pot",
        "Overview",
        dict(breadcrumb=["Items", "Consumables"], scaling_dex="C", scaling_str="D", dlc=False),
    ),
    ("Bull-Goat Set", "Overview", dict(breadcrumb=ARMOR, weight=50.0, dlc=False)),
    ("Lionel's Set", "Overview", dict(breadcrumb=ARMOR, weight=48.5, dlc=False)),
    ("Bull-Goat Helm", "Overview", dict(breadcrumb=ARMOR, weight=12.0, dlc=False)),
    ("Glintstone Pebble", "Overview", dict(breadcrumb=SORCERIES, fp_cost=7, dlc=False)),
    ("Comet Azur", "Overview", dict(breadcrumb=SORCERIES, fp_cost=40, dlc=False)),
    (
        "Margit",
        "Overview",
        dict(breadcrumb=["Bosses"], category="boss", weak_to=["Holy", "Slash"], dlc=False),
    ),
    (
        "Godrick",
        "Overview",
        dict(breadcrumb=["Bosses"], category="boss", weak_to=["Fire"], dlc=False),
    ),
    (
        "Godrick",
        "Dialogue",
        dict(breadcrumb=["Bosses"], category="boss", chunk_type="dialogue", dlc=False),
    ),
    # A walkthrough that MENTIONS Moonveil (entity tag) but is not about it.
    (
        "Walkthrough",
        "Gael Tunnel",
        dict(
            breadcrumb=["Guides"],
            doc_type="walkthrough",
            entities=["Moonveil", "Gael Tunnel"],
            dlc=False,
        ),
    ),
]


def _payload(title: str, section: str, extra: dict) -> dict:
    p = {
        "text": f"[{title} · {section}] synthetic",
        "raw_text": f"Synthetic passage: {title} / {section}.",
        "url": f"https://wiki.example/{title.replace(' ', '+')}",
        "title": title,
        "category": "item",
        "doc_type": "page",
        "breadcrumb": [],
        "section_heading": section,
        "chunk_type": "body",
        "entities": [title],
        "image_url": None,
        "source_type": "wiki",
        "subject": title,
    }
    p.update(extra)
    return p


def _vectors(n: int) -> np.ndarray:
    v = np.random.default_rng(7).normal(size=(n, DIM)).astype("float32")
    return v / np.linalg.norm(v, axis=1, keepdims=True)


@pytest.fixture(scope="module")
def qdrant():
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, PointStruct, VectorParams

    from corpus.load import ensure_payload_indexes  # the production index schema

    client = QdrantClient(
        host=os.getenv("QDRANT_TEST_HOST", "localhost"),
        port=int(os.getenv("QDRANT_TEST_PORT", "6333")),
        check_compatibility=False,
        timeout=30,
    )
    name = f"{TEST_PREFIX}{uuid.uuid4().hex[:8]}"
    assert name.startswith(TEST_PREFIX) and name != "elden_ring"
    client.create_collection(name, vectors_config=VectorParams(size=DIM, distance=Distance.COSINE))
    ensure_payload_indexes(client, name)
    vectors = _vectors(len(DOCS))
    client.upsert(
        name,
        points=[
            PointStruct(id=i, vector=vectors[i].tolist(), payload=_payload(*doc))
            for i, doc in enumerate(DOCS)
        ],
        wait=True,
    )
    try:
        yield client, name, vectors
    finally:
        assert name.startswith(TEST_PREFIX)
        client.delete_collection(name)


def retriever_for(qdrant, query_index: int = 0) -> Retriever:
    client, name, vectors = qdrant
    return Retriever(
        model=FakeVectorModel(vectors[query_index].tolist()), client=client, collection=name
    )


def titles(chunks) -> list[str]:
    return [c.title for c in chunks]


# ── vector search + filters ──────────────────────────────────────────────────


def test_query_with_a_stored_vector_returns_that_point_first(qdrant):
    out = retriever_for(qdrant, query_index=11).retrieve("q", k=3)  # Margit's vector
    assert out[0].title == "Margit"


def test_entity_filter_keeps_only_tagged_chunks_and_boosts_the_subject_page(qdrant):
    from core.retriever import SUBJECT_BOOST

    out = retriever_for(qdrant, query_index=14).retrieve("q", k=5, entities=["Moonveil"])
    assert set(titles(out)) == {"Moonveil", "Walkthrough"}  # entity tag, not text match
    boosts = {c.title: c.boost for c in out}
    assert boosts["Moonveil"] == pytest.approx(SUBJECT_BOOST)  # page IS about Moonveil
    assert boosts["Walkthrough"] == 0.0  # merely mentions it


def test_bool_facet_filter(qdrant):
    out = retriever_for(qdrant).retrieve("q", k=20, facets={"dlc": True})
    assert titles(out) == ["Star-Lined Sword"]


def test_scaling_facet_is_scoped_to_weapons(qdrant):
    out = retriever_for(qdrant).retrieve("q", k=20, facets={"scaling_dex_min": "C"})
    assert set(titles(out)) == {"Moonveil", "Uchigatana", "Uchigatana +1", "Star-Lined Sword"}


def test_list_facet_matches_any_value(qdrant):
    out = retriever_for(qdrant).retrieve("q", k=20, facets={"weak_to": ["Fire", "Poison"]})
    assert titles(out) == ["Godrick"]


def test_empty_list_facet_does_not_crash_qdrant(qdrant):
    out = retriever_for(qdrant).retrieve("q", k=3, facets={"weak_to": []})
    assert len(out) == 3


def test_category_and_chunk_type_filters(qdrant):
    r = retriever_for(qdrant)
    assert set(titles(r.retrieve("q", k=20, category="boss"))) == {"Margit", "Godrick"}
    dialogue = r.retrieve("q", k=20, chunk_type="dialogue")
    assert [(c.title, c.chunk_type) for c in dialogue] == [("Godrick", "dialogue")]


def test_numeric_range_facet(qdrant):
    out = retriever_for(qdrant).retrieve("q", k=20, facets={"weight_min": 40})
    assert set(titles(out)) == {"Bull-Goat Set", "Lionel's Set"}


# ── rosters (metadata aggregation, no vector search) ─────────────────────────


def test_enumerate_titles_dedupes_pages_and_upgrade_variants(qdrant):
    assert retriever_for(qdrant).enumerate_titles("Katanas") == [
        "Moonveil",
        "Star-Lined Sword",
        "Uchigatana",
    ]


def test_enumerate_titles_with_a_facet(qdrant):
    assert retriever_for(qdrant).enumerate_titles("Katanas", facets={"dlc": True}) == [
        "Star-Lined Sword"
    ]


def test_enumerate_armor_sets_keeps_only_full_sets(qdrant):
    assert retriever_for(qdrant).enumerate_titles("Armor Sets") == ["Bull-Goat Set", "Lionel's Set"]


def test_enumerate_excludes_walkthroughs_by_default(qdrant):
    assert "Walkthrough" not in retriever_for(qdrant).enumerate_titles("Guides")


def test_enumerate_refuses_an_unbounded_scroll(qdrant):
    assert retriever_for(qdrant).enumerate_titles(doc_type=None) == []


def test_top_by_facet_ranks_heaviest_first(qdrant):
    assert retriever_for(qdrant).top_by_facet("weight", group="Armor") == [
        ("Bull-Goat Set", 50.0),
        ("Lionel's Set", 48.5),
        ("Bull-Goat Helm", 12.0),
    ]


def test_top_by_facet_ranks_only_full_sets_for_armor_sets(qdrant):
    # 2026-12-20: "heaviest armor" compared single pieces with whole sets.
    assert retriever_for(qdrant).top_by_facet("weight", group="Armor Sets") == [
        ("Bull-Goat Set", 50.0),
        ("Lionel's Set", 48.5),
    ]


def test_top_by_facet_ascending_for_cheapest(qdrant):
    ranked = retriever_for(qdrant).top_by_facet("fp_cost", group="Sorceries", desc=False)
    assert ranked == [("Glintstone Pebble", 7), ("Comet Azur", 40)]


# ── M7a: rerank mode and the url filter ──────────────────────────────────────


def test_urls_filter_keeps_only_those_pages(qdrant):
    urls = ["https://wiki.example/Margit", "https://wiki.example/Godrick"]
    out = retriever_for(qdrant).retrieve("q", k=10, urls=urls)
    assert set(titles(out)) == {"Margit", "Godrick"} and len(out) == 3


def test_rerank_mode_merges_both_sources_once_and_honours_k(qdrant):
    from core.pipeline import Pipeline, SearchConfig
    from tests.helpers import FakeReranker, FakeRouter, make_decision

    decision = make_decision(entity_focus=["Moonveil"], intent="location")
    # reverses the pool: the last candidate scores highest
    reranker = FakeReranker(scores=lambda q, ps: [float(i) for i in range(len(ps))])
    search = SearchConfig(rerank=True, pool_n=40)
    pipe = Pipeline(
        FakeRouter(decision), retriever_for(qdrant, 14), reranker=reranker, search=search
    )

    pool, _ = pipe.candidates("q", decision, 40, search)
    sources = {c.source for c in pool}
    raw = [c.chunk.raw_text for c in pool]
    assert sources == {"filtered", "unfiltered"}
    assert len(raw) == len(set(raw)) == len(DOCS)  # every point once, filtered copies kept
    assert {c.chunk.title for c in pool if c.source == "filtered"} == {"Moonveil", "Walkthrough"}

    res = pipe.retrieve_for("q", decision)
    assert len(res.chunks) == 8 and not any("fallback" in n for n in res.notes)
    assert [c.raw_text for c in res.chunks] == list(reversed(raw))[:8]
