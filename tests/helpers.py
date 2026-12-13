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

    def invoke(self, messages: list, **_: Any) -> Any:  # accepts trace= like FallbackChain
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


# ── API-level fakes (pipeline, generator, conversation repo, chat gate) ─────────


class FakePipeline:
    """Stands in for core.pipeline.Pipeline: one Moonveil chunk, or a failure."""

    def __init__(self, fail: bool = False):
        self.fail = fail

    def run(self, question, history=None, k=8):
        from core.pipeline import PipelineResult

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
    """Stands in for core.generate.Generator: streams fixed tokens, or dies mid-stream."""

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


@dataclass
class FakeConversation:
    title: str = "Existing chat"


def install_fake_conversation_repo(monkeypatch, exists: Callable[[], bool] = lambda: True):
    """Replace api.db.repository's chat-path functions with an in-memory recorder.
    Returns the list of saved messages ({role, content, sources})."""
    import api.db.repository as repo

    saved: list[dict] = []

    async def get_conversation(db, conv_id, user_id, with_messages=False):
        return FakeConversation() if exists() else None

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
    return saved


class ManualClock:
    """A monotonic clock the test moves by hand."""

    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def make_gate(
    *,
    enabled: bool = True,
    daily_limit: int = 10_000,
    chat_rules=((10_000, 60),),
    create_rules=((10_000, 3600),),
    clock: Callable[[], float] | None = None,
):
    """A ChatGate with an in-memory budget; generous by default so API tests that
    aren't about limits never trip them."""
    from api.limits import ChatGate, MemoryBudget, SlidingWindowLimiter

    clock = clock or ManualClock()
    return ChatGate(
        enabled=enabled,
        budget=MemoryBudget(),
        daily_limit=daily_limit,
        timezone="America/Los_Angeles",
        chat_limiter=SlidingWindowLimiter(list(chat_rules), clock=clock),
        create_limiter=SlidingWindowLimiter(list(create_rules), clock=clock),
    )


# ── Wiki pages (data_pipeline/corpus) ─────────────────────────────────────────
# Hand-written HTML in the old Fextralife layout. It copies the markup patterns
# only; no wiki text is ever committed (cached pages stay local).

WIKI = "https://eldenring.wiki.fextralife.com"


def wiki_url(title: str) -> str:
    return f"{WIKI}/{title.replace(' ', '+')}"


def wiki_html(
    title: str,
    body: str = "",
    *,
    url: str | None = None,
    breadcrumb: tuple[str, ...] | list[str] = (),
    infobox: str = "",
    canonical: bool = True,
    head: str = "",
) -> str:
    """A cached page: canonical link, page title, breadcrumbs, the content block."""
    link = f'<link rel="canonical" href="{url or wiki_url(title)}" />' if canonical else ""
    crumbs = "".join(f'<a href="{wiki_url(c)}">{c}</a>' for c in breadcrumb)
    return (
        f"<html><head><title>{title} | Elden Ring Wiki</title>{link}{head}</head><body>"
        f'<div id="breadcrumbs-container"><a href="{WIKI}/Elden+Ring+Wiki">Elden Ring Wiki</a>'
        f'{crumbs}<div id="breadcrumbs-bcontainer" style="display:none;">'
        f'<a href="#" id="btnCreateBreadcrumb">+</a></div></div>'
        f'<h1 id="page-title">{title} | Elden Ring Wiki</h1>'
        f'<div id="wiki-content-block">{infobox}{body}</div>'
        "</body></html>"
    )


def write_cache(cache_dir, url: str, html: str, mtime: float | None = None):
    """Write `html` where the old scraper cached `url` (md5 of the URL); optional mtime."""
    import hashlib
    import os
    from pathlib import Path

    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{hashlib.md5(url.encode()).hexdigest()}.html"
    path.write_text(html, encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


# ── Corpus builds: embed / load (data_pipeline/corpus) ───────────────────────


def synthetic_chunk(i: int, title: str | None = None) -> dict:
    """A chunk row in the build's JSON shape with synthetic text; chunk_id = i + 1 in hex."""
    title = title or f"Page {i}"
    return {
        "chunk_id": f"{i + 1:016x}",
        "text": f"[{title}]\nSynthetic passage {i}.",
        "raw_text": f"Synthetic passage {i}.",
        "url": wiki_url(title),
        "title": title,
        "category": "item",
        "doc_type": "page",
        "breadcrumb": [],
        "section_heading": "Overview",
        "chunk_type": "body",
        "entities": [title],
        "image_url": None,
        "source_type": "wiki",
        "facets": {"dlc": False, "subject": title},
        "stats": {},
    }


def unit_vectors_for(texts: list[str], dim: int = 768):
    """A fake bge encoder: one deterministic unit vector per text."""
    import hashlib

    import numpy as np

    rows = []
    for text in texts:
        seed = int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)
        v = np.random.default_rng(seed).normal(size=dim)
        rows.append(v / np.linalg.norm(v))
    return np.asarray(rows, dtype=np.float32)


def make_embedded_build(root, build_id: str, chunks: list[dict]):
    """builds/<build_id>/ under `root` with chunks.jsonl and a finished embeddings/."""
    from pathlib import Path

    from corpus import build, embed

    out = Path(root) / "builds" / build_id
    out.mkdir(parents=True)
    build.write_jsonl(out / "chunks.jsonl", chunks)
    cache = embed.EmbedCache(Path(root) / f"embed_cache_{build_id}.sqlite")
    try:
        embed.embed_build(out, unit_vectors_for, cache)
    finally:
        cache.close()
    return out


# ── ONNX cross-encoder fakes (core/reranker.py) ──────────────────────────────


@dataclass
class FakePairEncoding:
    ids: list[int]
    attention_mask: list[int]
    type_ids: list[int]


class FakePairTokenizer:
    """Stands in for tokenizers.Tokenizer on (query, passage) pairs. Each pair
    encodes as [101, len(passage), 102], so a fake session can tell rows apart."""

    def __init__(self, vocab: dict[str, int] | None = None):
        self.vocab = vocab or {"[PAD]": 0}
        self.truncation: dict | None = None
        self.padding: dict | None = None
        self.batches: list[list[tuple[str, str]]] = []

    def enable_truncation(self, max_length, **kwargs):
        self.truncation = {"max_length": max_length, **kwargs}

    def enable_padding(self, **kwargs):
        self.padding = kwargs

    def token_to_id(self, token: str):
        return self.vocab.get(token)

    def encode_batch(self, pairs):
        self.batches.append(list(pairs))
        return [FakePairEncoding([101, len(p), 102], [1, 1, 1], [0, 1, 1]) for _, p in pairs]


@dataclass
class _FakeInput:
    name: str


class FakeOnnxSession:
    """A cross-encoder session: one logit per row, equal to input_ids[:, 1]."""

    def __init__(self, inputs=("input_ids", "attention_mask", "token_type_ids")):
        self._inputs = [_FakeInput(n) for n in inputs]
        self.feeds: list[dict] = []

    def get_inputs(self):
        return self._inputs

    def run(self, output_names, feeds):
        import numpy as np

        self.feeds.append(feeds)
        return [feeds["input_ids"][:, 1:2].astype(np.float32)]


class FakeReranker:
    """Stands in for core.reranker.OnnxReranker. `scores` is a list (returned as is)
    or a callable (query, passages) -> list; default: the passage length. Records
    every call; `sleep_s` and `raises` simulate a slow or broken model."""

    def __init__(self, scores=None, raises: Exception | None = None, sleep_s: float = 0.0):
        from core.reranker import RerankerSpec

        self.spec = RerankerSpec("fake", "fake/reranker", "0" * 40, "onnx/model.onnx", False)
        self.scores, self.raises, self.sleep_s = scores, raises, sleep_s
        self.calls: list[tuple[str, list[str]]] = []

    def score(self, query: str, passages: list[str]) -> list[float]:
        import time

        self.calls.append((query, list(passages)))
        if self.sleep_s:
            time.sleep(self.sleep_s)
        if self.raises is not None:
            raise self.raises
        if callable(self.scores):
            return self.scores(query, passages)
        if self.scores is not None:
            return list(self.scores)
        return [float(len(p)) for p in passages]


def title_of(text: str) -> str:
    """make_chunk's text is '[Title] ...'."""
    return text[1 : text.index("]")]
