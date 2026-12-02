"""deploy/checks/models_report.py: turns /health/models into the `models` issue body.

Prints nothing when no configured model is gone (the workflow then closes an open issue),
the issue body when one is, and fails when the API can't be read (never a silent "all
good"). The transport is injected, so these tests script the API's answer.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

# deploy/checks/ isn't a package (the script runs standalone): load it by path.
_PATH = Path(__file__).resolve().parents[2] / "deploy" / "checks" / "models_report.py"
_spec = importlib.util.spec_from_file_location("models_report", _PATH)
report = importlib.util.module_from_spec(_spec)
sys.modules["models_report"] = report
_spec.loader.exec_module(report)

BASE = "https://api.example"
TIERS = [
    "gen:gemini-3.5-flash-lite",
    "gen:gemini-2.5-flash",
    "router:gemini-3.5-flash-lite",
    "router:gemma-4-31b-it",
    "call2:gemini-decision-1",
]
GONE = {
    "gone": {
        "gemini-3.5-flash-lite": {"since": "2026-12-02T13:17:20Z"},
        "gemini-decision-1": {"since": "2026-12-02T13:17:21Z"},
    },
    "tiers": TIERS,
    "candidates": [
        {"id": "gemini-3.8-flash", "display_name": "Gemini 3.8 Flash", "kind": "text"},
        {"id": "gemini-decision-2", "display_name": "Gemini Decision 2", "kind": "decision"},
    ],
}


def run(capsys, status=200, body=None, exc=None):
    calls = []

    def transport(url, timeout):
        calls.append(url)
        if exc:
            raise exc
        return status, json.dumps(body).encode() if isinstance(body, dict) else (body or b"")

    code = report.main([BASE + "/"], transport=transport)
    out = capsys.readouterr()
    return code, out.out, out.err, calls


def test_nothing_gone_prints_nothing(capsys):
    code, out, err, calls = run(capsys, body={"gone": {}, "tiers": TIERS})
    assert (code, out) == (0, "")
    assert calls == [BASE + "/health/models"]
    assert "no configured model is gone" in err


def test_a_gone_model_gives_an_issue_body(capsys):
    code, out, _, _ = run(capsys, body=GONE)
    assert code == 0
    # Each gone model with the roles that use it and since when
    assert "| `gemini-3.5-flash-lite` | gen, router | 2026-12-02T13:17:20Z |" in out
    assert "| `gemini-decision-1` | call2 | 2026-12-02T13:17:21Z |" in out
    # The configured order, per role
    assert "- gen: `gemini-3.5-flash-lite`, `gemini-2.5-flash`" in out
    # Replacements Google offers, split by kind
    assert "`gemini-3.8-flash` (Gemini 3.8 Flash)" in out
    assert "`gemini-decision-2` (Gemini Decision 2)" in out
    # What to do about it
    for step in ("GEN_TIER_ORDER", "DECISION_MODEL", "/opt/elden-path/.env", "deploy.sh"):
        assert step in out
    assert "_DEFAULT_GEN_ORDER" in out


def test_a_failed_listing_still_gives_the_body_with_the_reason(capsys):
    body = {k: v for k, v in GONE.items() if k != "candidates"}
    body["candidates_error"] = "Google's model list answered HTTP 503"
    code, out, _, _ = run(capsys, body=body)
    assert code == 0
    assert "Google's model list answered HTTP 503" in out
    assert "ai.google.dev/gemini-api/docs/models" in out


def test_an_api_without_the_endpoint_is_reported_apart(capsys):
    """After a rollback to a commit before /health/models, the workflow skips the check
    (exit 2) instead of failing every run or closing an open issue."""
    code, out, err, _ = run(capsys, status=404, body=b'{"detail":"Not Found"}')
    assert (code, out) == (2, "")
    assert "no /health/models" in err


@pytest.mark.parametrize(
    ("status", "body", "exc"),
    [
        (502, b"bad gateway", None),
        (200, b"<html>not json</html>", None),
        (200, {"tiers": TIERS}, None),  # no "gone" key: an older API
        (0, None, OSError("connection refused")),
    ],
)
def test_an_unreadable_answer_fails(capsys, status, body, exc):
    code, out, err, _ = run(capsys, status=status, body=body, exc=exc)
    assert code == 1 and out == ""
    assert err
