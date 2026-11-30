"""
backend/core/llm.py

The LLM layer: one interface, two providers, transparent fallback.

    CHAT (generation):  order set by GEN_TIER_ORDER, default:
        Gemma 4 (26b-a4b)  ──fail──▶  Gemma 4 (31b)  ──fail──▶  NIM
      primary                         fallback                  cross-provider net
    ROUTER (structured):  same Gemma-first order, NIM-8B as the cross-provider net.

Both providers are LangChain BaseChatModels, so .invoke(), .stream(), and
.with_structured_output() behave identically regardless of which tier answers.
Downstream code (router, chat chain, summariser) calls one object and never
needs to know who responded.

Both tier orders are env-driven (GEN_TIER_ORDER / ROUTER_TIER_ORDER) so the primary
AND fallbacks are config, not code — flip to A/B models without a code change. Both
default to Gemma-first, with the NIM 8B as the router's cross-provider net (it's fast
and reliably does structured output).

Resilience is graceful: a tier is only added to the chain if its credentials
are present. Unconfigured tiers in the order are silently skipped. Fallback
triggers ONLY on retryable errors (rate limit, server error, timeout, connection)
— never on a 400/auth error that would fail everywhere.

Two separate NIM models are used:
  NIM_MODEL        — answer generation (chat). Can be any quality model.
  NIM_ROUTER_MODEL — routing only. MUST support structured output (JSON schema).
                     Defaults to meta/llama-3.1-8b-instruct: fast, reliable, and
                     handles with_structured_output(). Larger NIM free-tier models
                     (e.g. llama-3.3-70b) time out at 60s. Do NOT set this to a
                     model that lacks structured output support (e.g.
                     nemotron-3-ultra-550b-a55b) — those calls hang indefinitely.

Env (.env):
    GOOGLE_API_KEY     enables Gemini/Gemma (the default chat + router primary)
    NVIDIA_API_KEY     enables NIM (cross-provider fallback net)
    GEN_TIER_ORDER     chat tier order, default: gemma-4-26b-a4b, gemma-4-31b, nim
    GEMINI_MODEL       default: gemini-2.5-flash   (only if a bare 'gemini' spec is used)
    NIM_MODEL          default: nvidia/nemotron-3-ultra-550b-a55b  (chat fallback)
    NIM_ROUTER_MODEL   default: meta/llama-3.1-8b-instruct            (routing)
"""

from __future__ import annotations

import functools
import logging
import os

from dotenv import load_dotenv

load_dotenv()

# The google-genai SDK logs at INFO on every call: an "AFC is enabled …" line
# (automatic function calling — irrelevant to us) plus one line per internal retry.
# On a flaky free-tier endpoint that's a wall of noise. Quiet to WARNING so real
# problems still surface (our own api.conversations 'chat.done' log carries timings).
for _noisy in ("google_genai.models", "google_genai._api_client"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)

# ── Configuration ─────────────────────────────────────────────────────────────

NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY") or None
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY") or None

NIM_MODEL = os.getenv("NIM_MODEL", "nvidia/nemotron-3-ultra-550b-a55b")
NIM_ROUTER_MODEL = os.getenv("NIM_ROUTER_MODEL", "meta/llama-3.1-8b-instruct")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Per-tier retry budget for the Google SDK. The default is 6, which — with
# exponential backoff — means a couple of transient 500s can burn 15-25s hammering
# ONE endpoint before our own tier-fallback (→ 31b → NIM) ever engages. Keep it low
# so a flaky endpoint fails over FAST; the multi-tier chain is the real resilience.
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "2"))

# Tier orders are lists of "provider:model" specs (primary first), env-driven so
# the primary AND fallbacks are config, not code. A bare "provider" uses that
# provider's default model. Providers: gemini (Google, incl. Gemma), nim (NVIDIA).
# Unconfigured tiers (missing creds) are skipped at assembly.
#   e.g. GEN_TIER_ORDER=gemini:gemma-4-31b-it,gemini:gemma-4-26b-a4b-it,nim
#
# Default = Gemma 4 (1500 RPD on the free tier vs 20 RPD for Gemini Flash), which
# also drives the router via JSON-mode structured output. NIM nemotron is a
# cross-provider chat fallback.
# Both chat and router use gemma-4-26b-a4b-it PRIMARY: it's the MoE (active-4B)
# variant — ~1s ttft vs ~7s for the 31B dense model (measured), with comparable
# answer quality for context-grounded RAG. With thinking disabled (see _build_gemini)
# it's fast and direct. 31B is a slower fallback; NIM is the cross-provider safety net.
_DEFAULT_GEN_ORDER = ["gemini:gemma-4-26b-a4b-it", "gemini:gemma-4-31b-it", "nim"]
# Router needs structured output (Gemma via JSON mode, NIM-8B via function-calling —
# handled per-tier in get_structured_llm).
_DEFAULT_ROUTER_ORDER = [
    "gemini:gemma-4-26b-a4b-it",
    "gemini:gemma-4-31b-it",
    "nim:meta/llama-3.1-8b-instruct",
]


def _parse_order(raw: str | None, default: list[str]) -> list[str]:
    if not raw:
        return list(default)
    specs = [x.strip() for x in raw.split(",") if x.strip()]
    return specs or list(default)


def _parse_spec(spec: str) -> tuple[str, str | None]:
    """'gemini:gemma-4-31b-it' → ('gemini', 'gemma-4-31b-it'); 'nim' → ('nim', None).
    Split on the FIRST colon only, so a model tag with its own colon survives."""
    spec = spec.strip()
    if ":" in spec:
        provider, model = spec.split(":", 1)
        return provider.strip().lower(), model.strip()
    return spec.lower(), None


GEN_TIER_ORDER = _parse_order(os.getenv("GEN_TIER_ORDER"), _DEFAULT_GEN_ORDER)
ROUTER_TIER_ORDER = _parse_order(os.getenv("ROUTER_TIER_ORDER"), _DEFAULT_ROUTER_ORDER)


# ── Retryable exceptions ──────────────────────────────────────────────────────
# Only these trigger a fallback to the next tier. A 400/auth/validation error is
# deterministic — it would fail on every provider — so we let it raise instead of
# wasting time hopping tiers.


class ProviderRateLimitError(Exception):
    """A provider answered 429 / quota exhausted. Retryable on the NEXT tier.

    langchain-google-genai (4.x) re-raises EVERY Gemini 4xx — 429 included — as
    ChatGoogleGenerativeAIError, so by class alone a quota-exhausted Gemma looks
    exactly like a 400. LangChain's fallbacks match exceptions by class
    (`except exceptions_to_handle`), so the Gemini tier re-raises 429s as this
    dedicated class (see _gemini_chat_class) and only this class is retryable.
    """


def _is_rate_limit(exc: BaseException) -> bool:
    """True if the wrapped provider error (the __cause__) carries HTTP 429."""
    cause = exc.__cause__ or exc.__context__
    return getattr(cause, "code", None) == 429


def _retryable_exceptions() -> tuple[type[BaseException], ...]:
    excs: list[type[BaseException]] = [
        ConnectionError,
        TimeoutError,
        ProviderRateLimitError,
    ]
    # requests library (used by the NIM/langchain-nvidia-ai-endpoints client)
    try:
        import requests.exceptions as req_exc

        excs += [
            req_exc.Timeout,
            req_exc.ReadTimeout,
            req_exc.ConnectionError,
            req_exc.ConnectTimeout,
        ]
    except Exception:
        pass
    # httpx errors (used by most providers under the hood)
    try:
        import httpx

        excs += [httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError]
    except Exception:
        pass
    # OpenAI-style errors surfaced by the NIM integration
    try:
        from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

        excs += [RateLimitError, APITimeoutError, APIConnectionError, InternalServerError]
    except Exception:
        pass
    # Google API errors (legacy google.api_core path — embeddings/older clients)
    try:
        from google.api_core.exceptions import (
            DeadlineExceeded,
            ResourceExhausted,
            ServiceUnavailable,
        )
        from google.api_core.exceptions import (
            InternalServerError as GISE,
        )

        excs += [ResourceExhausted, ServiceUnavailable, DeadlineExceeded, GISE]
    except Exception:
        pass
    # New google-genai SDK (used by current langchain-google-genai). Its errors do
    # NOT subclass google.api_core. Only ServerError (5xx) is retryable: its base,
    # APIError, also covers ClientError (400/401/403...), which must NOT fall back.
    # Gemini 429s arrive as ProviderRateLimitError (above), via _gemini_chat_class.
    try:
        from google.genai.errors import ServerError as GenAIServerError

        excs += [GenAIServerError]
    except Exception:
        pass
    return tuple(excs)


# ── Tier builders (each returns a model or None if unconfigured) ───────────────


def _build_nim(temperature: float, model: str | None = None):
    if not NVIDIA_API_KEY:
        return None
    from langchain_nvidia_ai_endpoints import ChatNVIDIA

    return ChatNVIDIA(
        model=model or NIM_MODEL,
        api_key=NVIDIA_API_KEY,
        temperature=temperature,
        max_tokens=1024,
    )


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


@functools.lru_cache(maxsize=1)
def _gemini_chat_class():
    """ChatGoogleGenerativeAI that re-raises 429s as ProviderRateLimitError, so a
    quota-exhausted tier falls back while 400/auth errors still raise. Built lazily
    (and once) to keep `import core.llm` cheap."""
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


def _build_gemini(temperature: float, model: str | None = None):
    if not GOOGLE_API_KEY:
        return None
    return _gemini_chat_class()(
        model=model or GEMINI_MODEL,
        google_api_key=GOOGLE_API_KEY,
        temperature=temperature,
        safety_settings=_gemini_safety(),
        max_retries=GEMINI_MAX_RETRIES,  # fail over to the next tier fast (see above)
        # Gemma 4 is a REASONING model — by default it streams a long hidden
        # 'thinking' block before the answer (10-30s of invisible latency, which
        # looked like hangs). thinking_level='minimal' produces zero thought
        # tokens (thinking_budget=0 is unsupported; includeThoughts=false is a
        # silent no-op on Gemma 4). We answer from retrieved context, so no
        # chain-of-thought is needed.
        thinking_level="minimal",
    )


def _build_tier(provider: str, temperature: float, model: str | None = None):
    """Build one tier from a (provider, model) spec, or None if creds absent."""
    if provider == "nim":
        return _build_nim(temperature, model=model)
    if provider == "gemini":
        return _build_gemini(temperature, model=model)
    return None


def _structured_method(provider: str) -> str | None:
    """How to coerce structured output per provider. Gemma/Gemini support JSON mode
    (response_schema) but NOT function-calling; NIM does function-calling (langchain's
    default → None). Using the wrong one hard-fails (Gemma → 'Invalid json output')."""
    return "json_mode" if provider == "gemini" else None


def _build_from_order(order: list[str], temperature: float):
    """Build (provider, model) pairs + their live models for an order, skipping
    unconfigured tiers. Returns list of (provider, model, llm)."""
    out = []
    for spec in order:
        provider, model = _parse_spec(spec)
        llm = _build_tier(provider, temperature, model=model)
        if llm is not None:
            out.append((provider, model, llm))
    return out


def _chain(runnables: list):
    """First runnable is primary; the rest are ordered fallbacks (retryable only)."""
    if not runnables:
        raise RuntimeError(
            "No LLM provider configured. Set GOOGLE_API_KEY and/or NVIDIA_API_KEY "
            "in your .env, and a valid tier order."
        )
    primary, fallbacks = runnables[0], runnables[1:]
    if not fallbacks:
        return primary
    return primary.with_fallbacks(tuple(fallbacks), exceptions_to_handle=_retryable_exceptions())


# ── Public API ────────────────────────────────────────────────────────────────


def get_chat_llm(temperature: float = 0.7):
    """General chat / streaming model (chat endpoint, summariser). Plain (no
    structured output). Tier order from GEN_TIER_ORDER."""
    tiers = _build_from_order(GEN_TIER_ORDER, temperature)
    return _chain([llm for _p, _m, llm in tiers])


def get_structured_llm(schema, temperature: float = 0.0, order: list[str] | None = None):
    """
    Structured-output chain for the router (Call 1 / Call 2). Wraps EACH tier with
    the right method for its provider — JSON mode for Gemini/Gemma, function-calling
    (langchain default) for NIM — THEN chains them as fallbacks. This is why a
    mixed Gemma→NIM router works: each tier is coerced the way it supports.
    """
    tiers = _build_from_order(order or ROUTER_TIER_ORDER, temperature)
    wrapped = []
    for provider, model, llm in tiers:
        method = _structured_method(provider)
        # NIM's with_structured_output eagerly fetches /v1/models to validate the
        # model — a NETWORK call at build time. If NVIDIA is unreachable (offline,
        # DNS, outage) that must NOT crash startup: skip the tier, keep the others.
        try:
            wrapped.append(
                llm.with_structured_output(schema, method=method)
                if method
                else llm.with_structured_output(schema)
            )
        except Exception as e:  # noqa: BLE001
            import logging

            logging.getLogger("core.llm").warning(
                "structured tier %s:%s unavailable at build (%s) — skipping",
                provider,
                model,
                type(e).__name__,
            )
    return _chain(wrapped)


def _labels_for(order: list[str]) -> list[str]:
    """Configured tiers in an order as 'provider:model' labels (skips missing creds)."""
    out = []
    for spec in order:
        provider, model = _parse_spec(spec)
        if provider == "gemini" and GOOGLE_API_KEY:
            out.append(f"gemini:{model or GEMINI_MODEL}")
        elif provider == "nim" and NVIDIA_API_KEY:
            out.append(f"nim:{model or NIM_MODEL}")
    return out


def configured_tiers() -> list[str]:
    """Active tiers in effective order — chat chain first, then router.
    Handy for a /health check."""
    out = _labels_for(GEN_TIER_ORDER)
    out += [f"router:{lbl}" for lbl in _labels_for(ROUTER_TIER_ORDER)]
    return out


# ── CLI smoke test ────────────────────────────────────────────────────────────


def _smoke_test(prompt: str) -> None:
    from rich.console import Console

    console = Console()

    tiers = configured_tiers()
    console.print(f"[bold]Configured tiers:[/bold] {tiers or '[red]none[/red]'}")
    if not tiers:
        console.print("[red]Set NVIDIA_API_KEY in .env to test.[/red]")
        return

    console.print(f"[dim]Prompt: {prompt}[/dim]\n")
    llm = get_chat_llm()

    console.print("[bold cyan]Streaming response:[/bold cyan]")
    got = False
    for chunk in llm.stream(prompt):
        text = getattr(chunk, "content", "")
        if text:
            got = True
            console.print(text, end="")
    console.print()
    if not got:
        console.print("[yellow]No tokens streamed — check the model/key.[/yellow]")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Smoke-test the LLM layer")
    parser.add_argument(
        "prompt", nargs="*", default=["Say hello as a wise Elden Ring sage in one sentence."]
    )
    args = parser.parse_args()
    _smoke_test(
        " ".join(args.prompt)
        if args.prompt
        else "Say hello as a wise Elden Ring sage in one sentence."
    )
