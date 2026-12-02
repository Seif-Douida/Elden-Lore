"""
backend/core/fallback.py

Tier fallback with a memory of failures — the M3c replacement for LangChain's
`with_fallbacks`, which (1) retried every overloaded tier on every request, paying its
failure time (Google 503s took 0.6–43 s to come back, 504s up to 72 s), and (2) committed
a stream to a tier on its first chunk, even an empty one, so a later 503 couldn't fall back.

    FallbackChain(tiers).invoke(x)   first tier that answers within its deadline
    FallbackChain(tiers).stream(x)   first tier that produces a first WORD within
                                     `first_token_s`; after that the stream is committed
    FallbackChain(tiers).choose(..)  same, for router Call 2 adapters

Failure memory (`TierHealth`, one per process, keyed by model name so the router and the
generator share it):
    unavailable / timeout / connection   skip for `cooldown_s` (default 60 s)
    per-minute 429                       skip for the provider's retryDelay (else cooldown)
    per-day 429                          skip until the quota day resets (midnight, Los Angeles)
    404 / 410 (model retired or renamed) skip for GONE_COOLDOWN_S, and stay listed in
                                         `gone()` (/health `llm_gone`) until the model answers
                                         again: the uptime watcher opens a `models` issue
When every tier is cooling down they are tried anyway (cooldowns save latency, they are not
bans) — except tiers out of daily quota.

LOCKED: only retryable errors and gone models fall back (gone: maintainer's call
2026-12-02). A 400/401/403 or a bad response raises immediately — it would fail on every
tier. A tier marked `fallback_on_any_error` (a beta endpoint used as an accelerator, e.g.
the Decisions API) is the one exception.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

log = logging.getLogger("core.fallback")

DEFAULT_COOLDOWN_S = 60.0
# A gone model is re-probed hourly, so a 404 that was a provider glitch heals by itself.
GONE_COOLDOWN_S = 3600.0
QUOTA_TZ = "America/Los_Angeles"  # Google's free-tier quota day (also our BUDGET_TIMEZONE)


class ProviderRateLimitError(Exception):
    """A provider answered 429 / quota exhausted (re-raised by the Gemini tier, whose SDK
    wraps every 4xx in one class). Its message carries the quota id and retry delay."""


class TierTimeout(TimeoutError):
    """A tier missed its deadline (no answer / no first word in time)."""


class AllTiersFailed(RuntimeError):
    def __init__(self, label: str, failures: list[dict]):
        self.failures = failures
        detail = ", ".join(f"{f['tier']}:{f['kind']}" for f in failures) or "none available"
        super().__init__(f"{label}: all tiers failed ({detail})")


# ── classification ───────────────────────────────────────────────────────────


def _chain_of(exc: BaseException, depth: int = 5) -> list[BaseException]:
    out = [exc]
    while len(out) < depth:
        nxt = out[-1].__cause__ or (None if out[-1].__suppress_context__ else out[-1].__context__)
        if nxt is None or nxt in out:
            break
        out.append(nxt)
    return out


def _code(excs: list[BaseException]) -> int | None:
    for e in excs:
        code = getattr(e, "code", None)
        if isinstance(code, int):
            return code
    return None


_RETRY_DELAY = re.compile(r"retryDelay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s")


def classify(exc: BaseException, cooldown_s: float = DEFAULT_COOLDOWN_S):
    """(kind, cooldown seconds | None = until the quota day resets), or None if the error
    must not fall back."""
    import httpx

    excs = _chain_of(exc)
    if any(isinstance(e, (TimeoutError, httpx.TimeoutException)) for e in excs):
        return ("timeout", cooldown_s)
    code = _code(excs)
    if code in (404, 410):  # measured 2026-12-02: retired/unknown model ids answer 404
        return ("gone", GONE_COOLDOWN_S)
    if code == 429 or any(isinstance(e, ProviderRateLimitError) for e in excs):
        text = " ".join(str(e) for e in excs)
        if "PerDay" in text:
            return ("quota_day", None)
        m = _RETRY_DELAY.search(text)
        return ("rate_limited", float(m.group(1)) if m else cooldown_s)
    try:
        from google.genai.errors import ServerError
    except Exception:  # noqa: BLE001
        ServerError = ()  # type: ignore[assignment]  # noqa: N806
    if (code is not None and 500 <= code < 600) or any(isinstance(e, ServerError) for e in excs):
        return ("unavailable", cooldown_s)
    if any(
        isinstance(e, (ConnectionError, httpx.NetworkError, httpx.RemoteProtocolError))
        for e in excs
    ):
        return ("connection", cooldown_s)
    return None


# ── failure memory ───────────────────────────────────────────────────────────


class TierHealth:
    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        quota_tz: str = QUOTA_TZ,
    ) -> None:
        self._clock, self._now, self._tz = clock, now, ZoneInfo(quota_tz)
        self._blocked: dict[str, tuple[float, str]] = {}
        # Models that answered 404/410, kept past their block until one answers again:
        # name -> first failure time (UTC). Only the time, never the provider's error text.
        self._gone: dict[str, str] = {}
        self._lock = threading.Lock()

    def _until_quota_reset(self) -> float:
        local = self._now().astimezone(self._tz)
        midnight = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return (midnight - local).total_seconds()

    def record_failure(self, name: str, kind: str, cooldown_s: float | None) -> None:
        seconds = self._until_quota_reset() if cooldown_s is None else cooldown_s
        with self._lock:
            self._blocked[name] = (self._clock() + seconds, kind)
            if kind == "gone":
                since = self._now().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                self._gone.setdefault(name, since)

    def record_success(self, name: str) -> None:
        with self._lock:
            self._blocked.pop(name, None)
            self._gone.pop(name, None)

    def blocked(self, name: str) -> str | None:
        with self._lock:
            entry = self._blocked.get(name)
            if entry is None:
                return None
            if self._clock() >= entry[0]:
                del self._blocked[name]
                return None
            return entry[1]

    def snapshot(self) -> dict[str, dict]:
        with self._lock:
            now = self._clock()
            return {
                n: {"kind": k, "seconds_left": int(round(u - now))}
                for n, (u, k) in self._blocked.items()
                if u > now
            }

    def gone(self) -> dict[str, dict]:
        """Models that answered 404/410 and haven't answered since: {name: {"since"}}."""
        with self._lock:
            return {n: {"since": s} for n, s in self._gone.items()}


HEALTH = TierHealth()

# ── chain ────────────────────────────────────────────────────────────────────

# Deadlines run the call in a worker thread and stop WAITING at the deadline. The
# abandoned call finishes in the background, bounded by the client's own timeout.
_POOL = ThreadPoolExecutor(max_workers=16, thread_name_prefix="llm-tier")


def _with_deadline(fn: Callable[[], Any], seconds: float | None, what: str) -> Any:
    if not seconds:
        return fn()
    future = _POOL.submit(fn)
    try:
        return future.result(timeout=seconds)
    except FuturesTimeout:
        raise TierTimeout(f"{what}: no answer within {seconds:g} s") from None


def chunk_text(chunk) -> str:
    """Plain text of a streamed chunk. Gemini/Gemma can return `content` as a str OR a
    list of content blocks (str or {'type': 'text', 'text': ...})."""
    c = getattr(chunk, "content", "")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        out = []
        for b in c:
            if isinstance(b, str):
                out.append(b)
            elif isinstance(b, dict):
                out.append(b.get("text") or b.get("content") or "")
        return "".join(out)
    return str(c) if c else ""


def _first_text_chunk(it: Iterator):
    for chunk in it:
        if chunk_text(chunk):
            return chunk
    return None


@dataclass(frozen=True)
class Tier:
    name: str  # health key: the model id
    target: Any  # .invoke / .stream / .choose
    deadline_s: float | None = None
    fallback_on_any_error: bool = False


class FallbackChain:
    def __init__(
        self,
        tiers: list[Tier],
        *,
        label: str,
        health: TierHealth | None = None,
        cooldown_s: float = DEFAULT_COOLDOWN_S,
        first_token_s: float | None = None,
    ) -> None:
        if not tiers:
            raise RuntimeError(f"{label}: no LLM tier configured (is GOOGLE_API_KEY set?)")
        self.tiers = list(tiers)
        self.label = label
        self.health = health or HEALTH
        self.cooldown_s = cooldown_s
        self.first_token_s = first_token_s

    @property
    def names(self) -> list[str]:
        return [t.name for t in self.tiers]

    def _candidates(self) -> tuple[list[Tier], list[str]]:
        open_ = [t for t in self.tiers if self.health.blocked(t.name) is None]
        skipped = [t.name for t in self.tiers if t not in open_]
        if open_:
            return open_, skipped
        retry = [t for t in self.tiers if self.health.blocked(t.name) != "quota_day"]
        return retry, [t.name for t in self.tiers if t not in retry]

    def _failed(self, tier: Tier, exc: BaseException, t0: float, failures: list[dict]) -> None:
        kind = classify(exc, self.cooldown_s)
        if kind is None:
            if not tier.fallback_on_any_error:
                raise exc
            kind = ("error", self.cooldown_s)
            log.warning("%s: %s failed (%s), falling back", self.label, tier.name, exc)
        self.health.record_failure(tier.name, kind[0], kind[1])
        failures.append(
            {"tier": tier.name, "kind": kind[0], "ms": int((time.perf_counter() - t0) * 1000)}
        )

    def _done(self, tier: Tier, t0: float, failures, skipped, trace) -> None:
        self.health.record_success(tier.name)
        ms = int((time.perf_counter() - t0) * 1000)
        if trace is not None:
            trace.update({"tier": tier.name, "failures": failures, "skipped": skipped})
        level = logging.INFO if failures or skipped else logging.DEBUG
        log.log(
            level,
            "llm.fallback",
            extra={
                "fields": {
                    "chain": self.label,
                    "tier": tier.name,
                    "ms": ms,
                    "failures": failures,
                    "skipped": skipped,
                }
            },
        )

    def first_success(self, call: Callable[[Tier], Any], trace: dict | None = None) -> Any:
        failures: list[dict] = []
        tiers, skipped = self._candidates()
        for tier in tiers:
            t0 = time.perf_counter()
            try:
                out = _with_deadline(lambda t=tier: call(t), tier.deadline_s, tier.name)
            except Exception as e:  # noqa: BLE001 — re-raised by _failed unless retryable
                self._failed(tier, e, t0, failures)
                continue
            self._done(tier, t0, failures, skipped, trace)
            return out
        raise AllTiersFailed(self.label, failures)

    def invoke(self, input, config=None, trace: dict | None = None, **_: Any) -> Any:
        return self.first_success(lambda t: t.target.invoke(input), trace)

    def choose(self, question: str, ambiguous: dict[str, list[str]], debug: dict | None = None):
        return self.first_success(
            lambda t: t.target.choose(question, ambiguous, debug=debug), debug
        )

    def stream(self, input, trace: dict | None = None, **_: Any) -> Iterator:
        failures: list[dict] = []
        tiers, skipped = self._candidates()
        for tier in tiers:
            t0 = time.perf_counter()
            try:
                it = iter(tier.target.stream(input))
                first = _with_deadline(
                    lambda it=it: _first_text_chunk(it), self.first_token_s, tier.name
                )
            except Exception as e:  # noqa: BLE001
                self._failed(tier, e, t0, failures)
                continue
            self._done(tier, t0, failures, skipped, trace)
            if trace is not None:
                trace["model"] = tier.name
            if first is not None:
                yield first
                yield from it
            return
        raise AllTiersFailed(self.label, failures)
