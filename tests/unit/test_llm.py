"""LLM tier logic (core/llm.py). No network: Gemini responses are faked by patching
the parent class's generation methods.

LOCKED: fallback only on retryable errors (rate limit / server / timeout /
connection), never on 400/auth; tiers are credential-gated.
"""

from __future__ import annotations

import pytest
from google.genai.errors import ClientError, ServerError
from langchain_core.runnables import RunnableLambda
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError

import core.llm as llm


def client_error(code: int) -> ClientError:
    return ClientError(code, {"error": {"code": code, "message": "x", "status": "S"}})


def wrapped(code: int) -> ChatGoogleGenerativeAIError:
    """What langchain-google-genai 4.x raises for a Gemini 4xx: a wrapper whose
    __cause__ is the original ClientError."""
    try:
        try:
            raise client_error(code)
        except ClientError as e:
            raise ChatGoogleGenerativeAIError(f"Error calling model ({code})") from e
    except ChatGoogleGenerativeAIError as w:
        return w


def is_retryable(exc: BaseException) -> bool:
    return isinstance(exc, llm._retryable_exceptions())


# ── spec parsing + per-provider structured method ────────────────────────────


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("gemini:gemma-4-31b-it", ("gemini", "gemma-4-31b-it")),
        (" NIM ", ("nim", None)),
        ("nim:meta/llama-3.1-8b-instruct", ("nim", "meta/llama-3.1-8b-instruct")),
        ("ollama:llama3:8b", ("ollama", "llama3:8b")),  # split on the FIRST colon only
    ],
)
def test_parse_spec(spec, expected):
    assert llm._parse_spec(spec) == expected


def test_parse_order_falls_back_to_the_default():
    assert llm._parse_order(None, ["a"]) == ["a"]
    assert llm._parse_order(" , ", ["a"]) == ["a"]
    assert llm._parse_order("x, y", ["a"]) == ["x", "y"]


def test_default_tier_order_is_gemma_moe_then_dense_then_nim():
    assert llm._DEFAULT_GEN_ORDER == ["gemini:gemma-4-26b-a4b-it", "gemini:gemma-4-31b-it", "nim"]
    assert llm._DEFAULT_ROUTER_ORDER[0] == "gemini:gemma-4-26b-a4b-it"


def test_gemma_uses_json_mode_and_nim_uses_function_calling():
    """Gemma has no function-calling; the wrong method hard-fails ('Invalid json output')."""
    assert llm._structured_method("gemini") == "json_mode"
    assert llm._structured_method("nim") is None


# ── credential gating ────────────────────────────────────────────────────────


def test_tiers_without_credentials_are_skipped(monkeypatch):
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", None)
    monkeypatch.setattr(llm, "NVIDIA_API_KEY", None)
    assert llm._build_from_order(["gemini:gemma-4-26b-a4b-it", "nim"], 0.0) == []
    assert llm._build_tier("unknown-provider", 0.0) is None
    with pytest.raises(RuntimeError, match="No LLM provider configured"):
        llm._chain([])


def test_gemini_tier_disables_gemma_thinking(monkeypatch):
    """Gemma 4 is a reasoning model: without thinking_level='minimal' the first
    token arrives after 10-30s of hidden thinking."""
    monkeypatch.setattr(llm, "GOOGLE_API_KEY", "test-key")
    tier = llm._build_gemini(0.0, model="gemma-4-26b-a4b-it")
    assert isinstance(tier, llm._gemini_chat_class())
    assert tier.thinking_level == "minimal"


# ── retryable contract ───────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "exc",
    [
        ConnectionError(),
        TimeoutError(),
        llm.ProviderRateLimitError("429"),
        ServerError(503, {"error": {"code": 503, "message": "x", "status": "UNAVAILABLE"}}),
    ],
)
def test_rate_limit_server_timeout_and_connection_errors_are_retryable(exc):
    assert is_retryable(exc)


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_client_errors_are_never_retryable(code):
    assert not is_retryable(client_error(code))
    assert not is_retryable(wrapped(code))


def test_generic_errors_are_not_retryable():
    assert not is_retryable(ValueError("bad schema"))


# ── Gemini 429 reclassification (the tier the default order uses) ────────────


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


# ── end to end through LangChain's fallback chain ────────────────────────────


def tier(exc: BaseException | None, answer: str = "") -> RunnableLambda:
    def run(_):
        if exc is not None:
            raise exc
        return answer

    return RunnableLambda(run)


def test_a_rate_limited_primary_falls_back_to_the_next_tier():
    chain = llm._chain([tier(llm.ProviderRateLimitError("quota")), tier(None, "from nim")])
    assert chain.invoke("q") == "from nim"


def test_a_bad_request_on_the_primary_does_not_fall_back():
    chain = llm._chain([tier(wrapped(400)), tier(None, "should not be used")])
    with pytest.raises(ChatGoogleGenerativeAIError):
        chain.invoke("q")
