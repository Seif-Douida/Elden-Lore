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
    ("question", "sort", "group", "facets"),
    [
        ("what is the heaviest armor?", "weight_desc", "Armor Sets", None),
        ("heaviest armor set", "weight_desc", "Armor Sets", None),
        ("what's the heaviest helm", "weight_desc", "Helms", None),
        ("lightest chest armor", "weight_asc", "Chest Armor", None),
        ("heaviest gauntlets", "weight_desc", "Gauntlets", None),
        ("heaviest greaves", "weight_desc", "Leg Armor", None),
        ("lightest leg armor", "weight_asc", "Leg Armor", None),
        ("lightest greatsword", "weight_asc", "Weapons", {"weapon_type": "Greatswords"}),
        (
            "lightest curved greatsword",
            "weight_asc",
            "Weapons",
            {"weapon_type": "Curved Greatswords"},
        ),
        ("heaviest colossal sword", "weight_desc", "Weapons", {"weapon_type": "Colossal Swords"}),
        ("lightest katana", "weight_asc", "Weapons", {"weapon_type": "Katanas"}),
        ("heaviest great katana", "weight_desc", "Weapons", {"weapon_type": "Great Katanas"}),
        ("lightest staff", "weight_asc", "Weapons", {"weapon_type": "Glintstone Staffs"}),
        ("heaviest weapon", "weight_desc", "Weapons", None),
        ("heaviest sword", "weight_desc", "Weapons", None),
        ("heaviest shield", "weight_desc", "Shields", None),
        ("lightest greatshield", "weight_asc", "Greatshields", None),
        ("cheapest sorcery", "fp_cost_asc", "Sorceries", None),
        ("cheapest incantation in the game", "fp_cost_asc", "Incantations", None),
        ("who is the heaviest boss", "weight_desc", None, None),
        ("who is Ranni", None, None, None),
        # Final review 2026-12-20: every weapon class reachable, and the category is the one
        # named nearest the superlative word, not the first in the list.
        ("lightest crossbow", "weight_asc", "Weapons", {"weapon_type": "Crossbows"}),
        ("heaviest greatbow", "weight_desc", "Weapons", {"weapon_type": "Greatbows"}),
        ("heaviest great bow", "weight_desc", "Weapons", {"weapon_type": "Greatbows"}),
        ("lightest bow", "weight_asc", "Weapons", {"weapon_type": "Bows"}),
        ("heaviest armor I can wear with a greatshield", "weight_desc", "Armor Sets", None),
        ("lightest weapon to use with a shield", "weight_asc", "Weapons", None),
        (
            "lightest seal for a greatsword build",
            "weight_asc",
            "Weapons",
            {"weapon_type": "Sacred Seals"},
        ),
        ("for my greatshield build, what's the heaviest armor", "weight_desc", "Armor Sets", None),
        ("which greatshield is the heaviest", "weight_desc", "Greatshields", None),
        ("which leg armor is the lightest", "weight_asc", "Leg Armor", None),
        (
            "which thrusting shield is the heaviest",
            "weight_desc",
            "Weapons",
            {"weapon_type": "Thrusting Shields"},
        ),
        (
            "which heavy thrusting sword is the lightest",
            "weight_asc",
            "Weapons",
            {"weapon_type": "Heavy Thrusting Swords"},
        ),
        (
            "heaviest thrusting shield",
            "weight_desc",
            "Weapons",
            {"weapon_type": "Thrusting Shields"},
        ),
        ("heaviest medium shield", "weight_desc", "Medium Shields", None),
        ("heaviest body armor", "weight_desc", "Chest Armor", None),
        ("heaviest arm armor", "weight_desc", "Gauntlets", None),
        ("lightest gloves", "weight_asc", "Gauntlets", None),
        ("lightest robe", "weight_asc", "Chest Armor", None),
    ],
)
def test_superlative_detection(question, sort, group, facets):
    assert _detect_superlative(question) == (sort, group, facets)


def test_detected_weapon_class_narrows_the_ranking():
    # 2026-12-20: "lightest greatsword" ranked every weapon (sacred seals at 0.0 first).
    retriever = FakeRetriever(
        retrieve_results=[[make_chunk("x")]], top_result=[("Zweihander", 15.5)]
    )
    run(make_decision(intent="summary"), question="lightest greatsword", retriever=retriever)
    call = retriever.top_calls[0]
    assert call["group"] == "Weapons" and call["facets"] == {"weapon_type": "Greatswords"}
    assert retriever.retrieve_calls[0].get("facets") is None  # the passages are not narrowed


def test_the_routers_own_weapon_type_wins():
    retriever = FakeRetriever(retrieve_results=[[make_chunk("x")]], top_result=[("Moonveil", 6.5)])
    run(
        make_decision(intent="summary", facets={"weapon_type": "Katanas"}),
        question="lightest greatsword or katana",
        retriever=retriever,
    )
    assert retriever.top_calls[0]["facets"] == {"weapon_type": "Katanas"}


def test_detected_superlative_ranks_by_facet_when_the_router_omits_it():
    retriever = FakeRetriever(
        retrieve_results=[[make_chunk("Armor")]], top_result=[("Bull-Goat Set", 50.0)]
    )
    result, r, _ = run(
        make_decision(intent="summary"), question="what is the heaviest armor", retriever=retriever
    )
    assert r.top_calls[0]["facet"] == "weight" and r.top_calls[0]["group"] == "Armor Sets"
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


# ── M7a rerank mode ──────────────────────────────────────────────────────────

import time  # noqa: E402

from core.pipeline import (  # noqa: E402
    Candidate,
    SearchConfig,
    fallback_order,
    order_pool,
)
from tests.helpers import FakeReranker, title_of  # noqa: E402

RERANK = SearchConfig(rerank=True, pool_n=40)


def by_title(table: dict[str, float]):
    return lambda q, ps: [table[title_of(p)] for p in ps]


def rerank_pipeline(filtered, unfiltered, reranker=None, search=RERANK, decision=None):
    retriever = FakeRetriever(retrieve_results=[filtered, unfiltered])
    decision = decision or make_decision(entity_focus=["Malenia"], intent="boss")
    pipe = Pipeline(
        router=FakeRouter(decision), retriever=retriever, reranker=reranker, search=search
    )
    return pipe, retriever, decision


def titles(chunks):
    return [c.title for c in chunks]


def test_search_config_from_env_defaults_on(monkeypatch):
    # M7a Task 10: the decision model reranks by default; RERANK_ENABLED=0 is the kill switch.
    for name in ("RERANK_ENABLED", "RERANK_POOL_N", "RERANK_MODEL", "RERANK_TIMEOUT_MS"):
        monkeypatch.delenv(name, raising=False)
    cfg = SearchConfig.from_env()
    assert cfg.rerank is True and cfg.pool_n == 40 and cfg.model == "dmyes"
    assert cfg.timeout_ms == 2000 and cfg.unfiltered is True and cfg.graph is False


@pytest.mark.parametrize("value", ["0", "false", "OFF", " no "])
def test_rerank_enabled_zero_is_the_kill_switch(monkeypatch, value):
    monkeypatch.setenv("RERANK_ENABLED", value)
    assert SearchConfig.from_env().rerank is False


def test_search_config_from_env_reads_every_setting(monkeypatch):
    monkeypatch.setenv("RERANK_ENABLED", "1")
    monkeypatch.setenv("RERANK_POOL_N", "20")
    monkeypatch.setenv("RERANK_MODEL", "minilm12")
    monkeypatch.setenv("RERANK_TIMEOUT_MS", "900")
    cfg = SearchConfig.from_env()
    assert (cfg.rerank, cfg.pool_n, cfg.model, cfg.timeout_ms) == (True, 20, "minilm12", 900)


def test_rerank_off_is_todays_path():
    chunks = [make_chunk("A"), make_chunk("B")]
    decision = make_decision(entity_focus=["Malenia"], intent="boss")
    old = FakeRetriever(retrieve_results=[list(chunks)])
    new = FakeRetriever(retrieve_results=[list(chunks)])
    reranker = FakeReranker()
    a = Pipeline(router=FakeRouter(decision), retriever=old).retrieve_for("q", decision)
    b = Pipeline(
        router=FakeRouter(decision),
        retriever=new,
        reranker=reranker,
        search=SearchConfig(rerank=False),
    ).retrieve_for("q", decision)
    assert old.retrieve_calls == new.retrieve_calls
    assert titles(a.chunks) == titles(b.chunks) and a.notes == b.notes
    assert reranker.calls == [] and "rerank_ms" not in b.timings


def test_pool_is_filtered_then_unfiltered_without_filters():
    decision = make_decision(
        entity_focus=["Malenia"], intent="boss", chunk_type_bias="dialogue", category_hint="boss"
    )
    pipe, r, _ = rerank_pipeline(
        [make_chunk("F")], [make_chunk("U")], FakeReranker(), decision=decision
    )
    pool, _ = pipe.candidates("q", decision, 40, RERANK)
    assert [(c.chunk.title, c.source) for c in pool] == [("F", "filtered"), ("U", "unfiltered")]
    first, second = r.retrieve_calls
    assert first["entities"] == ["Malenia"] and first["chunk_type"] == "dialogue"
    assert first["k"] == 40 and first["fetch_k"] == 40 and first["diversity_penalty"] is True
    assert second == {"query": "q", "k": 40, "fetch_k": 40}


def test_pool_keeps_the_filtered_copy_of_a_shared_text():
    shared = "Malenia's Scarlet Rot phase."
    f = make_chunk("Malenia", raw_text=shared, url="https://wiki.example/Malenia")
    u = make_chunk("Walkthrough", raw_text=shared, url="https://wiki.example/Walkthrough")
    reranker = FakeReranker()
    pipe, _, decision = rerank_pipeline([f], [u, make_chunk("Other")], reranker)
    pool, _ = pipe.candidates("q", decision, 40, RERANK)
    assert [(c.chunk.title, c.source) for c in pool] == [
        ("Malenia", "filtered"),
        ("Other", "unfiltered"),
    ]
    pipe2, _, _ = rerank_pipeline([f], [u, make_chunk("Other")], reranker)
    pipe2.retrieve_for("q", decision)
    assert len(reranker.calls[0][1]) == 2  # the shared text is scored once


def test_rerank_orders_by_score_and_cuts_to_k():
    filtered = [make_chunk(f"F{i}") for i in range(6)]
    unfiltered = [make_chunk(f"U{i}") for i in range(6)]
    table = {f"F{i}": float(i) for i in range(6)} | {f"U{i}": 10.0 + i for i in range(6)}
    pipe, _, decision = rerank_pipeline(filtered, unfiltered, FakeReranker(by_title(table)))
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == ["U5", "U4", "U3", "U2", "U1", "U0", "F5", "F4"]
    assert "rerank_ms" in res.timings


def test_rerank_cuts_to_14_for_broad_intents():
    filtered = [make_chunk(f"F{i}") for i in range(10)]
    unfiltered = [make_chunk(f"U{i}") for i in range(10)]
    decision = make_decision(intent="summary")
    pipe, _, _ = rerank_pipeline(filtered, unfiltered, FakeReranker(), decision=decision)
    assert len(pipe.retrieve_for("q", decision).chunks) == BROAD_TOP_K == 14


def test_reranker_gets_the_retrieval_query_or_the_question():
    reranker = FakeReranker()
    decision = make_decision(entity_focus=["Malenia"], retrieval_query="malenia weakness")
    pipe, _, _ = rerank_pipeline([make_chunk("F")], [], reranker, decision=decision)
    pipe.retrieve_for("what is she weak to", decision)
    plain = make_decision(entity_focus=["Malenia"], retrieval_query=None)
    pipe2, _, _ = rerank_pipeline([make_chunk("F")], [], reranker, decision=plain)
    pipe2.retrieve_for("what is she weak to", plain)
    assert [q for q, _ in reranker.calls] == ["malenia weakness", "what is she weak to"]
    assert reranker.calls[0][1] == [make_chunk("F").text]  # the chunk's text, as in M4c's H3


def test_entity_prior_lifts_the_routed_page_by_half_an_sd():
    own = make_chunk("Malenia", subject="Malenia")
    other = make_chunk("Other", subject="Other")
    pool = [Candidate(own, "filtered"), Candidate(other, "unfiltered")]
    # scores 1.0 and 2.0: population SD 0.5, so the prior adds 0.25 → 1.25 < 2.0
    assert titles(order_pool(pool, [1.0, 2.0], 8, ["malenia"], entity_prior=True)) == [
        "Other",
        "Malenia",
    ]
    third = Candidate(make_chunk("Third", subject="Third"), "unfiltered")
    scores = [1.9, 2.0, 0.0]  # SD 0.920 → prior +0.460 → Malenia 2.36 first
    assert titles(order_pool(pool + [third], scores, 8, ["Malenia"], entity_prior=True))[0] == (
        "Malenia"
    )
    assert titles(order_pool(pool + [third], scores, 8, ["Malenia"], entity_prior=False))[0] == (
        "Other"
    )


def _fallback_case(reranker, search=RERANK):
    filtered = [make_chunk("F1", score=0.5), make_chunk("F2", score=0.4)]
    unfiltered = [make_chunk("U1", score=0.9), make_chunk("U2", score=0.3)]
    pipe, _, decision = rerank_pipeline(filtered, unfiltered, reranker, search=search)
    return pipe.retrieve_for("q", decision)


@pytest.mark.parametrize(
    ("reranker", "reason"),
    [
        (FakeReranker(raises=RuntimeError("onnx exploded")), "error"),
        (FakeReranker(scores=[1.0]), "bad_scores"),
        (FakeReranker(scores=lambda q, ps: [float("nan")] * len(ps)), "bad_scores"),
    ],
)
def test_rerank_falls_back_on_error_or_wrong_score_count(reranker, reason):
    res = _fallback_case(reranker)
    # today's order first (filtered, boost order), then the extras by vector score
    assert titles(res.chunks) == ["F1", "F2", "U1", "U2"]
    assert f"rerank fallback: {reason}" in res.notes


def test_rerank_falls_back_when_off():
    # rerank asked for one call, but this pipeline never loaded a reranker
    res = _fallback_case(None, search=SearchConfig(rerank=False))
    assert res.notes == []  # rerank=False: today's path, no note
    pipe, _, decision = rerank_pipeline(
        [make_chunk("F")], [make_chunk("U")], None, search=SearchConfig()
    )
    res = pipe.retrieve_for("q", decision, search=RERANK)
    assert titles(res.chunks) == ["F", "U"] and "rerank fallback: off" in res.notes


def test_rerank_falls_back_when_the_model_failed_to_load(monkeypatch):
    import core.pipeline as pipeline_mod

    def boom(*a, **k):
        raise OSError("model file missing")

    monkeypatch.setattr(pipeline_mod, "OnnxReranker", boom)
    pipe, _, decision = rerank_pipeline([make_chunk("F")], [make_chunk("U")], None)
    assert pipe.reranker_state() == "failed"
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == ["F", "U"] and "rerank fallback: failed" in res.notes


def test_reranker_state():
    assert (
        Pipeline(
            FakeRouter(make_decision()), FakeRetriever(), search=SearchConfig()
        ).reranker_state()
        == "off"
    )
    ready = Pipeline(
        FakeRouter(make_decision()), FakeRetriever(), reranker=FakeReranker(), search=RERANK
    )
    assert ready.reranker_state() == "ready"


def test_late_rerank_result_is_dropped():
    reranker = FakeReranker(scores=lambda q, ps: [0.0, 9.0], sleep_s=0.3)
    search = SearchConfig(rerank=True, timeout_ms=50)
    filtered = [make_chunk("F1", score=0.5)]
    retriever = FakeRetriever(
        retrieve_results=[
            filtered,
            [make_chunk("U1", score=0.9)],
            list(filtered),
            [make_chunk("U1")],
        ]
    )
    decision = make_decision(entity_focus=["Malenia"])
    pipe = Pipeline(FakeRouter(decision), retriever, reranker=reranker, search=search)
    t0 = time.perf_counter()
    first = pipe.retrieve_for("q", decision)
    assert time.perf_counter() - t0 < 0.25  # did not wait for the slow model
    assert titles(first.chunks) == ["F1", "U1"] and "rerank fallback: timeout" in first.notes
    time.sleep(0.35)  # the late result has arrived by now
    reranker.sleep_s, reranker.scores = 0.0, (lambda q, ps: [5.0, 1.0])
    second = pipe.retrieve_for("q", decision)
    assert titles(second.chunks) == ["F1", "U1"] and not any("fallback" in n for n in second.notes)


def test_empty_pool_skips_the_reranker():
    reranker = FakeReranker()
    pipe, _, decision = rerank_pipeline([], [], reranker)
    res = pipe.retrieve_for("q", decision)
    assert res.chunks == [] and reranker.calls == []


def test_rerank_mode_keeps_skip_and_roster():
    reranker = FakeReranker()
    skip = make_decision(needs_retrieval=False)
    pipe, r, _ = rerank_pipeline([], [], reranker, decision=skip)
    res = pipe.retrieve_for("hello", skip)
    assert res.retrieved is False and r.retrieve_calls == [] and reranker.calls == []
    roster = make_decision(intent="summary", enumerate_group="Katanas")
    retriever = FakeRetriever(
        retrieve_results=[[make_chunk("K")], [make_chunk("U")]], enumerate_result=["Moonveil"]
    )
    pipe = Pipeline(FakeRouter(roster), retriever, reranker=reranker, search=RERANK)
    res = pipe.retrieve_for("list the katanas", roster)
    assert res.roster == ["Moonveil"] and set(titles(res.chunks)) == {"K", "U"}


def test_fallback_order_puts_extras_by_vector_score():
    pool = [
        Candidate(make_chunk("F1", score=0.2), "filtered"),
        Candidate(make_chunk("U1", score=0.3), "unfiltered"),
        Candidate(make_chunk("G1", score=0.8), "graph"),
    ]
    assert titles(fallback_order(pool, 8)) == ["F1", "G1", "U1"]
    assert titles(fallback_order(pool, 2)) == ["F1", "G1"]


class FakeGraph:
    def __init__(self, urls):
        self.urls, self.calls = urls, []

    def neighbourhood(self, entities):
        self.calls.append(list(entities))
        return list(self.urls)


def test_graph_source_searches_the_entity_neighbourhood():
    graph = FakeGraph(["https://wiki.example/Miquella"])
    retriever = FakeRetriever(
        retrieve_results=[[make_chunk("F")], [make_chunk("U")], [make_chunk("G")]]
    )
    decision = make_decision(entity_focus=["Malenia"])
    search = SearchConfig(rerank=True, graph=True)
    pipe = Pipeline(
        FakeRouter(decision), retriever, reranker=FakeReranker(), search=search, graph=graph
    )
    pool, _ = pipe.candidates("q", decision, 20, search)
    assert [(c.chunk.title, c.source) for c in pool] == [
        ("F", "filtered"),
        ("U", "unfiltered"),
        ("G", "graph"),
    ]
    assert graph.calls == [["Malenia"]]
    assert retriever.retrieve_calls[2] == {
        "query": "q",
        "k": 20,
        "fetch_k": 20,
        "urls": ["https://wiki.example/Miquella"],
    }


def test_graph_source_needs_entities_and_pages():
    graph = FakeGraph([])
    retriever = FakeRetriever(retrieve_results=[[make_chunk("F")], [make_chunk("U")]])
    decision = make_decision(entity_focus=["Malenia"])
    search = SearchConfig(rerank=True, graph=True)
    pipe = Pipeline(
        FakeRouter(decision), retriever, reranker=FakeReranker(), search=search, graph=graph
    )
    pipe.candidates("q", decision, 20, search)
    assert len(retriever.retrieve_calls) == 2  # empty neighbourhood: no url search
    nobody = make_decision(entity_focus=[])
    pipe.candidates("q", nobody, 20, search)
    assert graph.calls == [["Malenia"]]


# ── M7a serving: the decision model as the reranker ─────────────────────────

from core.dm_reranker import DmReranker, RerankSkipped  # noqa: E402


def test_search_config_reads_the_decision_model_budget(monkeypatch):
    monkeypatch.delenv("RERANK_TPM", raising=False)
    assert SearchConfig.from_env().tpm == 40_000
    monkeypatch.setenv("RERANK_TPM", "1234")
    monkeypatch.setenv("RERANK_MODEL", "dmyes")
    cfg = SearchConfig.from_env()
    assert (cfg.model, cfg.tpm) == ("dmyes", 1234)


def test_dmyes_serves_the_decision_model_on_the_production_key(monkeypatch):
    import core.llm as llm
    import core.pipeline as pipeline_mod

    def no_onnx(*a, **k):
        raise AssertionError("dmyes must not load an ONNX model")

    monkeypatch.setattr(pipeline_mod, "OnnxReranker", no_onnx)
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "prod-key")
    search = SearchConfig(rerank=True, model="dmyes", tpm=1234)
    pipe = Pipeline(FakeRouter(make_decision()), FakeRetriever(), search=search)
    assert isinstance(pipe._reranker, DmReranker) and pipe.reranker_state() == "ready"
    assert pipe._reranker._key == "prod-key" and pipe._reranker._budget._limit == 1234

    monkeypatch.setattr(llm, "GOOGLE_API_KEY", None)
    pipe = Pipeline(FakeRouter(make_decision()), FakeRetriever(), search=search)
    assert pipe.reranker_state() == "failed"


@pytest.mark.parametrize("reason", ["quota", "cooling", "bad_scores"])
def test_a_skipped_rerank_gives_todays_order_with_its_reason(reason):
    res = _fallback_case(FakeReranker(raises=RerankSkipped(reason)))
    assert titles(res.chunks) == ["F1", "F2", "U1", "U2"]
    assert f"rerank fallback: {reason}" in res.notes


def test_reranker_state_shows_cooling():
    class Cooling(FakeReranker):
        def __init__(self, cooling):
            super().__init__()
            self._cooling = cooling

        def cooling(self):
            return self._cooling

    for cooling, state in ((True, "cooling"), (False, "ready")):
        pipe = Pipeline(
            FakeRouter(make_decision()), FakeRetriever(), reranker=Cooling(cooling), search=RERANK
        )
        assert pipe.reranker_state() == state


def test_reranker_state_shows_a_gone_model():
    # A 404/410 from the decision model: "gone" until it answers again, even after the
    # hour's block has run out (the reranker re-probes then).
    class Gone(FakeReranker):
        def cooling(self):
            return False

        def gone(self):
            return True

    pipe = Pipeline(FakeRouter(make_decision()), FakeRetriever(), reranker=Gone(), search=RERANK)
    assert pipe.reranker_state() == "gone"


def test_a_failing_rerank_warm_up_only_logs():
    class WarmRetriever(FakeRetriever):
        def warm_up(self):
            return {"embed_ms": 3}

    reranker = FakeReranker(raises=ConnectionError("no network at boot"))
    pipe = Pipeline(FakeRouter(make_decision()), WarmRetriever(), reranker=reranker, search=RERANK)
    assert pipe.warm_up() == {"embed_ms": 3}
    assert reranker.calls  # it tried once


def test_the_kill_switch_never_calls_the_decision_model(monkeypatch):
    import core.llm as llm

    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "prod-key")
    search = SearchConfig(rerank=False, model="dmyes")
    pipe, _, decision = rerank_pipeline([make_chunk("F")], [make_chunk("U")], None, search=search)
    assert pipe._reranker is None and pipe.reranker_state() == "off"
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == ["F"] and "rerank_ms" not in res.timings


# ── the backup reranker (M7b) ────────────────────────────────────────────────

import json  # noqa: E402
import logging  # noqa: E402

import httpx  # noqa: E402

import core.pipeline as pipeline_mod  # noqa: E402
from core.decisions import DecisionError  # noqa: E402
from core.fallback import TierHealth  # noqa: E402


@pytest.fixture
def quick(monkeypatch):
    """The backup needs a second left of the 2 s limit; the tests use hundredths."""
    monkeypatch.setattr(pipeline_mod, "BACKUP_MIN_LEFT_S", 0.05)


def backed_up(primary, backup, timeout_ms=2000):
    decision = make_decision()
    pool = [[make_chunk("F1"), make_chunk("F2")], [make_chunk("U1")]]
    retriever = FakeRetriever(retrieve_results=pool * 2)  # enough for two questions
    pipe = Pipeline(
        router=FakeRouter(decision),
        retriever=retriever,
        reranker=primary,
        backup_reranker=backup,
        search=SearchConfig(rerank=True, timeout_ms=timeout_ms),
    )
    return pipe, decision


def last_first():
    """Scores the pool in reverse, so its order can't be mistaken for the boost order."""
    return FakeReranker(scores=lambda q, ps: [float(i) for i in range(len(ps))])


OLD_ORDER, BACKUP_ORDER = ["F1", "F2", "U1"], ["U1", "F2", "F1"]


@pytest.mark.parametrize("reason", ["quota", "cooling"])
def test_the_backup_ranks_when_the_first_model_is_over_its_limit_or_paused(reason, caplog):
    primary, backup = FakeReranker(raises=RerankSkipped(reason)), last_first()
    pipe, decision = backed_up(primary, backup)
    with caplog.at_level(logging.INFO, logger="core.pipeline"):
        res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == BACKUP_ORDER
    assert backup.calls == primary.calls  # the same question and passages
    assert f"rerank backup: {reason}" in res.notes
    assert not any(n.startswith("rerank fallback") for n in res.notes)
    done = next(r for r in caplog.records if r.getMessage() == "rerank.done")
    assert done.fields["backup_for"] == reason


def test_the_backup_is_not_asked_when_the_first_model_answers(caplog):
    backup = FakeReranker()
    pipe, decision = backed_up(last_first(), backup)
    with caplog.at_level(logging.INFO, logger="core.pipeline"):
        res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == BACKUP_ORDER and backup.calls == [] and res.notes == []
    done = next(r for r in caplog.records if r.getMessage() == "rerank.done")
    assert done.fields["backup_for"] is None


@pytest.mark.parametrize(
    ("primary", "reason"),
    [
        (FakeReranker(raises=DecisionError(400, "bad request")), "error"),
        (FakeReranker(raises=DecisionError(403, "forbidden")), "error"),
        (FakeReranker(raises=RerankSkipped("bad_scores")), "bad_scores"),
        (FakeReranker(scores=[1.0]), "bad_scores"),
    ],
)
def test_our_own_error_or_a_bad_answer_does_not_go_to_the_backup(primary, reason):
    backup = last_first()
    pipe, decision = backed_up(primary, backup)
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == OLD_ORDER and backup.calls == []
    assert f"rerank fallback: {reason}" in res.notes


def test_a_slow_first_model_leaves_no_time_for_the_backup(quick):
    backup = last_first()
    pipe, decision = backed_up(FakeReranker(sleep_s=0.3), backup, timeout_ms=100)
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == OLD_ORDER and backup.calls == []
    assert "rerank fallback: timeout" in res.notes


def test_a_late_failure_does_not_start_the_backup():
    # 1.05 s limit, the failure takes 0.1 s: under the 1 s the backup needs.
    backup = last_first()
    late = FakeReranker(raises=DecisionError(503, "unavailable"), sleep_s=0.1)
    pipe, decision = backed_up(late, backup, timeout_ms=1050)
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == OLD_ORDER and backup.calls == []
    assert "rerank fallback: error" in res.notes


def test_both_tries_share_one_limit(quick):
    # The first try uses 0.1 s of 0.25 s; the backup may only take what is left.
    first = FakeReranker(raises=DecisionError(503, "unavailable"), sleep_s=0.1)
    pipe, decision = backed_up(first, FakeReranker(sleep_s=0.6), timeout_ms=250)
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == OLD_ORDER
    assert "rerank fallback: error (backup: timeout)" in res.notes
    assert res.timings["rerank_ms"] < 400


def test_both_models_unavailable_is_the_old_order():
    pipe, decision = backed_up(
        FakeReranker(raises=RerankSkipped("quota")), FakeReranker(raises=RerankSkipped("quota"))
    )
    res = pipe.retrieve_for("q", decision)
    assert titles(res.chunks) == OLD_ORDER
    assert "rerank fallback: quota (backup: quota)" in res.notes


def dm_pair(handler, **search):
    """The production wiring of both decision models on a fake API."""
    sent = []

    def record(request):
        body = json.loads(request.content)
        sent.append(body["model"])
        return handler(body)

    health = TierHealth()
    client = httpx.Client(transport=httpx.MockTransport(record))
    first = DmReranker("k", client=client, health=health)
    second = DmReranker("k", client=client, health=health, model="gemini-decision-2")
    pipe, decision = backed_up(first, second, **search)
    return pipe, decision, sent, health


def yes_reversed(body):
    n = len(body["questions"])
    yes = {f"yes{i}": {"type": "noul", "noul": i / 10} for i in range(1, n + 1)}
    return httpx.Response(200, json={"answers": yes})


@pytest.mark.parametrize(
    ("status", "kind"), [(404, "gone"), (429, "rate_limited"), (503, "unavailable")]
)
def test_the_question_that_meets_the_failure_is_saved_and_the_next_goes_straight(status, kind):
    def handler(body):
        if body["model"] == "gemini-decision-1":
            return httpx.Response(status, text="no")
        return yes_reversed(body)

    pipe, decision, sent, health = dm_pair(handler)
    assert pipe.reranker_state() == "ready"
    for _ in range(2):
        assert titles(pipe.retrieve_for("q", decision).chunks) == BACKUP_ORDER
    assert sent == ["gemini-decision-1", "gemini-decision-2", "gemini-decision-2"]
    assert health.snapshot()["rerank:gemini-decision-1"]["kind"] == kind
    # A retired first model stays listed (the uptime `models` issue), though questions are served.
    assert ("rerank:gemini-decision-1" in health.gone()) is (status == 404)
    assert pipe.reranker_state() == "backup"


def test_the_state_is_the_first_models_when_the_backup_is_out_too():
    pipe, decision, _, health = dm_pair(lambda body: httpx.Response(503, text="no"))
    pipe.retrieve_for("q", decision)
    assert set(health.snapshot()) == {"rerank:gemini-decision-1", "rerank:gemini-decision-2"}
    assert pipe.reranker_state() == "cooling"


def test_the_backup_setting(monkeypatch):
    monkeypatch.delenv("RERANK_BACKUP_MODEL", raising=False)
    assert SearchConfig.from_env().backup_model == "gemini-decision-2"
    monkeypatch.setenv("RERANK_BACKUP_MODEL", "")
    assert SearchConfig.from_env().backup_model is None  # empty = off
    assert SearchConfig().backup_model is None  # the eval compares one model at a time


def _loaded(monkeypatch, **search):
    monkeypatch.setattr(pipeline_mod._llm, "GOOGLE_API_KEY", "k")
    cfg = SearchConfig(rerank=True, model="dmyes", **search)
    return Pipeline(FakeRouter(make_decision()), FakeRetriever(), search=cfg)


def test_the_backup_is_loaded_beside_the_decision_model(monkeypatch):
    pipe = _loaded(monkeypatch, backup_model="gemini-decision-2", tpm=30_000)
    assert pipe._backup.name == "rerank:gemini-decision-2"
    assert pipe._backup.client is pipe._reranker.client  # one warm connection for both
    assert pipe._backup._budget is not pipe._reranker._budget


@pytest.mark.parametrize("backup_model", [None, "gemini-decision-1"])
def test_no_backup_when_off_or_the_same_model(monkeypatch, backup_model):
    # The same model twice would spend its one limit twice.
    assert _loaded(monkeypatch, backup_model=backup_model)._backup is None
