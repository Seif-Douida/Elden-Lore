"""Retriever logic that doesn't need a live Qdrant: filter construction, the
additive structural boost (LOCKED: no neural reranker) and result post-processing.
Real-Qdrant behaviour is covered in tests/integration.
"""

from __future__ import annotations

import pytest
from qdrant_client.models import MatchAny, MatchValue, Range

from core.retriever import (
    BREADCRUMB_BOOST,
    CHUNKTYPE_BOOST,
    DIVERSITY_PENALTY,
    QUERY_INSTRUCTION,
    SECTION_BOOST,
    SUBJECT_BOOST,
    Retriever,
)
from tests.helpers import FakeQdrantClient, FakeVectorModel, make_chunk, payload

conds = Retriever._facet_conditions


def by_key(conditions) -> dict:
    return {c.key: c for c in conditions}


# ── facet → Qdrant condition ─────────────────────────────────────────────────


def test_bool_and_keyword_facets_become_exact_matches():
    c = by_key(conds({"dlc": True, "weapon_type": "Katanas"}))
    assert c["dlc"].match == MatchValue(value=True)
    assert c["weapon_type"].match == MatchValue(value="Katanas")


def test_list_facets_become_match_any_without_empty_values():
    c = by_key(conds({"weak_to": ["Fire", "", None, "Holy"]}))
    assert c["weak_to"].match == MatchAny(any=["Fire", "Holy"])


@pytest.mark.parametrize(
    "facets", [{"weak_to": []}, {"weak_to": [None, ""]}, {"dlc": None}, {"weapon_type": ""}]
)
def test_empty_values_never_produce_a_condition(facets):
    """An empty MatchAny makes Qdrant panic; empty values must be skipped."""
    assert conds(facets) == []


def test_scaling_min_expands_to_all_grades_at_or_above_and_scopes_to_weapons():
    c = by_key(conds({"scaling_dex_min": "c"}))
    assert set(c["scaling_dex"].match.any) == {"S", "A", "B", "C"}
    assert c["breadcrumb"].match == MatchValue(value="Weapons")


def test_scaling_max_expands_to_all_grades_at_or_below():
    c = by_key(conds({"scaling_str_max": "D"}))
    assert set(c["scaling_str"].match.any) == {"D", "E"}


def test_unknown_scaling_grade_is_ignored_but_weapon_scope_remains():
    c = conds({"scaling_int_min": "Z"})
    assert [x.key for x in c] == ["breadcrumb"]


def test_numeric_ranges():
    c = by_key(conds({"weight_min": 10, "fp_cost_max": "25"}))
    assert c["weight"].range == Range(gte=10.0)
    assert c["fp_cost"].range == Range(lte=25.0)


def test_non_numeric_range_values_are_skipped():
    assert conds({"weight_min": "heavy"}) == []


def test_no_facets_no_conditions():
    assert conds(None) == [] and conds({}) == []


# ── structural boost ─────────────────────────────────────────────────────────


def test_boost_adds_each_matching_signal_once():
    c = make_chunk("Radahn", score=0.70, section_heading="Drops", breadcrumb=["Bosses"])
    Retriever._apply_boost([c], "drops", True, True, True, False)
    assert c.boost == pytest.approx(SECTION_BOOST + BREADCRUMB_BOOST)
    assert c.final_score == pytest.approx(0.70 + SECTION_BOOST + BREADCRUMB_BOOST)


def test_section_boost_matches_the_last_heading_of_a_path():
    # M4 corpora store heading paths; a parent heading alone must not earn the boost.
    parent_only = make_chunk("Radahn", score=0.70, section_heading="Drops › Notes", breadcrumb=[])
    last = make_chunk("Radahn", section_heading="Boss Guide › Fight Strategy", breadcrumb=[])
    plain = make_chunk("Radahn", section_heading="Drops", breadcrumb=[])
    Retriever._apply_boost([parent_only, plain], "drops", True, True, True, False)
    Retriever._apply_boost([last], "strategy", True, True, True, False)
    assert parent_only.boost == 0.0
    assert plain.boost == pytest.approx(SECTION_BOOST)
    assert last.boost == pytest.approx(SECTION_BOOST)


def test_heading_separator_is_the_corpus_one():
    from core.retriever import HEADING_SEP
    from corpus.parse import SECTION_SEP

    assert HEADING_SEP == SECTION_SEP


def test_chunktype_boost_for_dialogue_intent():
    c = make_chunk(
        "Alexander", chunk_type="dialogue", section_heading="Dialogue", breadcrumb=["NPCs"]
    )
    Retriever._apply_boost([c], "dialogue", True, True, True, False)
    assert c.boost == pytest.approx(SECTION_BOOST + BREADCRUMB_BOOST + CHUNKTYPE_BOOST)


def test_boost_weights_stay_small_relative_to_vector_scores():
    """LOCKED design: the vector score dominates; boosts only reorder near-ties."""
    total = SECTION_BOOST + BREADCRUMB_BOOST + CHUNKTYPE_BOOST + SUBJECT_BOOST
    assert total <= 0.25


def test_unknown_intent_gives_no_boost():
    c = make_chunk("X", section_heading="Drops")
    Retriever._apply_boost([c], "not-an-intent", True, True, True, False)
    assert c.boost == 0.0


def test_diversity_penalty_hits_the_third_chunk_from_the_same_page_onwards():
    page = [make_chunk("Walkthrough", url="u1", score=0.8 - i / 100) for i in range(4)]
    Retriever._apply_boost(page, None, False, False, False, True)
    assert [c.boost for c in page] == [0.0, 0.0, -DIVERSITY_PENALTY, -DIVERSITY_PENALTY]


# ── retrieve(): post-processing with fake model + client ─────────────────────


def make_retriever(points):
    model = FakeVectorModel([0.5, 0.5])
    client = FakeQdrantClient(points)
    return Retriever(model=model, client=client, collection="test_coll"), model, client


def test_query_gets_the_bge_instruction_prefix_and_uses_the_injected_collection():
    r, model, client = make_retriever([(0.8, payload("A"))])
    r.retrieve("where is moonveil")
    assert model.encoded == [f"{QUERY_INSTRUCTION} where is moonveil"]
    assert client.query_calls[0]["collection_name"] == "test_coll"


def test_every_call_fetches_fetch_k_then_cuts_to_k():
    # M5a F1: a call without boosts fetched only k, so after the duplicate cut the eval's
    # vector/filters arms ranked fewer than k chunks. Every call now fetches fetch_k.
    points = [(0.90 - i / 100, payload(f"P{i}", raw_text=f"text {i}")) for i in range(8)]
    points.insert(1, (0.895, payload("Copy", raw_text="text 0")))
    r, _, client = make_retriever(points)
    plain = r.retrieve("q", k=5)
    r.retrieve("q", k=5, intent="drops", boost_section=True, fetch_k=40)
    assert [c["limit"] for c in client.query_calls] == [40, 40]
    assert [c.title for c in plain] == ["P0", "P1", "P2", "P3", "P4"]


def test_subject_boost_lifts_the_entitys_own_page_above_a_mere_mention():
    points = [
        (0.75, payload("Rennala Lore Mention", subject="Larval Tear", entities=["Rennala"])),
        (0.72, payload("Rennala", subject="Rennala", entities=["Rennala"])),
    ]
    r, _, _ = make_retriever(points)
    out = r.retrieve("who is rennala", entities=["Rennala"])
    assert [c.title for c in out] == ["Rennala", "Rennala Lore Mention"]
    assert out[0].boost == pytest.approx(SUBJECT_BOOST)


def test_subject_boost_off_keeps_the_vector_order():
    # The eval's "filters" arm (M5a) measures filters without any boost.
    points = [
        (0.75, payload("Rennala Lore Mention", subject="Larval Tear", entities=["Rennala"])),
        (0.72, payload("Rennala", subject="Rennala", entities=["Rennala"])),
    ]
    r, _, _ = make_retriever(points)
    out = r.retrieve("who is rennala", entities=["Rennala"], subject_boost=False)
    assert [c.title for c in out] == ["Rennala Lore Mention", "Rennala"]
    assert [c.boost for c in out] == [0.0, 0.0]


def test_identical_passages_on_different_pages_are_deduplicated():
    same = "Fight strategy text shared by the boss page and a walkthrough."
    points = [
        (0.80, payload("Margit", raw_text=same)),
        (0.79, payload("Walkthrough", raw_text=same)),
        (0.70, payload("Margit Stats", raw_text="Weak to Slash.")),
    ]
    r, _, _ = make_retriever(points)
    out = r.retrieve("how to beat margit")
    assert [c.title for c in out] == ["Margit", "Margit Stats"]


def test_results_are_truncated_to_k():
    r, _, _ = make_retriever([(0.9 - i / 100, payload(f"P{i}")) for i in range(10)])
    assert len(r.retrieve("q", k=3, diversity_penalty=True)) == 3


def test_empty_search_returns_empty():
    r, _, _ = make_retriever([])
    assert r.retrieve("q") == []


def test_urls_filter_is_a_match_any_on_url():
    """M7a graph source: restrict a search to a page neighbourhood (eval only)."""
    client = FakeQdrantClient([])
    r = Retriever(model=FakeVectorModel(), client=client, collection="c")
    r.retrieve("q", urls=["https://wiki.example/A", "https://wiki.example/B"])
    conds = client.query_calls[0]["query_filter"].must
    url = [c for c in conds if c.key == "url"]
    assert len(url) == 1 and isinstance(url[0].match, MatchAny)
    assert url[0].match.any == ["https://wiki.example/A", "https://wiki.example/B"]
    r.retrieve("q", urls=[])  # never an empty MatchAny (Qdrant panics)
    assert client.query_calls[1]["query_filter"] is None
