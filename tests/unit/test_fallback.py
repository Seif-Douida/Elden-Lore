"""Tier fallback with failure memory (core/fallback.py). No network: tiers are fakes.

LOCKED: fall back only on retryable errors (rate limit / server / timeout / connection)
or a model that is gone (404/410: retired or renamed; maintainer's call 2026-12-02),
never on 400/auth or a bad response.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from google.genai.errors import ClientError, ServerError

import core.fallback as fb
from core.llm import ProviderRateLimitError

NOON_PST = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)  # 12:00 in Los Angeles


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


def health(now=NOON_PST):
    clock = Clock()
    return fb.TierHealth(clock=clock, now=lambda: now), clock


def server_error(code=503):
    return ServerError(code, {"error": {"code": code, "message": "high demand", "status": "X"}})


def rate_limit(per_day: bool):
    quota = "PerDay" if per_day else "PerMinute"
    return ProviderRateLimitError(
        "429 RESOURCE_EXHAUSTED "
        f"{{'quotaId': 'GenerateRequests{quota}PerProjectPerModel-FreeTier'}}"
        " {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '17s'}"
    )


class Target:
    def __init__(self, result="ok", exc=None, delay=0.0, chunks=None):
        self.result, self.exc, self.delay, self.chunks = result, exc, delay, chunks
        self.calls = 0

    def invoke(self, _input):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        if self.exc:
            raise self.exc
        return self.result

    def stream(self, _input):
        self.calls += 1
        for c in self.chunks:
            if isinstance(c, BaseException):
                raise c
            if isinstance(c, float):
                time.sleep(c)
                continue
            yield SimpleNamespace(content=c)


def chain(*targets, h=None, **kw):
    tiers = [
        fb.Tier(name=n, target=t, deadline_s=kw.pop(f"deadline_{n}", None)) for n, t in targets
    ]
    return fb.FallbackChain(tiers, label="test", health=h or health()[0], **kw)


# ── classification ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (server_error(503), ("unavailable", 60)),
        (server_error(504), ("unavailable", 60)),
        (rate_limit(per_day=False), ("rate_limited", 17.0)),
        (rate_limit(per_day=True), ("quota_day", None)),
        (fb.TierTimeout("slow"), ("timeout", 60)),
        (ConnectionError(), ("connection", 60)),
    ],
)
def test_retryable_errors_are_classified_with_a_cooldown(exc, expected):
    assert fb.classify(exc, cooldown_s=60) == expected


@pytest.mark.parametrize(
    "exc",
    [
        ClientError(400, {"error": {"code": 400, "message": "x", "status": "INVALID_ARGUMENT"}}),
        ClientError(403, {"error": {"code": 403, "message": "x", "status": "PERMISSION_DENIED"}}),
        ValueError("bad schema"),
    ],
)
def test_bad_requests_and_bad_responses_are_not_retryable(exc):
    assert fb.classify(exc, cooldown_s=60) is None


def not_found(code=404):
    # Measured 2026-12-02: a retired or unknown model id answers 404 NOT_FOUND
    # ("models/gemini-1.5-flash is not found for API version v1beta ...").
    return ClientError(code, {"error": {"code": code, "message": "not found", "status": "X"}})


@pytest.mark.parametrize("code", [404, 410])
def test_a_retired_model_is_gone_for_an_hour(code):
    assert fb.classify(not_found(code), cooldown_s=60) == ("gone", fb.GONE_COOLDOWN_S)
    assert fb.GONE_COOLDOWN_S == 3600


# ── invoke ───────────────────────────────────────────────────────────────────


def test_an_overloaded_tier_is_skipped_until_its_cooldown_ends():
    h, clock = health()
    a, b = Target(exc=server_error()), Target(result="from b")
    c = chain(("a", a), ("b", b), h=h, cooldown_s=60)

    assert c.invoke("q") == "from b"
    assert c.invoke("q") == "from b"
    assert a.calls == 1  # skipped while cooling down

    clock.advance(61)
    c.invoke("q")
    assert a.calls == 2  # tried again after the cooldown


def test_a_daily_quota_blocks_the_tier_until_midnight_pacific():
    h, clock = health()
    c = chain(("a", Target(exc=rate_limit(per_day=True))), ("b", Target()), h=h)
    c.invoke("q")
    assert h.snapshot()["a"] == {"kind": "quota_day", "seconds_left": 12 * 3600}
    clock.advance(12 * 3600 - 1)
    assert h.blocked("a") == "quota_day"
    clock.advance(2)
    assert h.blocked("a") is None


def test_per_minute_rate_limit_uses_the_providers_retry_delay():
    h, _ = health()
    chain(("a", Target(exc=rate_limit(per_day=False))), ("b", Target()), h=h).invoke("q")
    assert h.snapshot()["a"] == {"kind": "rate_limited", "seconds_left": 17}


def test_when_every_tier_is_cooling_they_are_tried_anyway_except_daily_quota():
    h, _ = health()
    h.record_failure("a", "unavailable", 60)
    h.record_failure("b", "quota_day", None)
    a, b = Target(result="a recovered"), Target()
    assert chain(("b", b), ("a", a), h=h).invoke("q") == "a recovered"
    assert b.calls == 0


def test_a_bad_request_raises_without_falling_back():
    b = Target()
    with pytest.raises(ValueError):
        chain(("a", Target(exc=ValueError("bad schema"))), ("b", b)).invoke("q")
    assert b.calls == 0


def test_a_retired_model_falls_over_and_is_listed_as_gone():
    h, clock = health()
    a, b = Target(exc=not_found()), Target(result="from b")
    c = chain(("a", a), ("b", b), h=h)

    assert c.invoke("q") == "from b"
    assert h.blocked("a") == "gone"
    assert h.gone() == {"a": {"since": "2026-12-01T20:00:00Z"}}

    clock.advance(fb.GONE_COOLDOWN_S - 1)
    c.invoke("q")
    assert a.calls == 1  # skipped for the hour
    clock.advance(2)
    c.invoke("q")
    assert a.calls == 2  # re-probed once the hour is over


def test_gone_keeps_the_first_failure_time_while_the_model_stays_gone():
    now = [NOON_PST]
    h = fb.TierHealth(clock=Clock(), now=lambda: now[0])
    h.record_failure("a", "gone", 3600)
    now[0] = datetime(2026, 12, 1, 21, 0, tzinfo=UTC)
    h.record_failure("a", "gone", 3600)
    assert h.gone() == {"a": {"since": "2026-12-01T20:00:00Z"}}


def test_a_gone_model_that_answers_again_is_no_longer_listed():
    h, _ = health()
    h.record_failure("a", "gone", 3600)
    h.record_failure("b", "unavailable", 60)  # other kinds never show up as gone
    assert set(h.gone()) == {"a"}
    h.record_success("a")
    assert h.gone() == {} and h.blocked("a") is None


def test_a_gone_model_stays_listed_after_its_hour_runs_out():
    """The block ends (the model is re-probed) but the record stays until it answers,
    so the twice-daily watcher still sees it."""
    h, clock = health()
    h.record_failure("a", "gone", 3600)
    clock.advance(3601)
    assert h.blocked("a") is None
    assert "a" in h.gone()


def test_a_tier_past_its_deadline_is_abandoned_for_the_next():
    h, _ = health()
    c = chain(("a", Target(delay=0.5)), ("b", Target(result="fast")), h=h, deadline_a=0.05)
    t0 = time.perf_counter()
    assert c.invoke("q") == "fast"
    assert time.perf_counter() - t0 < 0.4
    assert h.blocked("a") == "timeout"


def test_all_tiers_failing_raises_one_error_naming_each():
    c = chain(("a", Target(exc=server_error())), ("b", Target(exc=ConnectionError())))
    with pytest.raises(fb.AllTiersFailed) as e:
        c.invoke("q")
    assert [f["tier"] for f in e.value.failures] == ["a", "b"]
    assert "a:unavailable" in str(e.value) and "b:connection" in str(e.value)


def test_a_beta_tier_can_fall_back_on_any_error():
    tiers = [
        fb.Tier(
            "decision", Target(exc=ValueError("unexpected payload")), fallback_on_any_error=True
        ),
        fb.Tier("llm", Target(result="from llm")),
    ]
    h, _ = health()
    trace: dict = {}
    assert fb.FallbackChain(tiers, label="t", health=h).invoke("q", trace=trace) == "from llm"
    assert trace["tier"] == "llm"
    assert trace["failures"][0]["tier"] == "decision"
    assert h.blocked("decision") == "error"


# ── stream ───────────────────────────────────────────────────────────────────


def texts(chunks):
    return [c.content for c in chunks]


def test_stream_falls_over_when_a_tier_fails_before_its_first_word():
    a, b = Target(chunks=[server_error()]), Target(chunks=["Hello", " world"])
    trace: dict = {}
    assert texts(chain(("a", a), ("b", b)).stream("q", trace=trace)) == ["Hello", " world"]
    assert trace["model"] == "b"


def test_a_tier_whose_stream_call_itself_fails_falls_over():
    class EagerFailure:
        def stream(self, _input):  # raises at call time, not on the first next()
            raise server_error()

    b = Target(chunks=["from b"])
    tiers = [fb.Tier("a", EagerFailure()), fb.Tier("b", b)]
    out = fb.FallbackChain(tiers, label="t", health=health()[0]).stream("q")
    assert texts(out) == ["from b"]


def test_empty_chunks_do_not_commit_the_stream_to_a_tier():
    a, b = Target(chunks=["", "", server_error()]), Target(chunks=["from b"])
    assert texts(chain(("a", a), ("b", b)).stream("q")) == ["from b"]


def test_a_failure_after_the_first_word_propagates():
    a, b = Target(chunks=["Hel", server_error()]), Target(chunks=["unused"])
    out = []
    with pytest.raises(ServerError):
        for c in chain(("a", a), ("b", b)).stream("q"):
            out.append(c.content)
    assert out == ["Hel"] and b.calls == 0


def test_a_stream_with_no_first_word_before_the_deadline_moves_on():
    a, b = Target(chunks=[0.5, "late"]), Target(chunks=["on time"])
    c = chain(("a", a), ("b", b), first_token_s=0.05)
    assert texts(c.stream("q")) == ["on time"]
