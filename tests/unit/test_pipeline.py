"""Pipeline orchestration rules.

Each rule in core/pipeline.py exists because an LLM output used as a HARD
filter once broke retrieval (M1 finding D1). These tests pin every rule so a
refactor can't silently bring a bug back.
"""

from __future__ import annotations

import pytest

from core.pipeline import BROAD_TOP_K, Pipeline, _clean_facets, _detect_superlative
from tests.helpers import FakeRetriever, FakeRouter, make_chunk, make_decision


def run(decision, question="q", retriever=None, history=None):
    retriever = retriever or FakeRetriever(retrieve_results=[[make_chunk("Hit")]])
    router = FakeRouter(decision)
    result = Pipeline(router=router, retriever=retriever).run(question, history=history)
    return result, retriever, router


# ── short-circuit ────────────────────────────────────────────────────────────


def test_no_retrieval_short_circuits():
    result, retriever, _ = run(make_decision(needs_retrieval=False))
    assert result.retrieved is False and result.chunks == []
    assert retriever.retrieve_calls == []


def test_history_is_forwarded_to_the_router():
    _, _, router = run(make_decision(), question="what does he drop", history="User: Radahn")
    assert router.calls == [("what does he drop", "User: Radahn")]


# ── category_hint: hard filter only when it can't over-constrain ─────────────


def test_category_is_dropped_when_an_entity_is_resolved():
    """'Who is Vyke?' → category=lore excluded the Vyke NPC page (category=quest)."""
    _, r, _ = run(make_decision(entity_focus=["Vyke"], intent="lore", category_hint="lore"))
    assert r.retrieve_calls[0]["category"] is None
    assert r.retrieve_calls[0]["entities"] == ["Vyke"]


@pytest.mark.parametrize("intent", ["summary", "quest"])
def test_category_is_dropped_for_broad_intents(intent):
    """'Which bosses are mandatory' lives on the Bosses hub page, another category."""
    _, r, _ = run(make_decision(intent=intent, category_hint="boss"))
    assert r.retrieve_calls[0]["category"] is None


def test_category_is_kept_for_entityless_narrow_intents():
    _, r, _ = run(make_decision(intent="location", category_hint="location"))
    assert r.retrieve_calls[0]["category"] == "location"


# ── chunk_type_bias: hard filter only for dialogue ───────────────────────────


@pytest.mark.parametrize(
    ("bias", "expected"),
    [("dialogue", "dialogue"), ("item_desc", None), ("body", None), (None, None)],
)
def test_chunk_type_is_a_hard_filter_only_for_dialogue(bias, expected):
    """'Why was Godwyn killed?' got bias=item_desc and returned junk context."""
    _, r, _ = run(make_decision(entity_focus=["Godwyn"], intent="lore", chunk_type_bias=bias))
    assert r.retrieve_calls[0]["chunk_type"] == expected


# ── boosts and k ─────────────────────────────────────────────────────────────


def test_boosts_follow_the_intent_and_diversity_is_always_on():
    _, r, _ = run(make_decision(intent="drops"))
    call = r.retrieve_calls[0]
    assert call["intent"] == "drops"
    assert call["boost_section"] and call["boost_breadcrumb"] and call["boost_chunktype"]
    assert call["diversity_penalty"] is True


def test_no_intent_means_diversity_only():
    _, r, _ = run(make_decision(intent=None))
    call = r.retrieve_calls[0]
    assert not (call["boost_section"] or call["boost_breadcrumb"] or call["boost_chunktype"])
    assert call["diversity_penalty"] is True


@pytest.mark.parametrize(
    ("intent", "k"), [("summary", BROAD_TOP_K), ("quest", BROAD_TOP_K), ("lore", 8), ("drops", 8)]
)
def test_broad_intents_retrieve_more_chunks(intent, k):
    _, r, _ = run(make_decision(intent=intent))
    assert r.retrieve_calls[0]["k"] == k


def test_retrieval_query_replaces_the_raw_question_for_embedding():
    _, r, _ = run(
        make_decision(retrieval_query="how to reach Mohgwyn Palace"),
        question="I am in the mountaintops, how do I reach Mohgwyn Palace?",
    )
    assert r.retrieve_calls[0]["query"] == "how to reach Mohgwyn Palace"


# ── facets ───────────────────────────────────────────────────────────────────


def test_clean_facets_keeps_only_whitelisted_keys():
    raw = {
        "weapon_type": "Katanas",
        "enumerate_group": "Katanas",
        "bogus": 1,
        "scaling_dex_min": "C",
        "scaling_foo_min": "C",
        "dlc": True,
    }
    assert _clean_facets(raw) == {"weapon_type": "Katanas", "scaling_dex_min": "C", "dlc": True}


def test_clean_facets_drops_strong_vs_which_no_chunk_carries():
    """C7: `strong_vs` was whitelisted but compute_facets never writes it, so as a
    hard filter it could only ever match nothing."""
    assert _clean_facets({"strong_vs": ["Fire"], "dlc": True}) == {"dlc": True}


@pytest.mark.parametrize("raw", [None, "dlc", [], {}, {"bogus": 1}])
def test_clean_facets_returns_none_when_nothing_valid_remains(raw):
    assert _clean_facets(raw) is None


def test_sort_is_validated_and_split_off_the_filters():
    assert _clean_facets({"sort": "weight_desc"}) == {"sort": "weight_desc"}
    assert _clean_facets({"sort": "robustness_desc"}) is None


def test_entity_wins_over_facets_in_retrieval():
    """'how many somber stones in the DLC' + entity: dlc=True would exclude the entity's page."""
    _, r, _ = run(make_decision(entity_focus=["Somber Smithing Stone"], facets={"dlc": True}))
    assert "facets" not in r.retrieve_calls[0]
    assert r.retrieve_calls[0]["entities"] == ["Somber Smithing Stone"]


def test_facets_filter_entityless_retrieval():
    _, r, _ = run(make_decision(facets={"weapon_type": "Katanas", "bogus": 1}))
    assert r.retrieve_calls[0]["facets"] == {"weapon_type": "Katanas"}


def test_empty_facet_result_retries_without_facets():
    retriever = FakeRetriever(retrieve_results=[[], [make_chunk("Hit")]])
    result, r, _ = run(make_decision(facets={"weapon_type": "Nonsense"}), retriever=retriever)
    assert len(r.retrieve_calls) == 2
    assert "facets" not in r.retrieve_calls[1]
    assert result.chunks and any("no-facet search" in n for n in result.notes)


# ── entity fallback ──────────────────────────────────────────────────────────


def test_empty_entity_result_falls_back_to_an_entityless_search():
    retriever = FakeRetriever(retrieve_results=[[], [make_chunk("Hit")]])
    result, r, _ = run(make_decision(entity_focus=["Misspelt"], intent="lore"), retriever=retriever)
    assert result.entity_fallback is True
    assert r.retrieve_calls[0]["entities"] == ["Misspelt"]
    assert "entities" not in r.retrieve_calls[1]


def test_origin_entity_is_dropped_from_the_filter():
    """'I am in X, how do I reach Y' must not hard-filter to the origin X."""
    d = make_decision(
        entity_focus=["Mountaintops of the Giants", "Mohgwyn Palace"],
        retrieval_query="how to reach Mohgwyn Palace from the Mountaintops of the Giants",
    )
    result, r, _ = run(d)
    assert r.retrieve_calls[0]["entities"] == ["Mohgwyn Palace"]
    assert any("dropped origin entity" in n for n in result.notes)


# ── enumeration / superlatives ───────────────────────────────────────────────


def test_enumeration_drops_the_entity_and_builds_a_roster():
    retriever = FakeRetriever(
        retrieve_results=[[make_chunk("Katanas")]], enumerate_result=["Moonveil", "Uchigatana"]
    )
    result, r, _ = run(
        make_decision(entity_focus=["Katar"], intent="summary", enumerate_group="Katanas"),
        retriever=retriever,
    )
    assert "entities" not in r.retrieve_calls[0]
    assert r.enumerate_calls[0]["group"] == "Katanas"
    assert result.roster == ["Moonveil", "Uchigatana"]


def test_enumerate_group_equal_to_the_entity_is_a_lookup():
    d = make_decision(
        entity_focus=["Somber Ancient Dragon Smithing Stone"],
        intent="summary",
        enumerate_group="somber ancient dragon smithing stone",
    )
    result, r, _ = run(d)
    assert r.retrieve_calls[0]["entities"] == ["Somber Ancient Dragon Smithing Stone"]
    assert r.enumerate_calls == []
    assert any("treated as lookup" in n for n in result.notes)


def test_roster_retries_without_category_when_it_over_constrains():
    retriever = FakeRetriever(
        retrieve_results=[[make_chunk("x")]], enumerate_results=[[], ["Godrick"]]
    )
    result, r, _ = run(
        make_decision(intent="summary", enumerate_group="Bosses", category_hint="boss"),
        retriever=retriever,
    )
    assert [c["category"] for c in r.enumerate_calls] == ["boss", None]
    assert result.roster == ["Godrick"]


@pytest.mark.parametrize(
    ("question", "sort", "group"),
    [
        ("what is the heaviest armor?", "weight_desc", "Armor"),
        ("lightest greatsword", "weight_asc", "Weapons"),
        ("cheapest sorcery", "fp_cost_asc", "Sorceries"),
        ("cheapest incantation in the game", "fp_cost_asc", "Incantations"),
        ("who is the heaviest boss", "weight_desc", None),
        ("who is Ranni", None, None),
    ],
)
def test_superlative_detection(question, sort, group):
    assert _detect_superlative(question) == (sort, group)


def test_detected_superlative_ranks_by_facet_when_the_router_omits_it():
    retriever = FakeRetriever(
        retrieve_results=[[make_chunk("Armor")]], top_result=[("Bull-Goat Set", 50.0)]
    )
    result, r, _ = run(
        make_decision(intent="summary"), question="what is the heaviest armor", retriever=retriever
    )
    assert r.top_calls[0]["facet"] == "weight" and r.top_calls[0]["group"] == "Armor"
    assert r.top_calls[0]["desc"] is True
    assert result.roster == ["Bull-Goat Set (50.0)"]


def test_superlative_with_unknown_group_ranks_category_wide():
    retriever = FakeRetriever(retrieve_results=[[make_chunk("x")]], top_result=[])
    run(
        make_decision(facets={"sort": "fp_cost_asc"}, enumerate_group="Nonsense"),
        question="what is the cheapest spell",
        retriever=retriever,
    )
    assert retriever.top_calls[0]["group"] == "Nonsense"
    assert retriever.top_calls[1]["group"] is None


def test_timings_are_recorded():
    result, _, _ = run(make_decision())
    assert set(result.timings) == {"router_ms", "retrieval_ms"}


# ── retrieve_for: replay a saved decision (retrieval eval, M5a) ───────────────


class _NoRouter:
    def route(self, *_a, **_k):
        raise AssertionError("retrieve_for must not call the router")


def replay(decision, *, boost=True, k=8, question="q", retriever=None):
    retriever = retriever or FakeRetriever(retrieve_results=[[make_chunk("Hit")]])
    pipe = Pipeline(router=_NoRouter(), retriever=retriever)
    return pipe.retrieve_for(question, decision, k=k, boost=boost), retriever


def test_retrieve_for_replays_a_decision_without_routing():
    result, r = replay(make_decision(entity_focus=["Malenia"], intent="drops"))
    assert [c.title for c in result.chunks] == ["Hit"]
    assert r.retrieve_calls[0]["entities"] == ["Malenia"]


def test_retrieve_for_with_boost_passes_what_run_passes():
    decision = make_decision(entity_focus=["Malenia"], intent="drops")
    _, served = run(decision)[:2]
    _, replayed = replay(decision)
    assert replayed.retrieve_calls == served.retrieve_calls


def test_retrieve_for_without_boost_turns_every_boost_off():
    _, r = replay(make_decision(entity_focus=["Malenia"], intent="drops"), boost=False)
    call = r.retrieve_calls[0]
    assert call["boost_section"] is False
    assert call["boost_breadcrumb"] is False
    assert call["boost_chunktype"] is False
    assert call["diversity_penalty"] is False
    assert call["subject_boost"] is False
    assert call["entities"] == ["Malenia"]  # filters stay


def test_retrieve_for_without_boost_keeps_the_entity_fallback():
    r = FakeRetriever(retrieve_results=[[], [make_chunk("Broad")]])
    result, r = replay(
        make_decision(entity_focus=["Nobody"], intent="lore"), boost=False, retriever=r
    )
    assert result.entity_fallback is True
    assert [c.title for c in result.chunks] == ["Broad"]
    assert r.retrieve_calls[1]["subject_boost"] is False


def test_retrieve_for_skips_retrieval_when_the_decision_says_so():
    result, r = replay(make_decision(needs_retrieval=False))
    assert result.retrieved is False and result.chunks == []
    assert r.retrieve_calls == []


def test_retrieve_for_depth_overrides_k_but_broad_intents_keep_their_floor():
    _, r = replay(make_decision(intent="location"), k=20)
    _, r2 = replay(make_decision(intent="summary"), k=5)
    assert r.retrieve_calls[0]["k"] == 20
    assert r2.retrieve_calls[0]["k"] == BROAD_TOP_K
