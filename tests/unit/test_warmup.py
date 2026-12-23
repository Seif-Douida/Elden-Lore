"""Warm-up before serving: the first visitor must not pay for a cold model and cold
Qdrant pages (M3a smoke test: retrieval 5.9 s on the first request, 0.48 s after).
The lifespan calls api.main.warm_up() before uvicorn starts accepting requests."""

from __future__ import annotations

import logging

from api.main import warm_up
from core.pipeline import Pipeline
from core.retriever import QUERY_INSTRUCTION, Retriever
from tests.helpers import FakeQdrantClient, FakeRouter, FakeVectorModel, make_decision


def test_retriever_warm_up_embeds_and_queries_once():
    model, client = FakeVectorModel(), FakeQdrantClient([])
    timings = Retriever(model=model, client=client, collection="c").warm_up()

    assert len(model.encoded) == 1
    assert model.encoded[0].startswith(QUERY_INSTRUCTION)  # same path as a real query
    assert len(client.query_calls) == 1
    assert client.query_calls[0]["collection_name"] == "c"
    assert client.query_calls[0]["limit"] == 1
    assert set(timings) == {"embed_ms", "qdrant_ms"}
    assert all(isinstance(v, int) and v >= 0 for v in timings.values())


def test_pipeline_warm_up_delegates_to_the_retriever():
    client = FakeQdrantClient([])
    retriever = Retriever(model=FakeVectorModel(), client=client, collection="c")
    pipeline = Pipeline(router=FakeRouter(make_decision()), retriever=retriever)
    assert set(pipeline.warm_up()) == {"embed_ms", "qdrant_ms"}
    assert len(client.query_calls) == 1


class _Warm:
    def warm_up(self):
        return {"embed_ms": 3, "qdrant_ms": 4}


class _Broken:
    def warm_up(self):
        raise ConnectionError("qdrant not up yet")


def test_main_warm_up_logs_timings(caplog):
    with caplog.at_level(logging.INFO, logger="api.main"):
        assert warm_up(_Warm()) == {"embed_ms": 3, "qdrant_ms": 4}
    record = next(r for r in caplog.records if r.getMessage() == "warmup")
    assert record.fields == {"embed_ms": 3, "qdrant_ms": 4}


def test_main_warm_up_never_raises_and_logs_the_failure(caplog):
    """A Qdrant blip at boot must not stop the API from starting."""
    with caplog.at_level(logging.WARNING, logger="api.main"):
        assert warm_up(_Broken()) is None
    assert any(r.getMessage() == "warmup.failed" for r in caplog.records)


def test_warm_up_includes_one_rerank():
    from core.pipeline import SearchConfig
    from tests.helpers import FakeReranker

    reranker = FakeReranker()
    retriever = Retriever(model=FakeVectorModel(), client=FakeQdrantClient([]), collection="c")
    pipeline = Pipeline(
        router=FakeRouter(make_decision()),
        retriever=retriever,
        reranker=reranker,
        search=SearchConfig(rerank=True),
    )
    assert set(pipeline.warm_up()) == {"embed_ms", "qdrant_ms", "rerank_ms"}
    assert len(reranker.calls) == 1
    off = Pipeline(router=FakeRouter(make_decision()), retriever=retriever)
    assert "rerank_ms" not in off.warm_up()


def test_warm_up_asks_the_backup_once_even_when_the_first_model_fails():
    # The backup is rarely used: asking it at startup lists a retired one in /health llm_gone.
    from core.pipeline import SearchConfig
    from tests.helpers import FakeReranker

    first, backup = FakeReranker(raises=RuntimeError("down")), FakeReranker()
    pipeline = Pipeline(
        router=FakeRouter(make_decision()),
        retriever=Retriever(model=FakeVectorModel(), client=FakeQdrantClient([]), collection="c"),
        reranker=first,
        backup_reranker=backup,
        search=SearchConfig(rerank=True),
    )
    assert set(pipeline.warm_up()) == {"embed_ms", "qdrant_ms"}
    assert len(first.calls) == len(backup.calls) == 1
    backup.raises = RuntimeError("down")
    pipeline.warm_up()  # never raises
