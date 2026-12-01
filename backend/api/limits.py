"""
backend/api/limits.py

Protects the free LLM quota on the public API (finding F5):

  - a manual kill switch (CHAT_ENABLED),
  - per-IP sliding-window limits on asking questions and on creating
    conversations (in memory: short windows, losing them on restart is fine),
  - a global daily question budget that survives restarts (Postgres; see
    api/db/budget.py), counted on the provider's quota day (Gemini's daily
    quotas reset at midnight Pacific).

`ChatGate` bundles them; routes call its checks BEFORE writing anything, and a
refusal is an `ApiError` the frontend shows verbatim.

Client key: `request.client.host`. Behind the reverse proxy, uvicorn must run
with --proxy-headers --forwarded-allow-ips=<proxy> so this is the visitor's IP.
"""

from __future__ import annotations

import ipaddress
import math
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Protocol
from zoneinfo import ZoneInfo

from api.errors import ApiError

MSG_DISABLED = "The archive is closed for now. Please check back later."
MSG_BUDGET = "The archive is resting for today. Come back tomorrow."
MSG_CHAT_RATE = "Too many questions at once. Try again in {wait}."
MSG_CREATE_RATE = "Too many new conversations at once. Try again in {wait}."


def human_wait(seconds: int) -> str:
    """Visitor-facing wait. Retry-After stays in seconds; the copy shouldn't say
    "86340 seconds" when the per-day limit is what refused the request."""
    if seconds < 120:
        return f"{seconds} second{'s' if seconds != 1 else ''}"
    if seconds < 7200:
        return f"{math.ceil(seconds / 60)} minutes"
    return f"{math.ceil(seconds / 3600)} hours"


def client_key(host: str | None) -> str:
    """Rate-limit key for a client address. IPv6 is bucketed by /64: one host or
    household usually holds a whole /64, so per-address limits would be free to
    dodge. Anything that isn't an IP (e.g. the test client) is used as is."""
    if not host:
        return "unknown"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host
    if ip.version == 6 and ip.ipv4_mapped:  # ::ffff:a.b.c.d from a dual-stack socket
        return str(ip.ipv4_mapped)
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


class SlidingWindowLimiter:
    """Per-key sliding-log limiter. `rules` = [(limit, window_seconds), ...]; a
    hit is allowed only if every rule allows it. Refused hits aren't recorded,
    so hammering while refused doesn't extend the wait."""

    def __init__(
        self,
        rules: list[tuple[int, float]],
        clock: Callable[[], float] = time.monotonic,
        sweep_every: int = 1000,
    ) -> None:
        self._rules = rules
        self._clock = clock
        self._horizon = max(window for _, window in rules)
        self._hits: dict[str, deque[float]] = {}
        self._sweep_every = sweep_every
        self._calls = 0

    def hit(self, key: str) -> int | None:
        """None if allowed (and recorded); else whole seconds until it would be."""
        now = self._clock()
        self._calls += 1
        if self._calls % self._sweep_every == 0:
            self._sweep(now)
        log = self._hits.setdefault(key, deque())
        while log and log[0] <= now - self._horizon:
            log.popleft()
        wait = 0.0
        for limit, window in self._rules:
            if limit <= 0:  # rule switched off entirely: never a free slot
                wait = max(wait, window)
                continue
            in_window = [t for t in log if t > now - window]
            if len(in_window) >= limit:
                # a slot frees when the hit `limit` places from the newest expires
                wait = max(wait, in_window[-limit] + window - now)
        if wait > 0:
            return max(1, math.ceil(wait))
        log.append(now)
        return None

    def tracked_keys(self) -> set[str]:
        return set(self._hits)

    def _sweep(self, now: float) -> None:
        stale = [k for k, log in self._hits.items() if not log or log[-1] <= now - self._horizon]
        for k in stale:
            del self._hits[k]


def quota_day(now: datetime, tz: str) -> date:
    """The provider's quota day for an aware timestamp."""
    return now.astimezone(ZoneInfo(tz)).date()


class DailyBudget(Protocol):
    async def consume(self, db, day: date, limit: int) -> bool:
        """Count one question against `day`; False (and nothing counted) at the limit."""
        ...


class MemoryBudget:
    """For dev without a database, and for tests. Forgets on restart."""

    def __init__(self) -> None:
        self._used: dict[date, int] = {}

    async def consume(self, db, day: date, limit: int) -> bool:
        used = self._used.get(day, 0)
        if used >= limit:
            return False
        self._used[day] = used + 1
        return True


class ChatGate:
    def __init__(
        self,
        *,
        enabled: bool,
        budget: DailyBudget,
        daily_limit: int,
        timezone: str,
        chat_limiter: SlidingWindowLimiter,
        create_limiter: SlidingWindowLimiter,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.enabled = enabled
        self.budget = budget
        self.daily_limit = daily_limit
        self.timezone = timezone
        self.chat_limiter = chat_limiter
        self.create_limiter = create_limiter
        self._now = now

    @classmethod
    def from_settings(cls, settings, budget: DailyBudget) -> ChatGate:
        return cls(
            enabled=settings.chat_enabled,
            budget=budget,
            daily_limit=settings.daily_question_budget,
            timezone=settings.budget_timezone,
            chat_limiter=SlidingWindowLimiter(
                [(settings.chat_per_minute, 60), (settings.chat_per_day, 86_400)]
            ),
            create_limiter=SlidingWindowLimiter([(settings.conversations_per_hour, 3600)]),
        )

    def check_enabled(self) -> None:
        if not self.enabled:
            raise ApiError(503, "chat_disabled", MSG_DISABLED)

    def check_chat_ip(self, key: str) -> None:
        self._check(self.chat_limiter, key, MSG_CHAT_RATE)

    def check_create_ip(self, key: str) -> None:
        self._check(self.create_limiter, key, MSG_CREATE_RATE)

    async def consume_budget(self, db) -> None:
        day = quota_day(self._now(), self.timezone)
        if not await self.budget.consume(db, day, self.daily_limit):
            raise ApiError(503, "budget_exhausted", MSG_BUDGET)

    @staticmethod
    def _check(limiter: SlidingWindowLimiter, key: str, template: str) -> None:
        wait = limiter.hit(key)
        if wait is not None:
            raise ApiError(
                429,
                "rate_limited",
                template.format(wait=human_wait(wait)),
                headers={"Retry-After": str(wait)},
                extra={"retry_after": wait},
            )
