"""Router Call 2 on the Decisions API (core/decisions.py) + its wiring in the router.
No network: httpx.MockTransport plays the API (shapes captured from the live API, 2026-12-01)."""

from __future__ import annotations

import json

import httpx
import pytest

import core.fallback as fb
import core.llm as llm
import core.router as router_mod
from core.decisions import DECISIONS_URL, DecisionCall2, DecisionError
from core.router import EntityChoice, Router
from tests.helpers import FakeResolver, FakeStructuredLLM


def api(answers=None, status=200, body=None, seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        if status != 200:
            return httpx.Response(status, text=body or "error")
        return httpx.Response(200, json={"answers": answers or {}, "usage": {"total_tokens": 9}})

    return httpx.Client(transport=httpx.MockTransport(handler))


def answer(choice, confidence=0.9):
    return {"type": "choice", "choice": choice, "confidence": confidence, "probabilities": {}}


def test_one_choice_question_per_mention_in_a_single_request():
    seen: list[httpx.Request] = []
    call2 = DecisionCall2(
        "k-test", "RULES", client=api({"m1": answer("2"), "m2": answer("1")}, seen=seen)
    )
    out = call2.choose(
        "Is Vyke stronger than Radahn?",
        {
            "Vyke": ["Festering Fingerprint Vyke", "Roundtable Knight Vyke"],
            "Radahn": ["Starscourge Radahn", "Radahn Soldier"],
        },
    )
    assert out == {"Vyke": 2, "Radahn": 1}

    (req,) = seen
    assert str(req.url) == DECISIONS_URL
    assert req.headers["x-goog-api-key"] == "k-test"
    body = json.loads(req.content)
    assert body["model"] == "gemini-decision-1"
    assert body["input"] == [{"type": "text", "text": "Question: Is Vyke stronger than Radahn?"}]
    assert body["questions"]["m1"] == {
        "type": "choice",
        "instructions": 'RULES\n\nMention: "Vyke"',
        "criteria": {
            "1": "Festering Fingerprint Vyke",
            "2": "Roundtable Knight Vyke",
            "0": "none of these",
        },
    }


def test_none_of_these_maps_to_zero_and_confidence_is_reported():
    call2 = DecisionCall2("k", "RULES", client=api({"m1": answer("0", 0.71)}))
    debug: dict = {}
    assert call2.choose("q", {"Fya": ["Fia", "Fire"]}, debug=debug) == {"Fya": 0}
    assert debug["confidence"] == {"Fya": 0.71}


def test_a_missing_or_malformed_answer_leaves_the_mention_out():
    call2 = DecisionCall2("k", "RULES", client=api({"m1": {"type": "choice"}}))
    assert call2.choose("q", {"A": ["a1", "a2"], "B": ["b1", "b2"]}) == {}


@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (503, "high demand", "unavailable"),
        (429, "quotaId GenerateRequestsPerDayPerProjectPerModel-FreeTier", "quota_day"),
        # Measured 2026-12-02 with an unknown model id
        (404, '{"error":{"message":"Requested model not found.","code":"not_found"}}', "gone"),
    ],
)
def test_http_errors_are_classified_like_other_providers(status, body, kind):
    call2 = DecisionCall2("k", "RULES", client=api(status=status, body=body))
    with pytest.raises(DecisionError) as e:
        call2.choose("q", {"A": ["a1", "a2"]})
    assert e.value.code == status
    assert fb.classify(e.value)[0] == kind


# ── router wiring ────────────────────────────────────────────────────────────


def test_router_call2_tries_decisions_first_then_the_llm(monkeypatch):
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(llm, "DECISION_MODEL", "gemini-decision-1")
    chain = router_mod.build_call2()
    assert chain.names == ["gemini-decision-1", "router-llm"]
    decision_tier = chain.tiers[0]
    assert decision_tier.fallback_on_any_error is True
    assert decision_tier.deadline_s == llm.DECISION_DEADLINE_S


def test_router_call2_without_a_decision_model_is_the_llm_only(monkeypatch):
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(llm, "DECISION_MODEL", "")
    assert router_mod.build_call2().names == ["router-llm"]


class ChooseCall2:
    def __init__(self, indices, tier="gemini-decision-1"):
        self.indices, self.tier, self.calls = indices, tier, []

    def choose(self, question, ambiguous, debug=None):
        self.calls.append((question, ambiguous))
        if debug is not None:
            debug.update({"tier": self.tier, "confidence": {"Radahn": 0.98}})
        return self.indices


def _router(call2):
    call1 = FakeStructuredLLM(
        router_mod.RouterDecision(needs_retrieval=True, entity_mentions=["Radahn"], intent="drops")
    )
    tie = {"Radahn": [("Radahn", 92.0), ("Starscourge Radahn", 91.0)]}
    return Router(call1=call1, call2=call2, resolver=FakeResolver(tie))


def test_the_router_maps_a_chosen_index_and_records_which_tier_chose():
    call2 = ChooseCall2({"Radahn": 2})
    out = _router(call2).route("What does Radahn drop?")
    assert out.entity_focus == ["Starscourge Radahn"]
    assert call2.calls == [("What does Radahn drop?", {"Radahn": ["Radahn", "Starscourge Radahn"]})]
    assert out.resolution_debug["_call2"]["tier"] == "gemini-decision-1"
    assert out.resolution_debug["_call2"]["confidence"] == {"Radahn": 0.98}


class TracingCall1(FakeStructuredLLM):
    """A Call 1 chain that reports its answering tier like core.fallback.FallbackChain."""

    def invoke(self, messages, trace=None):
        if trace is not None:
            trace.update({"tier": "gemini-3.5-flash-lite", "failures": [{"tier": "x"}]})
        return super().invoke(messages)


def test_the_router_records_which_tier_answered_call1():
    call1 = TracingCall1(
        router_mod.RouterDecision(needs_retrieval=True, entity_mentions=[], intent="lore")
    )
    out = Router(call1=call1, call2=ChooseCall2({}), resolver=FakeResolver({})).route("q")
    assert out.resolution_debug["_call1"] == {
        "tier": "gemini-3.5-flash-lite",
        "failures": [{"tier": "x"}],
    }


def test_an_invoke_only_call2_is_wrapped_as_the_llm_prompt():
    llm_call2 = FakeStructuredLLM(EntityChoice(indices={"Radahn": 2}))
    out = _router(llm_call2).route("What does Radahn drop?")
    assert out.entity_focus == ["Starscourge Radahn"]
    prompt = llm_call2.calls[0][-1][1]
    assert "  1. Radahn" in prompt and "  2. Starscourge Radahn" in prompt
