"""Router: deterministic guards around the LLM decisions.

The LLM calls are faked. These tests pin the code-side contract: when Call 2
runs, how its index answer maps back to an exact candidate (the LOCKED
index-based design), and the guards that force retrieval.
"""

from __future__ import annotations

import pytest

from core.router import (
    EntityChoice,
    Router,
    RouterDecision,
    _is_affirmation,
    _last_user_turn,
)
from tests.helpers import FakeResolver, FakeStructuredLLM


def make_router(
    decision: RouterDecision,
    shortlists: dict[str, list[tuple[str, float]]] | None = None,
    call2_indices: dict[str, int] | None = None,
) -> tuple[Router, FakeStructuredLLM, FakeStructuredLLM]:
    call1 = FakeStructuredLLM(decision)
    call2 = FakeStructuredLLM(EntityChoice(indices=call2_indices or {}))
    router = Router(call1=call1, call2=call2, resolver=FakeResolver(shortlists or {}))
    return router, call1, call2


def decision(**kw) -> RouterDecision:
    base = dict(needs_retrieval=True, entity_mentions=[], intent="lore")
    base.update(kw)
    return RouterDecision(**base)


# ── _is_affirmation ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "text",
    ["yes", "Yes please", "sure, go ahead", "ok", "okay", "sounds good", "yep", "go ahead"],
)
def test_affirmations_are_recognised(text):
    assert _is_affirmation(text)


@pytest.mark.parametrize(
    "text",
    [
        "do you know Ranni",  # starts with an affirmation word but asks something
        "ok so how do I beat Margit",
        "go to Leyndell",
        "",
        "   ",
        "yes yes yes yes yes yes yes",  # longer than 25 chars
        "who is Ranni",
    ],
)
def test_non_affirmations_are_rejected(text):
    assert not _is_affirmation(text)


def test_last_user_turn_picks_the_most_recent_user_line():
    history = "User: who is Ranni?\nAssistant: A witch.\nUser: where is she?\nAssistant: ..."
    assert _last_user_turn(history) == "where is she?"
    assert _last_user_turn("Assistant: hello") is None


# ── Call 2: when it is skipped ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("cands", "expect_call2"),
    [
        ([("Malenia", 100.0)], False),  # single candidate
        ([("Milady", 100.0), ("swords", 90.9)], False),  # ≥95 with gap ≥5
        ([("Malenia", 100.0), ("Enia", 96.0)], True),  # ≥95 but gap <5 → true tie
        ([("Radahn", 91.0), ("Radahn Soldier", 80.0)], False),  # ≥90 with gap ≥10
        ([("Radahn", 91.0), ("Radahn Soldier", 85.0)], True),  # ≥90, gap <10
        ([("Ranni", 80.0), ("Rennala", 60.0)], True),  # below the auto-accept score
    ],
)
def test_call2_runs_only_when_the_top_candidate_is_not_dominant(cands, expect_call2):
    router, _c1, call2 = make_router(
        decision(entity_mentions=["X"]), shortlists={"X": cands}, call2_indices={"X": 1}
    )
    out = router.route("who is X")
    assert out.used_call2 is expect_call2
    assert len(call2.calls) == (1 if expect_call2 else 0)
    assert out.entity_focus == [cands[0][0]]


def test_no_mentions_means_no_call2():
    router, _c1, call2 = make_router(decision(entity_mentions=[]))
    out = router.route("tell me a story")
    assert out.used_call2 is False and call2.calls == []
    assert out.entity_focus == []


# ── Call 2: index → exact candidate (LOCKED: index-based on purpose) ─────────

TIE = {"Radahn": [("Radahn", 92.0), ("Starscourge Radahn", 91.0), ("Radahn Soldier", 90.0)]}


def test_call2_prompt_shows_a_numbered_list_with_a_none_option():
    router, _c1, call2 = make_router(
        decision(entity_mentions=["Radahn"]), TIE, call2_indices={"Radahn": 2}
    )
    router.route("what does Radahn drop")
    prompt = call2.calls[0][-1][1]
    assert "  1. Radahn" in prompt
    assert "  2. Starscourge Radahn" in prompt
    assert "  0. none of these" in prompt


def test_call2_index_maps_back_to_the_exact_candidate_string():
    router, *_ = make_router(decision(entity_mentions=["Radahn"]), TIE, {"Radahn": 2})
    assert router.route("what does Radahn drop").entity_focus == ["Starscourge Radahn"]


@pytest.mark.parametrize("idx", [-3, -1, 0, 1, 2, 3, 4, 99])
def test_any_index_answer_yields_only_listed_candidates(idx):
    """Whatever number the model returns, it can never produce an off-list name."""
    router, *_ = make_router(decision(entity_mentions=["Radahn"]), TIE, {"Radahn": idx})
    focus = router.route("who is Radahn").entity_focus
    listed = {name for name, _ in TIE["Radahn"]}
    assert set(focus) <= listed


def test_out_of_range_index_falls_back_to_the_top_candidate():
    router, *_ = make_router(decision(entity_mentions=["Radahn"]), TIE, {"Radahn": 99})
    assert router.route("who is Radahn").entity_focus == ["Radahn"]


def test_empty_indices_fall_back_to_the_top_candidate_per_mention():
    router, *_ = make_router(decision(entity_mentions=["Radahn"]), TIE, {})
    out = router.route("who is Radahn")
    assert out.entity_focus == ["Radahn"]
    assert out.resolution_debug["_call2"]["fallback"] == "empty_indices"


def test_index_zero_is_overridden_when_the_mention_is_literally_a_candidate():
    shortlists = {"Fia": [("Fia", 100.0), ("Fia's Robe", 97.0)]}
    router, *_ = make_router(decision(entity_mentions=["Fia"]), shortlists, {"Fia": 0})
    assert router.route("who is Fia").entity_focus == ["Fia"]


def test_index_zero_without_an_exact_match_rejects_the_mention():
    shortlists = {"Fya": [("Fia", 92.0), ("Fia's Robe", 90.0)]}
    router, *_ = make_router(decision(entity_mentions=["Fya"]), shortlists, {"Fya": 0})
    out = router.route("who is Fya")
    assert out.entity_focus == []
    assert out.resolution_debug["_call2"]["rejected"] == [("Fya", 0)]


def test_call2_tolerates_key_drift_in_the_mention():
    router, *_ = make_router(decision(entity_mentions=["Radahn"]), TIE, {"  radahn ": 3})
    assert router.route("who is Radahn").entity_focus == ["Radahn Soldier"]


def test_duplicate_resolutions_are_deduplicated_in_order():
    shortlists = {"Ranni": [("Ranni", 100.0)], "the witch": [("Ranni", 100.0)]}
    router, *_ = make_router(decision(entity_mentions=["Ranni", "the witch"]), shortlists)
    assert router.route("Ranni the witch").entity_focus == ["Ranni"]


# ── Guards that force retrieval ──────────────────────────────────────────────


def test_greeting_without_entity_stays_without_retrieval():
    router, *_ = make_router(decision(needs_retrieval=False, intent=None))
    assert router.route("hello there").needs_retrieval is False


def test_grounding_guard_forces_retrieval_when_an_entity_resolves():
    router, *_ = make_router(
        decision(needs_retrieval=False, entity_mentions=["Messmer"]),
        {"Messmer": [("Messmer the Impaler", 100.0)]},
    )
    assert router.route("Tell me the story of Messmer").needs_retrieval is True


@pytest.mark.parametrize(
    "overrides",
    [
        {"enumerate_group": "Katanas"},
        {"facets": {"dlc": True}},
        {"intent": "summary"},
    ],
)
def test_enumeration_facets_and_summary_force_retrieval(overrides):
    router, *_ = make_router(decision(needs_retrieval=False, **overrides))
    assert router.route("how many katanas are there").needs_retrieval is True


def test_affirmation_with_history_forces_retrieval_and_reuses_last_user_turn():
    router, *_ = make_router(decision(needs_retrieval=False, intent=None))
    history = "User: How do I progress Ranni's questline?\nAssistant: Shall I continue?"
    out = router.route("Yes", history=history)
    assert out.needs_retrieval is True
    assert out.retrieval_query == "How do I progress Ranni's questline?"


def test_affirmation_keeps_the_models_rewrite_when_present():
    router, *_ = make_router(
        decision(needs_retrieval=False, retrieval_query="next steps of Ranni questline")
    )
    out = router.route("yes please", history="User: Ranni quest?\nAssistant: More?")
    assert out.retrieval_query == "next steps of Ranni questline"


def test_affirmation_without_history_does_not_force_retrieval():
    router, *_ = make_router(decision(needs_retrieval=False, intent=None))
    assert router.route("yes").needs_retrieval is False


def test_history_is_passed_to_call1():
    router, call1, _ = make_router(decision())
    router.route("what does he drop", history="User: who is Radahn?")
    human = call1.calls[0][-1][1]
    assert "Recent conversation:" in human and "who is Radahn?" in human
