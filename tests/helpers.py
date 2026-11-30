"""Shared factories and fakes for the test suite.

Fakes stand in for the expensive or networked pieces (LLM tiers, the bge model,
Qdrant), so unit tests stay fast and deterministic and never touch the network.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from core.retriever import RetrievedChunk
from core.router import ResolvedDecision


def make_chunk(
    title: str = "Page",
    *,
    score: float = 0.70,
    url: str | None = None,
    raw_text: str | None = None,
    section_heading: str = "Overview",
    chunk_type: str = "body",
    breadcrumb: list[str] | None = None,
    category: str = "item",
    entities: list[str] | None = None,
    subject: str = "",
    image_url: str | None = None,
) -> RetrievedChunk:
    return RetrievedChunk(
        score=score,
        boost=0.0,
        final_score=score,
        text=f"[{title}] {raw_text or title}",
        raw_text=raw_text if raw_text is not None else f"Text about {title} ({section_heading}).",
        url=url or f"https://wiki.example/{title.replace(' ', '+')}",
        title=title,
        category=category,
        doc_type="page",
        breadcrumb=breadcrumb if breadcrumb is not None else ["Items"],
        section_heading=section_heading,
        chunk_type=chunk_type,
        entities=entities if entities is not None else [title],
        image_url=image_url,
        source_type="wiki",
        subject=subject,
    )


def make_decision(**overrides: Any) -> ResolvedDecision:
    base: dict[str, Any] = dict(
        needs_retrieval=True,
        entity_focus=[],
        intent=None,
        chunk_type_bias=None,
        category_hint=None,
        needs_image=False,
        tone="scholar",
        retrieval_query=None,
        enumerate_group=None,
        facets=None,
        raw_mentions=[],
        resolution_debug={},
        used_call2=False,
    )
    base.update(overrides)
    return ResolvedDecision(**base)


class FakeStructuredLLM:
    """Stands in for a structured-output LLM chain: `.invoke(messages)` returns a
    preset response (or the result of a callable) and records every call."""

    def __init__(self, response: Any = None, fn: Callable[[list], Any] | None = None):
        self._response = response
        self._fn = fn
        self.calls: list[list] = []

    def invoke(self, messages: list) -> Any:
        self.calls.append(messages)
        if self._fn is not None:
            return self._fn(messages)
        return self._response


class FakeResolver:
    """Entity resolver with scripted shortlists: mention → [(name, score), ...]."""

    def __init__(self, shortlists: dict[str, list[tuple[str, float]]]):
        self._shortlists = shortlists

    def resolve(self, mention: str, shortlist: int = 5) -> list[tuple[str, float]]:
        return list(self._shortlists.get(mention, []))[:shortlist]


class FakeRouter:
    def __init__(self, decision: ResolvedDecision):
        self.decision = decision
        self.calls: list[tuple[str, str | None]] = []

    def route(self, question: str, history: str | None = None) -> ResolvedDecision:
        self.calls.append((question, history))
        return self.decision


@dataclass
class FakeRetriever:
    """Records every call. `retrieve_results` is consumed in order (one list of
    chunks per retrieve() call); rosters are fixed return values."""

    retrieve_results: list[list[RetrievedChunk]] = field(default_factory=list)
    enumerate_result: list[str] = field(default_factory=list)
    enumerate_results: list[list[str]] | None = None
    top_result: list[tuple[str, float]] = field(default_factory=list)
    retrieve_calls: list[dict] = field(default_factory=list)
    enumerate_calls: list[dict] = field(default_factory=list)
    top_calls: list[dict] = field(default_factory=list)

    def retrieve(self, query: str, **kwargs: Any) -> list[RetrievedChunk]:
        self.retrieve_calls.append({"query": query, **kwargs})
        if self.retrieve_results:
            return self.retrieve_results.pop(0)
        return []

    def enumerate_titles(self, group=None, category=None, doc_type="page", facets=None, limit=2000):
        self.enumerate_calls.append(
            {"group": group, "category": category, "doc_type": doc_type, "facets": facets}
        )
        if self.enumerate_results is not None:
            return self.enumerate_results.pop(0) if self.enumerate_results else []
        return list(self.enumerate_result)

    def top_by_facet(
        self,
        facet,
        group=None,
        category=None,
        doc_type="page",
        facets=None,
        n=15,
        desc=True,
        limit=4000,
    ):
        self.top_calls.append(
            {"facet": facet, "group": group, "category": category, "facets": facets, "desc": desc}
        )
        return list(self.top_result)


# ── Qdrant / model fakes for Retriever unit tests ────────────────────────────


class FakeVectorModel:
    """Stands in for SentenceTransformer: records encoded text, returns a fixed vector."""

    def __init__(self, vector: list[float] | None = None):
        self.vector = vector or [0.1, 0.2, 0.3]
        self.encoded: list[str] = []

    def encode(self, text: str, normalize_embeddings: bool = True):
        import numpy as np

        self.encoded.append(text)
        return np.asarray(self.vector, dtype="float32")


@dataclass
class _Point:
    score: float
    payload: dict


@dataclass
class _QueryResponse:
    points: list[_Point]


class FakeQdrantClient:
    """Minimal `query_points` double. Returns the scripted points (best first)."""

    def __init__(self, points: list[tuple[float, dict]]):
        self._points = [_Point(score=s, payload=p) for s, p in points]
        self.query_calls: list[dict] = []

    def query_points(self, **kwargs: Any) -> _QueryResponse:
        self.query_calls.append(kwargs)
        return _QueryResponse(points=self._points[: kwargs.get("limit", len(self._points))])


def payload(title: str, **overrides: Any) -> dict:
    """A flat Qdrant payload as the collection stores it."""
    p = {
        "text": f"[{title}] text",
        "raw_text": f"Text about {title}.",
        "url": f"https://wiki.example/{title.replace(' ', '+')}",
        "title": title,
        "category": "item",
        "doc_type": "page",
        "breadcrumb": ["Items"],
        "section_heading": "Overview",
        "chunk_type": "body",
        "entities": [title],
        "image_url": None,
        "source_type": "wiki",
        "subject": title,
    }
    p.update(overrides)
    return p


def parse_sse(body: str) -> list[tuple[str, dict]]:
    """Split an SSE body into (event, data) pairs, in order."""
    import json

    events: list[tuple[str, dict]] = []
    for frame in body.split("\n\n"):
        frame = frame.strip()
        if not frame:
            continue
        event, data = "message", {}
        for line in frame.splitlines():
            if line.startswith("event:"):
                event = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data = json.loads(line[len("data:") :].strip())
        events.append((event, data))
    return events
