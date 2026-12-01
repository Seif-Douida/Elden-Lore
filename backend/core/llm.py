"""
backend/core/llm.py

The LLM layer: Google models only (Gemini + Gemma through the Gemini API), built per role
and chained by core/fallback.py (failure memory, deadlines, commit on the first word).

    ROUTER Call 1  structured output (JSON mode)   ROUTER_TIER_ORDER, ROUTER_DEADLINE_S per call
    ROUTER Call 2  pick a numbered candidate       Decisions API first, then the router order
                                                   (assembled in core/router.py)
    GENERATION     streamed answer                 GEN_TIER_ORDER, first word in GEN_FIRST_TOKEN_S

The default orders come from the M3c probe (2026-12-01, dev-docs/M3c-implementation.md):
the Flash-Lite models answered every call in about 1 s while both Gemma models returned
503 "high demand" on every call. The orders are env config, so they change without a code
release. Models are LangChain chat models, so .invoke / .stream / .with_structured_output
behave the same whichever tier answers.

Env (.env):
    GOOGLE_API_KEY         required
    GEN_TIER_ORDER         comma list of model ids (a "gemini:" prefix is tolerated)
    ROUTER_TIER_ORDER      idem
    DECISION_MODEL         Call 2 on the Decisions API (default gemini-decision-1; empty = off)
    ROUTER_DEADLINE_S      per router LLM call (default 2.5)
    DECISION_DEADLINE_S    per Decisions call (default 1.5)
    GEN_FIRST_TOKEN_S      first word of an answer (default 3.0)
    LLM_CLIENT_TIMEOUT_S   SDK timeout: bounds abandoned calls and mid-answer stalls (default 20)
    LLM_COOLDOWN_S         how long a failing model is skipped (default 60)
    GEMINI_MAX_RETRIES     SDK attempts per call INCLUDING the first (default 1 = no SDK
                           retry: the tier chain is the retry)
"""

from __future__ import annotations

import functools
import logging
import os

from dotenv import load_dotenv

from core.fallback import FallbackChain, ProviderRateLimitError, Tier

load_dotenv()

# The google-genai SDK logs at INFO on every call ("AFC is enabled …" plus one line per
# internal retry). Quiet to WARNING so real problems still surface.
for _noisy in ("google_genai.models", "google_genai._api_client"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)

log = logging.getLogger("core.llm")

__all__ = [
    "ProviderRateLimitError",
    "configured_tiers",
    "get_chat_llm",
    "get_structured_llm",
    "thinking_kwargs",
]

# ── Configuration ─────────────────────────────────────────────────────────────


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw not in (None, "") else default


GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY") or None
DECISION_MODEL = os.getenv("DECISION_MODEL", "gemini-decision-1").strip()
ROUTER_DEADLINE_S = _env_float("ROUTER_DEADLINE_S", 2.5)
DECISION_DEADLINE_S = _env_float("DECISION_DEADLINE_S", 1.5)
GEN_FIRST_TOKEN_S = _env_float("GEN_FIRST_TOKEN_S", 3.0)
LLM_CLIENT_TIMEOUT_S = _env_float("LLM_CLIENT_TIMEOUT_S", 20.0)
LLM_COOLDOWN_S = _env_float("LLM_COOLDOWN_S", 60.0)
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "1"))

_DEFAULT_ROUTER_ORDER = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
    "gemma-4-26b-a4b-it",
    "gemma-4-31b-it",
]
_DEFAULT_GEN_ORDER = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemma-4-26b-a4b-it",
    "gemma-4-31b-it",
]


def _parse_spec(spec: str) -> str | None:
    """'gemini:gemma-4-31b-it' or 'gemma-4-31b-it' → 'gemma-4-31b-it'. Anything that is not
    a Google model ('nim', 'ollama:…', a typo) → None, with a warning."""
    spec = spec.strip()
    provider, _, model = spec.rpartition(":") if ":" in spec else ("gemini", "", spec)
    model = model.strip()
    if provider.strip().lower() == "gemini" and model.startswith(("gemini-", "gemma-")):
        return model
    log.warning("ignoring LLM tier %r: only Google models (gemini-*/gemma-*) are supported", spec)
    return None


def _parse_order(raw: str | None, default: list[str]) -> list[str]:
    specs = [x for x in (raw or "").split(",") if x.strip()]
    models = [m for m in (_parse_spec(s) for s in specs) if m]
    return models or list(default)


GEN_TIER_ORDER = _parse_order(os.getenv("GEN_TIER_ORDER"), _DEFAULT_GEN_ORDER)
ROUTER_TIER_ORDER = _parse_order(os.getenv("ROUTER_TIER_ORDER"), _DEFAULT_ROUTER_ORDER)


# ── Gemini / Gemma models ─────────────────────────────────────────────────────


def thinking_kwargs(model: str) -> dict:
    """Per-family 'thinking' setting (measured 2026-12-01). We answer from retrieved context,
    so hidden reasoning is pure latency:
    - gemini-2.5-*: rejects thinking_level (400); thinking_budget=0 turns thinking off.
    - Gemini 3+ / Gemma 4: thinking_level='minimal' = no thought tokens (Gemma 4 otherwise
      thinks 10–30 s before its first word; thinking_budget=0 is unsupported there).
    - gemini-4-hydrogen: rejects 'minimal'; 'low' is its floor (still ~400 thought tokens)."""
    if model.startswith("gemini-2.5"):
        return {"thinking_budget": 0}
    if model in _THINKING_LOW_FLOOR:
        return {"thinking_level": "low"}
    return {"thinking_level": "minimal"}


_THINKING_LOW_FLOOR = {"gemini-4-hydrogen"}


def _gemini_safety():
    """Turn OFF content blocking. This is an Elden Ring wiki — its lore is full of
    'impaler / blood / rot / kill', and the default filter false-blocks benign
    queries (a plain 'where is Moonveil?' tripped PROHIBITED_CONTENT). Only the 4
    categories this endpoint accepts."""
    from langchain_google_genai import HarmBlockThreshold, HarmCategory

    return {
        HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
        HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
        HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
        HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
    }


def _is_rate_limit(exc: BaseException) -> bool:
    """True if the wrapped provider error (the __cause__) carries HTTP 429."""
    cause = exc.__cause__ or exc.__context__
    return getattr(cause, "code", None) == 429


@functools.lru_cache(maxsize=1)
def _gemini_chat_class():
    """ChatGoogleGenerativeAI that re-raises 429s as ProviderRateLimitError.

    langchain-google-genai (4.x) re-raises EVERY Gemini 4xx — 429 included — as
    ChatGoogleGenerativeAIError, so by class alone a quota-exhausted model looks exactly
    like a 400. A 429 must fall back; a 400 must not (LOCKED). The quota id (per day vs per
    minute) stays reachable through __cause__ for core/fallback.py. Built lazily (and once)
    to keep `import core.llm` cheap."""
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError

    class FallbackAwareGemini(ChatGoogleGenerativeAI):
        def _generate(self, *args, **kwargs):
            try:
                return super()._generate(*args, **kwargs)
            except ChatGoogleGenerativeAIError as e:
                if _is_rate_limit(e):
                    raise ProviderRateLimitError(str(e)) from e
                raise

        def _stream(self, *args, **kwargs):
            try:
                yield from super()._stream(*args, **kwargs)
            except ChatGoogleGenerativeAIError as e:
                if _is_rate_limit(e):
                    raise ProviderRateLimitError(str(e)) from e
                raise

        async def _agenerate(self, *args, **kwargs):
            try:
                return await super()._agenerate(*args, **kwargs)
            except ChatGoogleGenerativeAIError as e:
                if _is_rate_limit(e):
                    raise ProviderRateLimitError(str(e)) from e
                raise

        async def _astream(self, *args, **kwargs):
            try:
                async for chunk in super()._astream(*args, **kwargs):
                    yield chunk
            except ChatGoogleGenerativeAIError as e:
                if _is_rate_limit(e):
                    raise ProviderRateLimitError(str(e)) from e
                raise

    return FallbackAwareGemini


def _build_gemini(temperature: float, model: str):
    if not GOOGLE_API_KEY:
        return None
    return _gemini_chat_class()(
        model=model,
        google_api_key=GOOGLE_API_KEY,
        temperature=temperature,
        safety_settings=_gemini_safety(),
        max_retries=GEMINI_MAX_RETRIES,
        timeout=LLM_CLIENT_TIMEOUT_S,
        **thinking_kwargs(model),
    )


# ── Public API ────────────────────────────────────────────────────────────────


def get_chat_llm(temperature: float = 0.7) -> FallbackChain:
    """Streaming answer model (GEN_TIER_ORDER). `.stream(messages, trace=)` commits to the
    first tier that produces a word within GEN_FIRST_TOKEN_S; `.invoke` also works."""
    tiers = [
        Tier(name=m, target=llm)
        for m in GEN_TIER_ORDER
        if (llm := _build_gemini(temperature, m)) is not None
    ]
    return FallbackChain(
        tiers, label="generation", first_token_s=GEN_FIRST_TOKEN_S, cooldown_s=LLM_COOLDOWN_S
    )


def get_structured_llm(schema, temperature: float = 0.0, order: list[str] | None = None):
    """Structured-output chain for the router (JSON mode: Gemma has no function calling,
    and the wrong method hard-fails with 'Invalid json output')."""
    tiers = [
        Tier(
            name=m,
            target=llm.with_structured_output(schema, method="json_mode"),
            deadline_s=ROUTER_DEADLINE_S,
        )
        for m in (order or ROUTER_TIER_ORDER)
        if (llm := _build_gemini(temperature, m)) is not None
    ]
    return FallbackChain(tiers, label=f"router.{schema.__name__}", cooldown_s=LLM_COOLDOWN_S)


def configured_tiers() -> list[str]:
    """Active tiers in order, per role (for /health and run manifests)."""
    if not GOOGLE_API_KEY:
        return []
    out = [f"gen:{m}" for m in GEN_TIER_ORDER]
    out += [f"router:{m}" for m in ROUTER_TIER_ORDER]
    if DECISION_MODEL:
        out.append(f"call2:{DECISION_MODEL}")
    return out


# ── CLI smoke test ────────────────────────────────────────────────────────────


def _smoke_test(prompt: str) -> None:
    print("Configured tiers:", configured_tiers() or "none (set GOOGLE_API_KEY)")
    if not GOOGLE_API_KEY:
        return
    trace: dict = {}
    for chunk in get_chat_llm().stream(prompt, trace=trace):
        print(getattr(chunk, "content", ""), end="", flush=True)
    print(f"\n[answered by {trace.get('model')}; failures={trace.get('failures')}]")


if __name__ == "__main__":
    import sys

    _smoke_test(" ".join(sys.argv[1:]) or "Say hello as a wise Elden Ring sage in one sentence.")
