"""deploy/checks/canary.py: the daily end-to-end check of the public API.

The transport (HTTP) and the clock are injected, so these tests script the API's
answers. The canary must fail loudly on every way an answer can be wrong, and
always delete the conversations it created.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

# deploy/checks/ isn't a package (the script runs standalone): load it by path.
# Registered in sys.modules first, as @dataclass needs to find its module.
_PATH = Path(__file__).resolve().parents[2] / "deploy" / "checks" / "canary.py"
_spec = importlib.util.spec_from_file_location("canary", _PATH)
canary = importlib.util.module_from_spec(_spec)
sys.modules["canary"] = canary
_spec.loader.exec_module(canary)

V4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
BASE = "https://api.example"
Q = [{"question": "Where is Moonveil?", "expect_source": "Moonveil"}]


def sse(*events) -> bytes:
    return "".join(f"event: {e}\ndata: {json.dumps(d)}\n\n" for e, d in events).encode()


GOOD = sse(
    ("meta", {"tone": "scholar"}),
    ("token", {"text": "In Gael Tunnel."}),
    ("sources", {"sources": [{"title": "Moonveil", "url": "u"}]}),
    ("images", {"images": []}),
    ("done", {"stats": {}}),
)


class Api:
    """Scripted API: answers create/chat/delete, records every call."""

    def __init__(self, chat=(200, GOOD), create=(200, b'{"id": "c1"}'), clock=None, chat_seconds=0):
        self.chat, self.create, self.clock, self.chat_seconds = chat, create, clock, chat_seconds
        self.calls: list[tuple[str, str, dict]] = []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, dict(headers)))
        if method == "POST" and url == f"{BASE}/conversations":
            return self.create
        if method == "POST" and url.endswith("/chat"):
            if self.clock is not None:
                self.clock.t += self.chat_seconds
            if isinstance(self.chat, Exception):
                raise self.chat
            return self.chat
        if method == "DELETE":
            return 200, b'{"deleted": true}'
        raise AssertionError(f"unexpected {method} {url}")

    def deletes(self):
        return [u for m, u, _ in self.calls if m == "DELETE"]


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def run(api, questions=Q, clock=None, max_seconds=90):
    return canary.run_canary(
        BASE, questions, transport=api, clock=clock or Clock(), max_seconds=max_seconds
    )


def test_passes_with_done_and_the_expected_source():
    api = Api()
    [result] = run(api)
    assert result.ok, result.problems
    assert api.deletes() == [f"{BASE}/conversations/c1"]


def test_sends_a_v4_visitor_id_on_every_call():
    api = Api()
    run(api)
    ids = {h["X-Visitor-Id"] for _, _, h in api.calls}
    assert len(ids) == 1 and V4.match(ids.pop())


def test_missing_done_event_fails():
    [result] = run(Api(chat=(200, sse(("meta", {}), ("token", {"text": "x"})))))
    assert not result.ok
    assert any("no done event" in p for p in result.problems)


def test_error_event_fails_with_its_message():
    [result] = run(Api(chat=(200, sse(("error", {"message": "Generation failed."})))))
    assert not result.ok
    assert any("Generation failed." in p for p in result.problems)


def test_expected_source_missing_fails():
    body = sse(("sources", {"sources": [{"title": "Rivers of Blood"}]}), ("done", {}))
    [result] = run(Api(chat=(200, body)))
    assert not result.ok
    assert any("Moonveil" in p and "Rivers of Blood" in p for p in result.problems)


def test_too_slow_fails():
    clock = Clock()
    [result] = run(Api(clock=clock, chat_seconds=120), clock=clock, max_seconds=90)
    assert not result.ok
    assert any("too slow" in p for p in result.problems)
    assert result.seconds == pytest.approx(120)


def test_refusal_reports_the_server_message_and_still_cleans_up():
    refusal = json.dumps(
        {"error": {"code": "budget_exhausted", "message": "The archive is resting for today."}}
    ).encode()
    api = Api(chat=(503, refusal))
    [result] = run(api)
    assert not result.ok
    assert any("503" in p and "resting" in p for p in result.problems)
    assert api.deletes() == [f"{BASE}/conversations/c1"]


def test_network_error_still_cleans_up():
    api = Api(chat=TimeoutError("read timed out"))
    [result] = run(api)
    assert not result.ok
    assert any("TimeoutError" in p for p in result.problems)
    assert api.deletes() == [f"{BASE}/conversations/c1"]


def test_failed_create_is_reported_without_a_delete():
    api = Api(create=(429, b'{"error": {"message": "Too many new conversations"}}'))
    [result] = run(api)
    assert not result.ok
    assert api.deletes() == []


def test_main_exit_code_follows_the_results(capsys):
    assert canary.main([BASE], transport=Api(), questions=Q) == 0
    bad = Api(chat=(200, sse(("error", {"message": "boom"}))))
    assert canary.main([BASE], transport=bad, questions=Q) == 1
    assert "FAIL" in capsys.readouterr().out
