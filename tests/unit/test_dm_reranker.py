"""core/dm_reranker.py: the decision model serving as the reranker (M7a serving addendum).
No network: httpx.MockTransport plays the API (answer shapes captured live, 2026-12-14)."""

from __future__ import annotations

import json

import httpx
import pytest

from core.decisions import DecisionError
from core.dm_reranker import (
    DmReranker,
    RerankSkipped,
    TokenBudget,
    backup_may_help,
    build_request,
    estimate_tokens,
    parse_answers,
    rank_scores,
)
from core.fallback import TierHealth


def noul(p):
    return {"type": "noul", "noul": p, "confidence": max(p, 1 - p)}


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def api(handler):
    """A DmReranker on a fake transport, with its own health and clock."""
    clock = Clock()
    health = TierHealth(clock=clock)
    sent = []

    def record(request):
        sent.append(request)
        return handler(request)

    client = httpx.Client(transport=httpx.MockTransport(record))
    rr = DmReranker("test-key", client=client, tpm=40_000, health=health, clock=clock)
    return rr, sent, health, clock


def answers(*ps):
    return {"answers": {f"yes{i}": noul(p) for i, p in enumerate(ps, 1) if p is not None}}


# ── the request ──────────────────────────────────────────────────────────────


def test_request_body_is_pinned():
    # The wording is load-bearing: v6 measures this exact request. Change it deliberately.
    assert build_request("radahn drops", ["first text", "second text"], ("yes",)) == {
        "model": "gemini-decision-1",
        "input": [
            {
                "type": "text",
                "text": "Question: radahn drops\n\nPassages:\n\n"
                "[P1] first text\n\n[P2] second text",
            }
        ],
        "questions": {
            "yes1": {"type": "noul", "instructions": "Does passage [P1] help answer the question?"},
            "yes2": {"type": "noul", "instructions": "Does passage [P2] help answer the question?"},
        },
    }


def test_only_the_model_id_changes_when_the_eval_names_another_model():
    # v7 compares two decision models on one request; serving keeps the default.
    base = build_request("q", ["a", "b"], ("yes",))
    other = build_request("q", ["a", "b"], ("yes",), model="gemini-decision-2")
    assert base["model"] == "gemini-decision-1" and other["model"] == "gemini-decision-2"
    assert {**other, "model": base["model"]} == base


def test_the_eval_sends_the_served_request():
    import core.dm_reranker as core
    import eval.decision_rerank as ev

    assert ev.build_request is core.build_request
    assert ev.parse_answers is core.parse_answers
    assert ev.rank_scores is core.rank_scores


def test_token_estimate_is_the_probes():
    # 20 for the frame, then per passage chars/4 + 4 + the yes question's 50.
    assert estimate_tokens(["x" * 400, "y" * 40], ("yes",)) == 20 + (100 + 54) + (10 + 54)


def test_missing_answers_rank_last():
    assert rank_scores([0.5, None, 0.9]) == [0.5, -1.0, 0.9]
    assert parse_answers(answers(0.9, None), 1, 2, ("yes",)) == {"yes": [0.9, None]}


# ── scoring ──────────────────────────────────────────────────────────────────


def test_scores_are_p_yes_in_pool_order_with_the_key_in_a_header():
    rr, sent, _, _ = api(lambda r: httpx.Response(200, json=answers(0.2, 0.97, None)))
    assert rr.score("q", ["a", "b", "c"]) == [0.2, 0.97, -1.0]
    assert len(sent) == 1
    assert sent[0].url == "https://generativelanguage.googleapis.com/v1beta/decisions"
    assert sent[0].headers["x-goog-api-key"] == "test-key"
    assert json.loads(sent[0].content) == build_request("q", ["a", "b", "c"], ("yes",))


def test_every_answer_missing_is_bad_scores():
    rr, _, _, _ = api(lambda r: httpx.Response(200, json={"answers": {}}))
    with pytest.raises(RerankSkipped) as e:
        rr.score("q", ["a", "b"])
    assert e.value.reason == "bad_scores"


@pytest.mark.parametrize("status", [400, 401, 403])
def test_a_request_error_raises_and_does_not_cool(status):
    # The LOCKED fallback rule: 400/401/403 are never retryable, so they never cool.
    rr, _, health, _ = api(lambda r: httpx.Response(status, text="no"))
    with pytest.raises(DecisionError):
        rr.score("q", ["a"])
    assert health.snapshot() == {} and not rr.cooling() and not rr.gone()


def test_a_5xx_cools_the_reranker_for_a_minute():
    rr, sent, health, clock = api(lambda r: httpx.Response(503, text="unavailable"))
    with pytest.raises(DecisionError):
        rr.score("q", ["a"])
    assert health.snapshot()[rr.name] == {"kind": "unavailable", "seconds_left": 60}
    with pytest.raises(RerankSkipped) as e:
        rr.score("q", ["a"])
    assert e.value.reason == "cooling" and len(sent) == 1
    clock.now += 61
    assert not rr.cooling()


@pytest.mark.parametrize(
    "exc, kind",
    [(httpx.ConnectError("refused"), "connection"), (httpx.ReadTimeout("slow"), "timeout")],
)
def test_a_connection_error_or_timeout_raises_and_cools(exc, kind):
    def down(request):
        raise exc

    rr, _, health, _ = api(down)
    with pytest.raises(type(exc)):
        rr.score("q", ["a"])
    assert rr.cooling() and health.snapshot()[rr.name]["kind"] == kind


@pytest.mark.parametrize("status", [404, 410])
def test_a_gone_model_is_listed_until_it_answers(status):
    # gemini-decision-1 is a beta model id: a retired one must show in /health llm_gone.
    responses = [httpx.Response(status, text="not found"), httpx.Response(200, json=answers(0.9))]
    rr, _, health, clock = api(lambda r: responses.pop(0))
    with pytest.raises(DecisionError):
        rr.score("q", ["a"])
    assert rr.gone() and rr.name in health.gone()
    assert health.snapshot()[rr.name]["kind"] == "gone"
    clock.now += 3601  # re-probed after the hour; an answer clears it
    assert rr.score("q", ["a"]) == [0.9]
    assert not rr.gone() and health.gone() == {} and not rr.cooling()


def test_a_body_that_is_not_json_raises():
    rr, _, _, _ = api(lambda r: httpx.Response(200, text="<html>oops</html>"))
    with pytest.raises(ValueError):
        rr.score("q", ["a"])


# ── quota and cooling ────────────────────────────────────────────────────────


def test_over_the_budget_is_skipped_as_quota_and_nothing_is_sent():
    rr, sent, _, _ = api(lambda r: httpx.Response(200, json=answers(0.5)))
    rr_small = DmReranker(
        "k", client=rr.client, tpm=100, health=TierHealth(), clock=Clock()
    )  # same fake transport, a 100-token budget
    with pytest.raises(RerankSkipped) as e:
        rr_small.score("q", ["x" * 400])  # ~174 estimated tokens
    assert e.value.reason == "quota" and sent == []


def test_the_budget_is_a_rolling_minute():
    clock = Clock()
    budget = TokenBudget(1000, clock=clock)
    assert budget.try_take(700)
    assert not budget.try_take(400)  # 1100 > 1000 inside the minute: refused, not recorded
    assert budget.try_take(300)
    clock.now += 59.9
    assert not budget.try_take(1)
    clock.now += 0.2  # the first 700 left the window, the 300 too (same instant)
    assert budget.try_take(1000)


def test_a_429_cools_the_reranker_and_the_next_call_sends_nothing():
    body = {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "17s"}],
        }
    }
    rr, sent, health, clock = api(lambda r: httpx.Response(429, json=body))
    with pytest.raises(DecisionError):
        rr.score("q", ["a"])
    assert rr.cooling()
    assert health.snapshot()[rr.name] == {"kind": "rate_limited", "seconds_left": 17}
    with pytest.raises(RerankSkipped) as e:
        rr.score("q", ["a"])
    assert e.value.reason == "cooling" and len(sent) == 1
    clock.now += 18
    assert not rr.cooling()


def test_a_per_day_429_cools_until_the_quota_day_resets():
    body = {"error": {"code": 429, "message": "Quota exceeded: GenerateRequestsPerDayPerProject"}}
    rr, _, health, _ = api(lambda r: httpx.Response(429, json=body))
    with pytest.raises(DecisionError):
        rr.score("q", ["a"])
    assert health.snapshot()[rr.name]["kind"] == "quota_day"


# ── the backup model (M7b) ───────────────────────────────────────────────────


def test_a_second_model_has_its_own_id_name_budget_and_cooling():
    # Google's free limits are per model, so neither model's failures or tokens touch the other's.
    def handler(request):
        if json.loads(request.content)["model"] == "gemini-decision-1":
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, json=answers(0.7))

    first, sent, health, clock = api(handler)
    second = DmReranker(
        "k", client=first.client, tpm=100, health=health, clock=clock, model="gemini-decision-2"
    )
    assert (first.name, second.name) == ("rerank:gemini-decision-1", "rerank:gemini-decision-2")
    with pytest.raises(DecisionError):
        first.score("q", ["a"])
    assert first.cooling() and not second.cooling()
    assert second.score("q", ["a"]) == [0.7]
    assert json.loads(sent[-1].content) == build_request(
        "q", ["a"], ("yes",), model="gemini-decision-2"
    )
    with pytest.raises(RerankSkipped) as e:
        second.score("q", ["a"])  # ~75 estimated tokens each: the second overruns its own 100
    assert e.value.reason == "quota"


@pytest.mark.parametrize(
    ("exc", "helps"),
    [
        (RerankSkipped("quota"), True),
        (RerankSkipped("cooling"), True),
        (RerankSkipped("bad_scores"), False),
        (DecisionError(404, "not found"), True),
        (DecisionError(410, "gone"), True),
        (DecisionError(429, "RESOURCE_EXHAUSTED"), True),
        (DecisionError(503, "unavailable"), True),
        (httpx.ConnectError("refused"), True),
        # The LOCKED fallback rule: our own mistake (400/401/403) or a bad response stays put.
        (DecisionError(400, "bad request"), False),
        (DecisionError(401, "key"), False),
        (DecisionError(403, "forbidden"), False),
        (ValueError("not json"), False),
    ],
)
def test_the_backup_is_only_for_a_limit_a_retryable_error_or_a_gone_model(exc, helps):
    assert backup_may_help(exc) is helps
