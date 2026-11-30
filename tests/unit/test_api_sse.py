"""SSE contract of both chat routes (consumed by frontend/lib/useChatStream.ts):
meta → token* → sources → images → done, or a final `error` event.

The app is used WITHOUT its lifespan (no model / Qdrant / LLM is built); the
pipeline, generator, DB session and repository are replaced with fakes.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

import api.db.repository as repo
from api.db.session import get_session
from api.deps import get_generator, get_pipeline
from api.main import app
from core.pipeline import PipelineResult
from tests.helpers import make_chunk, make_decision, parse_sse


class FakePipeline:
    def __init__(self, fail: bool = False):
        self.fail = fail

    def run(self, question, history=None, k=8):
        if self.fail:
            raise RuntimeError("router tiers exhausted")
        chunk = make_chunk(
            "Moonveil",
            raw_text="Moonveil is a katana found in Gael Tunnel.",
            image_url="https://img.example/moonveil.png",
        )
        return PipelineResult(
            question=question,
            decision=make_decision(entity_focus=["Moonveil"]),
            chunks=[chunk],
            retrieved=True,
            timings={"router_ms": 1},
        )


class FakeGenerator:
    def __init__(self, tokens=("Moonveil ", "is in Gael Tunnel."), fail_after: int | None = None):
        self.tokens = tokens
        self.fail_after = fail_after

    def stream(self, result, history=None, trace=None):
        if trace is not None:
            trace["model"] = "fake-model"
        for i, t in enumerate(self.tokens):
            if self.fail_after is not None and i == self.fail_after:
                raise RuntimeError("LLM died mid-stream")
            yield t


@pytest.fixture
def client():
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


@dataclass
class FakeConversation:
    title: str = "Existing chat"


@pytest.fixture
def store(monkeypatch):
    """Replace the repository with an in-memory recorder."""
    saved: list[dict] = []

    async def get_conversation(db, conv_id, user_id, with_messages=False):
        return FakeConversation()

    async def get_recent_messages(db, conv_id, limit):
        return []

    async def add_message(db, conv_id, role, content, sources=None, images=None, tone=None):
        saved.append({"role": role, "content": content, "sources": sources})

    async def rename_conversation(db, conv_id, user_id, title=None, tone=None):
        return None

    for name, fn in [
        ("get_conversation", get_conversation),
        ("get_recent_messages", get_recent_messages),
        ("add_message", add_message),
        ("rename_conversation", rename_conversation),
    ]:
        monkeypatch.setattr(repo, name, fn)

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


def test_unknown_conversation_is_404(client, store, monkeypatch):
    async def missing(db, conv_id, user_id, with_messages=False):
        return None

    monkeypatch.setattr(repo, "get_conversation", missing)
    use(FakePipeline(), FakeGenerator())
    assert conv_chat(client).status_code == 404
