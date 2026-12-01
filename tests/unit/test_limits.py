"""Rate limits, daily budget and kill switch (F5): the pieces, without the API.

The wiring into the routes (order of checks, nothing saved on refusal) is tested
in test_api_limits.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.errors import ApiError, register_exception_handlers
from api.limits import (
    ChatGate,
    MemoryBudget,
    SlidingWindowLimiter,
    client_key,
    quota_day,
)


class Clock:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


# ── sliding window ────────────────────────────────────────────────────────────


def test_allows_limit_then_refuses():
    lim = SlidingWindowLimiter([(3, 60)], clock=Clock())
    assert [lim.hit("a") for _ in range(3)] == [None, None, None]
    assert lim.hit("a") is not None


def test_retry_after_is_time_until_oldest_expires():
    clock = Clock(1000.0)
    lim = SlidingWindowLimiter([(2, 60)], clock=clock)
    lim.hit("a")  # t=1000
    clock.t = 1010.0
    lim.hit("a")  # t=1010
    clock.t = 1015.5
    assert lim.hit("a") == 45  # the t=1000 hit expires at 1060 → 44.5 s, rounded up


def test_window_slides():
    clock = Clock()
    lim = SlidingWindowLimiter([(2, 60)], clock=clock)
    lim.hit("a")
    lim.hit("a")
    assert lim.hit("a") is not None
    clock.t += 60.01
    assert lim.hit("a") is None


def test_refused_hits_are_not_recorded():
    clock = Clock()
    lim = SlidingWindowLimiter([(1, 60)], clock=clock)
    lim.hit("a")
    for _ in range(10):  # hammering while refused must not extend the lockout
        clock.t += 5
        lim.hit("a")
    clock.t = 1000.0 + 60.01
    assert lim.hit("a") is None


def test_zero_limit_always_refuses_with_the_full_window():
    """A limit of 0 (e.g. CONVERSATIONS_PER_HOUR=0 to switch creation off) refuses
    every hit instead of crashing."""
    lim = SlidingWindowLimiter([(0, 3600)], clock=Clock())
    assert lim.hit("a") == 3600


def test_keys_are_independent():
    lim = SlidingWindowLimiter([(1, 60)], clock=Clock())
    assert lim.hit("a") is None
    assert lim.hit("b") is None
    assert lim.hit("a") is not None


def test_multiple_rules_tightest_wins():
    clock = Clock()
    lim = SlidingWindowLimiter([(2, 60), (3, 86_400)], clock=clock)
    lim.hit("a")
    lim.hit("a")
    assert lim.hit("a") is not None  # per-minute rule
    clock.t += 61
    assert lim.hit("a") is None  # 3rd of the day
    clock.t += 61
    retry = lim.hit("a")  # per-day rule: the first hit expires 1 day after t=1000
    assert retry == pytest.approx(86_400 - 122, abs=1)


def test_empty_keys_are_swept():
    clock = Clock()
    lim = SlidingWindowLimiter([(5, 60)], clock=clock, sweep_every=3)
    lim.hit("old-1")
    lim.hit("old-2")
    clock.t += 120
    lim.hit("new")  # 3rd hit triggers the sweep
    assert lim.tracked_keys() == {"new"}


@pytest.mark.parametrize(
    "host, key",
    [
        ("203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:ffff:ffff:ffff:ffff", "2001:db8:1:2::/64"),
        # IPv4-mapped IPv6 (dual-stack sockets): must be the IPv4 client, not one
        # shared ::ffff:0:0/64 bucket for every IPv4 visitor.
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("::ffff:198.51.100.9", "198.51.100.9"),
        (None, "unknown"),
        ("testclient", "testclient"),  # not an IP (Starlette's TestClient): used as is
    ],
)
def test_client_key(host, key):
    assert client_key(host) == key


# ── daily budget ──────────────────────────────────────────────────────────────


async def test_memory_budget_refuses_at_limit_and_resets_next_day():
    budget = MemoryBudget()
    d1, d2 = date(2026, 11, 30), date(2026, 12, 1)
    assert [await budget.consume(None, d1, 2) for _ in range(3)] == [True, True, False]
    assert await budget.consume(None, d2, 2) is True


def test_quota_day_is_pacific():
    tz = "America/Los_Angeles"  # PST = UTC-8 in December
    assert quota_day(datetime(2026, 12, 1, 7, 59, tzinfo=UTC), tz) == date(2026, 11, 30)
    assert quota_day(datetime(2026, 12, 1, 8, 0, tzinfo=UTC), tz) == date(2026, 12, 1)


# ── the gate ──────────────────────────────────────────────────────────────────


def make_gate(enabled=True, daily_limit=1, chat_rules=((1, 60),), create_rules=((1, 3600),)):
    return ChatGate(
        enabled=enabled,
        budget=MemoryBudget(),
        daily_limit=daily_limit,
        timezone="America/Los_Angeles",
        chat_limiter=SlidingWindowLimiter(list(chat_rules), clock=Clock()),
        create_limiter=SlidingWindowLimiter(list(create_rules), clock=Clock()),
        now=lambda: datetime(2026, 11, 30, 20, 0, tzinfo=UTC),
    )


def test_gate_kill_switch():
    make_gate(enabled=True).check_enabled()
    with pytest.raises(ApiError) as e:
        make_gate(enabled=False).check_enabled()
    assert (e.value.status, e.value.code) == (503, "chat_disabled")
    assert e.value.message == "The archive is closed for now. Please check back later."


def test_gate_chat_ip_limit():
    gate = make_gate()
    gate.check_chat_ip("1.2.3.4")
    with pytest.raises(ApiError) as e:
        gate.check_chat_ip("1.2.3.4")
    assert (e.value.status, e.value.code) == (429, "rate_limited")
    assert e.value.message == "Too many questions at once. Try again in 60 seconds."
    assert e.value.headers == {"Retry-After": "60"}
    assert e.value.extra == {"retry_after": 60}


async def test_gate_budget():
    gate = make_gate(daily_limit=1)
    await gate.consume_budget(None)
    with pytest.raises(ApiError) as e:
        await gate.consume_budget(None)
    assert (e.value.status, e.value.code) == (503, "budget_exhausted")
    assert e.value.message == "The archive is resting for today. Come back tomorrow."


def test_gate_create_limit():
    gate = make_gate()
    gate.check_create_ip("1.2.3.4")
    with pytest.raises(ApiError) as e:
        gate.check_create_ip("1.2.3.4")
    assert (e.value.status, e.value.code) == (429, "rate_limited")
    assert e.value.message == "Too many new conversations at once. Try again in 60 minutes."


@pytest.mark.parametrize(
    "seconds, text",
    [
        (1, "1 second"),
        (45, "45 seconds"),
        (119, "119 seconds"),
        (120, "2 minutes"),
        (3600, "60 minutes"),
        (7199, "120 minutes"),
        (7200, "2 hours"),
        (86_340, "24 hours"),
    ],
)
def test_wait_is_written_in_readable_units(seconds, text):
    """Retry-After stays in seconds; the visitor-facing copy doesn't say
    "86340 seconds" when the per-day limit is what refused them."""
    from api.limits import human_wait

    assert human_wait(seconds) == text


def test_api_error_response_shape():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    def boom():
        raise ApiError(
            429, "rate_limited", "slow down", headers={"Retry-After": "7"}, extra={"retry_after": 7}
        )

    res = TestClient(app).get("/boom")
    assert res.status_code == 429
    assert res.headers["retry-after"] == "7"
    assert res.json() == {
        "error": {"code": "rate_limited", "message": "slow down", "retry_after": 7}
    }
