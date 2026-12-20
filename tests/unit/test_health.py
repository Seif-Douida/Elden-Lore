"""/health and /health/models (api/routers/health.py): what the uptime watcher reads to
open a `models` issue when a configured model is retired. No network, no lifespan.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import api.routers.health as health_route
import core.fallback as fb
from api.main import app

TIERS = [
    "gen:gemini-3.5-flash-lite",
    "gen:gemini-2.5-flash",
    "router:gemini-3.5-flash-lite",
    "call2:gemini-decision-1",
]


class FakeCatalog:
    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def get(self):
        self.calls += 1
        return self.answer


@pytest.fixture
def h(monkeypatch):
    h = fb.TierHealth()
    monkeypatch.setattr(health_route, "HEALTH", h)
    monkeypatch.setattr(health_route, "configured_tiers", lambda: list(TIERS))
    return h


def catalog(monkeypatch, answer):
    cat = FakeCatalog(answer)
    monkeypatch.setattr(health_route, "CATALOG", cat)
    return cat


def test_health_lists_gone_models(h):
    h.record_failure("gemini-2.5-flash", "gone", 3600)
    body = TestClient(app).get("/health").json()
    assert set(body["llm_gone"]) == {"gemini-2.5-flash"}
    assert body["llm_cooling"]["gemini-2.5-flash"]["kind"] == "gone"


def test_health_has_an_empty_gone_list_normally(h):
    assert TestClient(app).get("/health").json()["llm_gone"] == {}


def test_models_does_not_ask_google_when_nothing_is_gone(h, monkeypatch):
    cat = catalog(monkeypatch, {"models": []})
    assert TestClient(app).get("/health/models").json() == {"gone": {}, "tiers": TIERS}
    assert cat.calls == 0


def test_models_lists_what_google_offers_that_is_not_configured(h, monkeypatch):
    h.record_failure("gemini-2.5-flash", "gone", 3600)
    offered = [
        {"id": "gemini-3.5-flash-lite", "display_name": "3.5 FL", "kind": "text"},  # configured
        {"id": "gemini-3.8-flash", "display_name": "Gemini 3.8 Flash", "kind": "text"},
        {"id": "gemini-decision-1", "display_name": "Decision 1", "kind": "decision"},  # idem
        {"id": "gemini-decision-2", "display_name": "Decision 2", "kind": "decision"},
    ]
    catalog(monkeypatch, {"models": offered})

    body = TestClient(app).get("/health/models").json()

    assert set(body["gone"]) == {"gemini-2.5-flash"}
    assert body["tiers"] == TIERS
    assert [m["id"] for m in body["candidates"]] == ["gemini-3.8-flash", "gemini-decision-2"]


def test_models_reports_a_failed_listing(h, monkeypatch):
    h.record_failure("gemini-2.5-flash", "gone", 3600)
    catalog(monkeypatch, {"error": "Google's model list answered HTTP 503"})
    body = TestClient(app).get("/health/models").json()
    assert body["candidates_error"] == "Google's model list answered HTTP 503"
    assert "candidates" not in body


class _PipelineWithReranker:
    def reranker_state(self):
        return "ready"


def test_health_reports_the_reranker_state(h):
    app.state.pipeline = _PipelineWithReranker()
    try:
        assert TestClient(app).get("/health").json()["reranker"] == "ready"
    finally:
        app.state.pipeline = None
    assert TestClient(app).get("/health").json()["reranker"] == "off"
