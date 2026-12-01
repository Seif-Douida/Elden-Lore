"""Per-visitor identity (F6): every browser sends a random UUID v4 in X-Visitor-Id
and only ever sees its own conversations. No sign-in."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import api.db.repository as repo
from api.auth import DEV_USER_ID, get_current_user, visitor_tag
from api.config import Settings
from api.db.session import get_session
from api.errors import ApiError
from api.main import app
from tests.helpers import make_gate

A = "0b5e6f1e-8f3a-4c7e-9a1d-2f4b6c8d0e1f"  # valid v4
B = "7d9a2c44-1e5b-4f80-b3c6-5a7e9d1f2b3c"  # valid v4


def settings(env: str) -> Settings:
    return Settings(_env_file=None, ENVIRONMENT=env)


async def test_valid_v4_is_returned():
    assert await get_current_user(A, settings("prod")) == uuid.UUID(A)


@pytest.mark.parametrize("env", ["dev", "prod"])
@pytest.mark.parametrize("value", ["nope", "", "0b5e6f1e8f3a4c7e9a1d", A + "x"])
async def test_invalid_value_is_400_in_every_env(env, value):
    with pytest.raises(ApiError) as e:
        await get_current_user(value, settings(env))
    assert (e.value.status, e.value.code) == (400, "invalid_visitor_id")


@pytest.mark.parametrize("env", ["dev", "prod"])
@pytest.mark.parametrize("value", [str(uuid.uuid1()), str(DEV_USER_ID), str(uuid.UUID(int=0))])
async def test_non_v4_uuid_is_400(env, value):
    """Only random v4 ids: the shared dev user can never be claimed by a visitor."""
    with pytest.raises(ApiError) as e:
        await get_current_user(value, settings(env))
    assert e.value.code == "invalid_visitor_id"


async def test_missing_is_the_dev_user_in_dev():
    assert await get_current_user(None, settings("dev")) == DEV_USER_ID


async def test_missing_is_400_in_prod():
    with pytest.raises(ApiError) as e:
        await get_current_user(None, settings("prod"))
    assert (e.value.status, e.value.code) == (400, "missing_visitor_id")


def test_visitor_tag_is_a_short_hash_never_the_id():
    tag = visitor_tag(uuid.UUID(A))
    assert tag == hashlib.sha256(A.encode()).hexdigest()[:8]
    assert tag not in A


# ── API level ─────────────────────────────────────────────────────────────────


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(app.state, "gate", make_gate())  # fresh limits per test
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def conversations(monkeypatch):
    """In-memory repository keyed by owner, like the real queries."""
    rows: dict[uuid.UUID, SimpleNamespace] = {}

    async def create_conversation(db, user_id, title, tone):
        now = datetime(2026, 11, 30, tzinfo=UTC)
        conv = SimpleNamespace(
            id=uuid.uuid4(),
            user_id=user_id,
            title=title,
            tone=tone,
            created_at=now,
            updated_at=now,
            messages=[],
        )
        rows[conv.id] = conv
        return conv

    async def list_conversations(db, user_id):
        return [c for c in rows.values() if c.user_id == user_id]

    async def get_conversation(db, conv_id, user_id, with_messages=False):
        conv = rows.get(conv_id)
        return conv if conv and conv.user_id == user_id else None

    for name, fn in [
        ("create_conversation", create_conversation),
        ("list_conversations", list_conversations),
        ("get_conversation", get_conversation),
    ]:
        monkeypatch.setattr(repo, name, fn)

    async def no_db():
        yield None

    app.dependency_overrides[get_session] = no_db
    return rows


def test_visitors_only_see_their_own_conversations(client, conversations):
    created = client.post("/conversations", json={}, headers={"X-Visitor-Id": A})
    assert created.status_code == 200
    conv_id = created.json()["id"]

    assert [c["id"] for c in client.get("/conversations", headers={"X-Visitor-Id": A}).json()] == [
        conv_id
    ]
    assert client.get("/conversations", headers={"X-Visitor-Id": B}).json() == []
    assert client.get(f"/conversations/{conv_id}", headers={"X-Visitor-Id": B}).status_code == 404
    assert client.get(f"/conversations/{conv_id}", headers={"X-Visitor-Id": A}).status_code == 200


def test_bad_header_is_a_json_400(client, conversations):
    res = client.get("/conversations", headers={"X-Visitor-Id": "nope"})
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "invalid_visitor_id"
