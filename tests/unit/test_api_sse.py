"""SSE contract of both chat routes (consumed by frontend/lib/useChatStream.ts):
meta → token* → sources → images → done, or a final `error` event.

The app is used WITHOUT its lifespan (no model / Qdrant / LLM is built); the
pipeline, generator, DB session and repository are replaced with fakes, and the
chat gate with a fresh, generous one (limits are tested in test_api_limits.py).
"""

from __future__ import annotations

import logging
import uuid

import pytest
from fastapi.testclient import TestClient

import api.db.repository as repo
from api.db.session import get_session
from api.deps import get_generator, get_pipeline
from api.main import app
from tests.helpers import (
    FakeGenerator,
    FakePipeline,
    install_fake_conversation_repo,
    make_gate,
    parse_sse,
)


@pytest.fixture
def client(monkeypatch):
    # The module-level app keeps its gate's counters across tests: give every
    # test its own, so limits never leak between them.
    monkeypatch.setattr(app.state, "gate", make_gate())
    yield TestClient(app)  # no `with` → lifespan (model/Qdrant/LLM) never runs
    app.dependency_overrides.clear()


def use(pipeline, generator):
    app.dependency_overrides[get_pipeline] = lambda: pipeline
    app.dependency_overrides[get_generator] = lambda: generator


def names(events):
    return [e for e, _ in events]


# ── stateless /chat ──────────────────────────────────────────────────────────


def test_chat_streams_events_in_protocol_order(client):
    use(FakePipeline(), FakeGenerator())
    res = client.post("/chat", json={"question": "where is moonveil"})
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(res.text)
    assert names(events) == ["meta", "token", "token", "sources", "images", "done"]
    assert "".join(d["text"] for e, d in events if e == "token") == "Moonveil is in Gael Tunnel."
    assert events[0][1] == {"tone": "scholar", "used_retrieval": True, "entity_fallback": False}
    assert events[-1][1]["stats"]["model"] == "fake-model"


def test_chat_pipeline_failure_becomes_an_error_event(client):
    use(FakePipeline(fail=True), FakeGenerator())
    events = parse_sse(client.post("/chat", json={"question": "q"}).text)
    assert names(events) == ["error"]


def test_chat_rejects_empty_questions(client):
    use(FakePipeline(), FakeGenerator())
    assert client.post("/chat", json={"question": ""}).status_code == 422


# ── conversation-aware /conversations/{id}/chat ──────────────────────────────


@pytest.fixture
def store(monkeypatch):
    """Replace the repository with an in-memory recorder."""
    saved = install_fake_conversation_repo(monkeypatch)

    async def no_db():
        yield None

    app.dependency_overrides[get_session] = no_db
    return saved


def conv_chat(client, question="where is moonveil"):
    return client.post(f"/conversations/{uuid.uuid4()}/chat", json={"question": question})


def test_conversation_chat_streams_and_persists_both_turns(client, store):
    use(FakePipeline(), FakeGenerator())
    events = parse_sse(conv_chat(client).text)
    assert names(events) == ["meta", "token", "token", "sources", "images", "done"]
    assert [m["role"] for m in store] == ["user", "assistant"]
    assert store[1]["content"] == "Moonveil is in Gael Tunnel."


def test_conversation_pipeline_failure_sends_error_and_logs_it(client, store, caplog):
    """F7: a failure before the first token used to break the stream silently (the
    200 headers were already sent): no `error` event, no log line."""
    use(FakePipeline(fail=True), FakeGenerator())
    with caplog.at_level(logging.ERROR, logger="api.conversations"):
        events = parse_sse(conv_chat(client).text)
    assert names(events) == ["error"]
    assert [m["role"] for m in store] == ["user"]  # the question is kept, no fake answer
    record = next(r for r in caplog.records if r.getMessage() == "chat.error")
    assert record.fields["stage"] == "pipeline"


def test_conversation_generation_failure_keeps_the_partial_answer(client, store):
    use(FakePipeline(), FakeGenerator(fail_after=1))
    events = parse_sse(conv_chat(client).text)
    assert names(events) == ["meta", "token", "error"]
    assert [m["role"] for m in store] == ["user", "assistant"]
    assert store[1]["content"] == "Moonveil "


def test_chat_done_logs_a_visitor_tag_never_the_visitor_id(client, store, caplog):
    """The visitor id is a bearer secret (it unlocks that visitor's chats)."""
    from api.auth import visitor_tag

    visitor = "0b5e6f1e-8f3a-4c7e-9a1d-2f4b6c8d0e1f"
    use(FakePipeline(), FakeGenerator())
    with caplog.at_level(logging.INFO):
        client.post(
            f"/conversations/{uuid.uuid4()}/chat",
            json={"question": "where is moonveil"},
            headers={"X-Visitor-Id": visitor},
        )
    done = next(r for r in caplog.records if r.getMessage() == "chat.done")
    assert done.fields["visitor"] == visitor_tag(uuid.UUID(visitor))
    assert "user_id" not in done.fields
    logged = " ".join(str(getattr(r, "fields", "")) + r.getMessage() for r in caplog.records)
    assert visitor not in logged


def test_unknown_conversation_is_404(client, store, monkeypatch):
    async def missing(db, conv_id, user_id, with_messages=False):
        return None

    monkeypatch.setattr(repo, "get_conversation", missing)
    use(FakePipeline(), FakeGenerator())
    assert conv_chat(client).status_code == 404
