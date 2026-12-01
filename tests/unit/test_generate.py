"""Generator streaming through the tier chain (core/generate.py)."""

from __future__ import annotations

from types import SimpleNamespace

from core.generate import Generator
from core.pipeline import PipelineResult
from tests.helpers import make_chunk, make_decision


class FakeChain:
    """Stands in for core.fallback.FallbackChain: streams chunks, records the answering tier."""

    def __init__(self, parts, model="gemini-3.5-flash-lite"):
        self.parts, self.model, self.calls = parts, model, []

    def stream(self, messages, trace=None):
        self.calls.append(messages)
        if trace is not None:
            trace["model"] = self.model
        for p in self.parts:
            yield SimpleNamespace(content=p)


def result():
    return PipelineResult(
        question="What does Radahn drop?",
        decision=make_decision(),
        chunks=[make_chunk(title="Starscourge Radahn")],
        retrieved=True,
    )


def test_tokens_stream_and_the_answering_tier_is_traced():
    chain = FakeChain(["Radahn ", "", [{"type": "text", "text": "drops a Remembrance."}]])
    trace: dict = {}
    out = list(Generator(llm=chain).stream(result(), trace=trace))
    assert out == ["Radahn ", "drops a Remembrance."]  # empty chunk dropped, blocks flattened
    assert trace["model"] == "gemini-3.5-flash-lite"
    assert len(chain.calls) == 1


def test_streaming_without_a_trace_still_works():
    assert list(Generator(llm=FakeChain(["ok"])).stream(result())) == ["ok"]
