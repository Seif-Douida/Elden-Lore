"""LLM tier building (core/llm.py). No network: Gemini responses are faked by patching
the parent class's generation methods. Fallback behaviour itself: tests/unit/test_fallback.py.

LOCKED: fall back only on retryable errors (rate limit / server / timeout / connection),
never on 400/auth.
"""

from __future__ import annotations

import pytest
from google.genai.errors import ClientError
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError

import core.fallback as fb
import core.llm as llm


def client_error(code: int, message: str = "x") -> ClientError:
    return ClientError(code, {"error": {"code": code, "message": message, "status": "S"}})


def wrapped(code: int, message: str = "x") -> ChatGoogleGenerativeAIError:
    """What langchain-google-genai 4.x raises for a Gemini 4xx: a wrapper whose
    __cause__ is the original ClientError."""
    try:
        try:
            raise client_error(code, message)
        except ClientError as e:
            raise ChatGoogleGenerativeAIError(f"Error calling model ({code})") from e
    except ChatGoogleGenerativeAIError as w:
        return w


# ── tier specs + orders ──────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("gemini:gemma-4-31b-it", "gemma-4-31b-it"),
        (" gemini-3.5-flash-lite ", "gemini-3.5-flash-lite"),
        ("nim", None),  # NVIDIA was removed in M3c
        ("nim:meta/llama-3.1-8b-instruct", None),
        ("ollama:llama3:8b", None),
        ("gpt-5", None),
    ],
)
def test_only_google_models_are_accepted_as_tiers(spec, expected):
    assert llm._parse_spec(spec) == expected


def test_parse_order_drops_unknown_tiers_and_falls_back_to_the_default():
    assert llm._parse_order(None, ["a"]) == ["a"]
    assert llm._parse_order(" , ", ["a"]) == ["a"]
    assert llm._parse_order("nim, ollama:x", ["a"]) == ["a"]
    assert llm._parse_order("gemma-4-26b-a4b-it, nim, gemini:gemini-2.5-flash", ["a"]) == [
        "gemma-4-26b-a4b-it",
        "gemini-2.5-flash",
    ]


def test_default_orders_put_flash_lite_first_and_gemma_last():
    """M3c probe (2026-12-01): Flash-Lite answered every call in ~1 s; Gemma 0/22."""
    for order in (llm._DEFAULT_GEN_ORDER, llm._DEFAULT_ROUTER_ORDER):
        assert order[0] == "gemini-3.5-flash-lite"
        assert order[-2:] == ["gemma-4-26b-a4b-it", "gemma-4-31b-it"]
        assert all(llm._parse_spec(m) == m for m in order)


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("gemini-2.5-flash", {"thinking_budget": 0}),
        ("gemini-2.5-flash-lite", {"thinking_budget": 0}),
        ("gemini-3.5-flash-lite", {"thinking_level": "minimal"}),
        ("gemma-4-26b-a4b-it", {"thinking_level": "minimal"}),
        ("gemini-4-hydrogen", {"thinking_level": "low"}),
    ],
)
def test_thinking_is_set_per_model_family(model, expected):
    assert llm.thinking_kwargs(model) == expected


# ── building ─────────────────────────────────────────────────────────────────


def test_without_a_google_key_nothing_is_built(monkeypatch):
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", None)
    assert llm._build_gemini(0.0, "gemini-3.5-flash-lite") is None
    assert llm.configured_tiers() == []
    with pytest.raises(RuntimeError, match="no LLM tier configured"):
        llm.get_chat_llm()


def test_gemini_tiers_get_family_thinking_no_sdk_retry_and_a_client_timeout(monkeypatch):
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "test-key")
    gemma = llm._build_gemini(0.0, "gemma-4-26b-a4b-it")
    assert isinstance(gemma, llm._gemini_chat_class())
    assert gemma.thinking_level == "minimal"
    assert gemma.max_retries == 1  # SDK attempts incl. the first: the chain is the retry
    assert gemma.timeout == llm.LLM_CLIENT_TIMEOUT_S
    flash = llm._build_gemini(0.0, "gemini-2.5-flash")
    assert flash.thinking_budget == 0 and flash.thinking_level is None


def test_chains_follow_the_configured_orders_with_their_deadlines(monkeypatch):
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "test-key")
    gen = llm.get_chat_llm()
    assert gen.names == llm.GEN_TIER_ORDER
    assert gen.first_token_s == llm.GEN_FIRST_TOKEN_S

    from core.router import RouterDecision

    router = llm.get_structured_llm(RouterDecision)
    assert router.names == llm.ROUTER_TIER_ORDER
    assert {t.deadline_s for t in router.tiers} == {llm.ROUTER_DEADLINE_S}


def test_configured_tiers_lists_each_role(monkeypatch):
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "test-key")
    tiers = llm.configured_tiers()
    assert tiers[0] == f"gen:{llm.GEN_TIER_ORDER[0]}"
    assert f"router:{llm.ROUTER_TIER_ORDER[0]}" in tiers
    assert tiers[-1] == f"call2:{llm.DECISION_MODEL}"


# ── 429 reclassification (LangChain wraps every 4xx in one class) ────────────


@pytest.fixture
def gemini():
    return llm._gemini_chat_class()(model="gemma-4-26b-a4b-it", google_api_key="test-key")


@pytest.mark.parametrize(
    ("code", "expected"), [(429, llm.ProviderRateLimitError), (400, ChatGoogleGenerativeAIError)]
)
def test_gemini_invoke_reclassifies_only_429(monkeypatch, gemini, code, expected):
    def boom(self, *a, **k):
        raise wrapped(code)

    monkeypatch.setattr(ChatGoogleGenerativeAI, "_generate", boom)
    with pytest.raises(expected):
        gemini.invoke("hi")


@pytest.mark.parametrize(
    ("code", "expected"), [(429, llm.ProviderRateLimitError), (403, ChatGoogleGenerativeAIError)]
)
def test_gemini_stream_reclassifies_only_429(monkeypatch, gemini, code, expected):
    def boom(self, *a, **k):
        raise wrapped(code)
        yield  # pragma: no cover  (makes this a generator)

    monkeypatch.setattr(ChatGoogleGenerativeAI, "_stream", boom)
    with pytest.raises(expected):
        list(gemini.stream("hi"))


def test_a_used_up_day_survives_the_429_reclassification(monkeypatch, gemini):
    """The quota id lives in the wrapped ClientError; the fallback reads it to block the
    model until the quota day resets instead of retrying it every minute."""

    def boom(self, *a, **k):
        raise wrapped(429, "quotaId GenerateRequestsPerDayPerProjectPerModel-FreeTier")

    monkeypatch.setattr(ChatGoogleGenerativeAI, "_generate", boom)
    with pytest.raises(llm.ProviderRateLimitError) as e:
        gemini.invoke("hi")
    assert fb.classify(e.value) == ("quota_day", None)


@pytest.mark.parametrize("code", [400, 401, 403])
def test_wrapped_client_errors_never_fall_back(code):
    assert fb.classify(wrapped(code)) is None
    assert fb.classify(client_error(code)) is None


@pytest.mark.parametrize("code", [404, 410])
def test_a_wrapped_not_found_means_the_model_is_gone(code):
    """A retired model id: the next tier answers, and /health lists it (maintainer's
    call 2026-12-02; it used to raise like a 400)."""
    assert fb.classify(wrapped(code)) == ("gone", fb.GONE_COOLDOWN_S)
