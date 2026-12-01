"""The chat gate on the routes (F5): kill switch → 404 → per-IP limit → budget, all
BEFORE the user's message is saved; nothing is written and no budget is used by
a refused request. Plus: the stateless /chat route exists in dev only.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from api.config import Settings
from api.db.budget import PostgresBudget
from api.db.session import get_session
from api.deps import get_generator, get_pipeline
from api.limits import MemoryBudget
from api.main import app, create_app
from tests.helpers import (
    FakeGenerator,
    FakePipeline,
    ManualClock,
    install_fake_conversation_repo,
    make_gate,
)


@pytest.fixture
def client():
    app.dependency_overrides[get_pipeline] = lambda: FakePipeline()
    app.dependency_overrides[get_generator] = lambda: FakeGenerator()

    async def no_db():
        yield None

    app.dependency_overrides[get_session] = no_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def exists():
    return {"conv": True}


@pytest.fixture
def saved(monkeypatch, exists):
    return install_fake_conversation_repo(monkeypatch, exists=lambda: exists["conv"])


def gate(monkeypatch, **kwargs):
    g = make_gate(**kwargs)
    monkeypatch.setattr(app.state, "gate", g)
    return g


def ask(client):
    return client.post(
        f"/conversations/{uuid.uuid4()}/chat", json={"question": "where is moonveil"}
    )


def error(res) -> dict:
    return res.json()["error"]


def test_kill_switch_is_503_and_saves_nothing(client, saved, monkeypatch):
    gate(monkeypatch, enabled=False)
    res = ask(client)
    assert res.status_code == 503
    assert error(res) == {
        "code": "chat_disabled",
        "message": "The archive is closed for now. Please check back later.",
    }
    assert saved == []


def test_kill_switch_comes_before_the_conversation_lookup(client, saved, exists, monkeypatch):
    gate(monkeypatch, enabled=False)
    exists["conv"] = False
    assert ask(client).status_code == 503


def test_ip_limit_is_429_with_retry_after_and_saves_nothing(client, saved, monkeypatch):
    gate(monkeypatch, chat_rules=[(1, 60)])
    assert ask(client).status_code == 200
    assert [m["role"] for m in saved] == ["user", "assistant"]
    res = ask(client)
    assert res.status_code == 429
    assert res.headers["retry-after"] == "60"
    assert error(res) == {
        "code": "rate_limited",
        "message": "Too many questions at once. Try again in 60 seconds.",
        "retry_after": 60,
    }
    assert [m["role"] for m in saved] == ["user", "assistant"]  # nothing new


def test_spent_budget_is_503_and_saves_nothing(client, saved, monkeypatch):
    gate(monkeypatch, daily_limit=0)
    res = ask(client)
    assert res.status_code == 503
    assert error(res) == {
        "code": "budget_exhausted",
        "message": "The archive is resting for today. Come back tomorrow.",
    }
    assert saved == []


def test_ip_refusal_does_not_use_budget(client, saved, monkeypatch):
    clock = ManualClock()
    gate(monkeypatch, chat_rules=[(1, 60)], daily_limit=2, clock=clock)
    assert ask(client).status_code == 200  # budget 1/2
    assert ask(client).status_code == 429  # refused by IP: must not count
    clock.t += 61
    assert ask(client).status_code == 200  # budget 2/2; would be 503 if the 429 had counted


def test_unknown_conversation_is_404_without_using_ip_slot_or_budget(
    client, saved, exists, monkeypatch
):
    gate(monkeypatch, chat_rules=[(1, 60)], daily_limit=1)
    exists["conv"] = False
    assert ask(client).status_code == 404
    exists["conv"] = True
    assert ask(client).status_code == 200


def test_create_conversation_is_rate_limited(client, monkeypatch):
    import api.db.repository as repo

    async def create_conversation(db, user_id, title, tone):
        raise AssertionError("must not be called when refused")

    gate(monkeypatch, create_rules=[(0, 3600)])
    monkeypatch.setattr(repo, "create_conversation", create_conversation)
    res = client.post("/conversations", json={})
    assert res.status_code == 429
    assert error(res)["message"] == "Too many new conversations at once. Try again in 60 minutes."


# ── app factory ───────────────────────────────────────────────────────────────


def paths(application) -> set[str]:
    return set(application.openapi()["paths"])


@pytest.fixture
def no_env_db(monkeypatch):
    """core.retriever runs load_dotenv() at import, so a local .env's DATABASE_URL
    sits in os.environ; settings tests must not depend on it."""
    monkeypatch.delenv("DATABASE_URL", raising=False)


def test_prod_app_has_no_stateless_chat():
    prod = create_app(Settings(_env_file=None, ENVIRONMENT="prod"))
    assert "/chat" not in paths(prod)
    assert TestClient(prod).post("/chat", json={"question": "hi"}).status_code == 404
    assert "/conversations/{conv_id}/chat" in paths(prod)


def test_dev_app_keeps_stateless_chat():
    assert "/chat" in paths(create_app(Settings(_env_file=None, ENVIRONMENT="dev")))


def test_gate_is_built_from_settings(no_env_db):
    s = Settings(_env_file=None, CHAT_ENABLED="false", DAILY_QUESTION_BUDGET="42")
    g = create_app(s).state.gate
    assert g.enabled is False
    assert g.daily_limit == 42
    assert isinstance(g.budget, MemoryBudget)  # no DATABASE_URL
    with_db = Settings(_env_file=None, DATABASE_URL="postgresql+asyncpg://u:p@db:5432/x")
    assert isinstance(create_app(with_db).state.gate.budget, PostgresBudget)
