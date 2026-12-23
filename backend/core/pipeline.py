"""
backend/core/pipeline.py

Wires the router and the retriever into one "question in → chunks out" flow.
This is the integration seam between the two validated components.

Rules (decided from stress-test evidence):
  - entity_focus → HARD filter, with graceful FALLBACK: if the entity filter
    returns nothing (wrong/missing/mis-cased entity), retry WITHOUT the entity
    filter so the user still gets good vector+boost results instead of empty.
    Fallback is logged — repeated fallbacks signal an entity-resolution problem.
  - boosts → all four (section, breadcrumb, chunktype, diversity) whenever the
    router supplies an intent; diversity-only when it doesn't.
  - needs_retrieval == False → short-circuit, return no chunks (greetings).
  - M7a rerank mode (SearchConfig.rerank; serving default on, RERANK_ENABLED=0 = off): the pool is
    production's filtered search plus an unfiltered search (and, in the eval, the
    link-graph neighbourhood of the routed entity), duplicate texts dropped keeping the
    filtered copy; a reranker orders it and it is cut to k. The served reranker is the
    decision model (RERANK_MODEL=dmyes, core/dm_reranker.py); the ONNX cross-encoders
    remain for the eval. When the decision model is over its free-tier budget, paused,
    retired or fails fast, a second one (RERANK_BACKUP_MODEL) ranks the question in what is
    left of the same time limit. Any other failure (no model, error, timeout, wrong scores),
    or both models out, falls back to today's order, with a note.

Output bundles the chunks with the routing decision and diagnostics, ready for
the generation layer to build a prompt.
"""

from __future__ import annotations

import logging
import math
import os
import re
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from core import llm as _llm
from core.dm_reranker import (
    BACKUP_MODEL,
    DEFAULT_TPM,
    MODEL,
    DmReranker,
    RerankSkipped,
    backup_may_help,
)
from core.reranker import RERANK_MODELS, OnnxReranker
from core.retriever import RetrievedChunk, Retriever
from core.router import ResolvedDecision, Router

log = logging.getLogger(__name__)

# Facet whitelist — the LLM sometimes emits junk keys ('enumerate_group' inside
# facets) or malformed ones; only these reach the retriever as hard filters.
# Every key here must exist as a payload field (data_pipeline/corpus/facets.py
# compute_facets), or the hard filter can only ever match nothing.
_FACET_KEYS = {
    "dlc",
    "weapon_type",
    "weak_to",
    "weight_min",
    "weight_max",
    "fp_cost_min",
    "fp_cost_max",
}
_SCALING_KEY = re.compile(r"^scaling_(str|dex|int|fai|arc)_(min|max)$")
_SORT_VALUES = {"weight_desc", "weight_asc", "fp_cost_desc", "fp_cost_asc"}


def _clean_facets(facets) -> dict | None:
    """Keep only well-formed facet keys the retriever understands. Returns None when
    nothing valid remains (so a hallucinated facet can't empty the retrieval)."""
    if not isinstance(facets, dict):
        return None
    out: dict = {}
    for k, v in facets.items():
        if k == "sort":
            if isinstance(v, str) and v in _SORT_VALUES:
                out[k] = v
        elif k in _FACET_KEYS or _SCALING_KEY.match(k):
            out[k] = v
    return out or None


# Deterministic superlative detection — the Gemma router intermittently omits the
# sort/group for "heaviest/lightest/cheapest X", and then improvises a WRONG ranking
# (e.g. ranking armor by Robustness, not weight). Detect the pattern in code so it's
# reliable regardless of the LLM.
_SUPERLATIVE_RE = re.compile(r"\b(heaviest|lightest|cheapest)\b", re.I)
_SUPERLATIVE_CAT = [
    (re.compile(r"\bsorcer", re.I), "Sorceries"),
    (re.compile(r"\bincantation", re.I), "Incantations"),
    # Armor: a named slot ranks that slot's pieces (breadcrumb leaf); "armor" alone ranks
    # full sets, each weighing its pieces (corpus facets.set_weights, 2026-12-20).
    (re.compile(r"\bhelm|\bhead\s*piece", re.I), "Helms"),
    (re.compile(r"\bchest\b|\bbody armou?r|\brobes?\b", re.I), "Chest Armor"),
    (re.compile(r"\bgauntlet|\barm armou?r|\bbracers?\b|\bgloves?\b", re.I), "Gauntlets"),
    (re.compile(r"\bgreaves|\bleg armou?r|\bleggings", re.I), "Leg Armor"),
    (re.compile(r"\bgreatshield", re.I), "Greatshields"),
    (re.compile(r"\bmedium shield", re.I), "Medium Shields"),
    (re.compile(r"\bsmall shield", re.I), "Small Shields"),
    (re.compile(r"\bthrusting shield", re.I), "Weapons"),  # a weapon class, below
    (re.compile(r"\bshield", re.I), "Shields"),
    (re.compile(r"\barmou?r", re.I), "Armor Sets"),
    (
        re.compile(
            r"\bweapon|\bsword|\bkatana|\bgreatsword|\baxe|\bspear|\bhalberd|"
            r"\bdagger|\bhammer|\bbow|\bgreatbow|\bcrossbow|\bstaff|\bstaves|\bseal|\bfist|\bwhip|\breaper|"
            r"\bflail|\btwinblade|\bclaw|\bgreataxe|\btorch|\bballista|\bbackhand blade|"
            r"\bperfume bottle|\bthrowing blade|\bhand-to-hand",
            re.I,
        ),
        "Weapons",
    ),
]

# A named weapon class narrows a "Weapons" superlative to its `weapon_type` facet (the
# canonical names of corpus facets.py). Most specific first: "curved greatsword" before
# "greatsword" before plain "sword" (which stays all weapons).
_WEAPON_CLASSES = [
    (r"colossal swords?", "Colossal Swords"),
    (r"colossal weapons?", "Colossal Weapons"),
    (r"curved greatswords?", "Curved Greatswords"),
    (r"light greatswords?", "Light Greatswords"),
    (r"great ?katanas?", "Great Katanas"),
    (r"heavy thrusting swords?", "Heavy Thrusting Swords"),
    (r"thrusting swords?", "Thrusting Swords"),
    (r"thrusting shields?", "Thrusting Shields"),
    (r"curved swords?", "Curved Swords"),
    (r"straight swords?", "Straight Swords"),
    (r"greatswords?", "Greatswords"),
    (r"katanas?", "Katanas"),
    (r"great ?spears?", "Great Spears"),
    (r"spears?", "Spears"),
    (r"great ?hammers?", "Great Hammers"),
    (r"hammers?", "Hammers"),
    (r"great ?axes?", "Greataxes"),
    (r"axes?", "Axes"),
    (r"halberds?", "Halberds"),
    (r"daggers?", "Daggers"),
    (r"twinblades?", "Twinblades"),
    (r"reapers?", "Reapers"),
    (r"whips?", "Whips"),
    (r"flails?", "Flails"),
    (r"fists?", "Fists"),
    (r"beast claws?", "Beast Claws"),
    (r"claws?", "Claws"),
    (r"backhand blades?", "Backhand Blades"),
    (r"great ?bows?", "Greatbows"),
    (r"light ?bows?", "Light Bows"),
    (r"crossbows?", "Crossbows"),
    (r"ballista[es]?", "Ballistae"),
    (r"bows?", "Bows"),
    (r"(?:glintstone )?(?:staff|staffs|staves)", "Glintstone Staffs"),
    (r"(?:sacred )?seals?", "Sacred Seals"),
    (r"torch(?:es)?", "Torches"),
    (r"perfume bottles?", "Perfume Bottles"),
    (r"throwing blades?", "Throwing Blades"),
    (r"hand-to-hand arts?", "Hand-to-Hand Arts"),
]
_WEAPON_CLASS_RE = [(re.compile(rf"\b{pat}\b", re.I), name) for pat, name in _WEAPON_CLASSES]


def _detect_superlative(question: str) -> tuple[str | None, str | None, dict | None]:
    """('weight_desc', 'Armor Sets', None) for 'heaviest armor', ('weight_asc', 'Weapons',
    {'weapon_type': 'Greatswords'}) for 'lightest greatsword' → (sort, group, facets)."""
    m = _SUPERLATIVE_RE.search(question or "")
    if not m:
        return None, None, None
    word = m.group(1).lower()
    sort = {"heaviest": "weight_desc", "lightest": "weight_asc", "cheapest": "fp_cost_asc"}[word]
    group = _nearest(_SUPERLATIVE_CAT, question, m)
    facets = None
    if group == "Weapons":
        wtype = _nearest(_WEAPON_CLASS_RE, question, m)
        facets = {"weapon_type": wtype} if wtype else None
    return sort, group, facets


def _nearest(patterns, question: str, word: re.Match) -> str | None:
    """The value whose pattern matches nearest after the superlative word ("heaviest armor
    to wear with a greatshield" is armor), else nearest before it ("which greatshield is
    the heaviest"). Ties go to the earlier pattern, the more specific one ("leg armor"
    before "armor", "heavy thrusting sword" before "thrusting sword")."""
    best = None
    for i, (pat, value) in enumerate(patterns):
        for hit in pat.finditer(question):
            if hit.start() >= word.end():
                key = (0, hit.start() - word.end(), i)
            else:
                key = (1, word.start() - hit.end(), i)
            if best is None or key < best[0]:
                best = (key, value)
    return best[1] if best else None


DEFAULT_TOP_K = 8
# Broad questions (enumerations, questlines, lore overviews) need more context than a
# focused lookup. fetch_k=40 in the retriever, so returning more is free candidate-wise.
BROAD_TOP_K = 14
# summary (enumerations) and quest (multi-step guides) genuinely need breadth.
# lore is usually a SINGLE entity — extra chunks just surface generic hub pages
# (e.g. "Hornsent" → the generic "Lore" page outranked the Hornsent page at k=14).
BROAD_INTENTS = {"summary", "quest"}


def _k_for(intent: str | None, k: int) -> int:
    return max(k, BROAD_TOP_K) if intent in BROAD_INTENTS else k


@dataclass
class PipelineResult:
    question: str
    decision: ResolvedDecision
    chunks: list[RetrievedChunk]
    retrieved: bool  # did we hit the retriever at all?
    entity_fallback: bool = False  # did the entity filter fall back?
    notes: list[str] = field(default_factory=list)
    timings: dict = field(default_factory=dict)  # {router_ms, retrieval_ms[, rerank_ms]}
    roster: list[str] = field(default_factory=list)  # enumeration titles (A)
    search_entities: list[str] = field(default_factory=list)  # the entity filter used


# ── M7a: rerank mode ──────────────────────────────────────────────────────────

_FALSE = {"0", "false", "no", "off"}
DM_MODEL = "dmyes"  # the decision model's yes/no question (serving addendum 2026-12-14)
# The backup is asked only with this much of the time limit left: on a laptop its median answer
# took 0.9 s (eval/runs/20261223-2249_m7b_swap), so a shorter wait mostly wastes its tokens.
BACKUP_MIN_LEFT_S = 1.0


@dataclass(frozen=True)
class SearchConfig:
    """How the candidate pool is built and ordered. rerank=False is the boost order. The field
    defaults are the eval's starting point; from_env is serving's (rerank on, the decision
    model, unless RERANK_ENABLED=0)."""

    rerank: bool = False
    pool_n: int = 40  # candidates per source
    unfiltered: bool = True  # add a search without any filter or boost
    graph: bool = False  # add the routed entity's link-graph neighbourhood (eval)
    entity_prior: bool = False  # lift the routed entity's own page by half a score SD
    model: str = "minilm6"  # a core.reranker.RERANK_MODELS key, or DM_MODEL (served)
    timeout_ms: int = 2000  # past this the request gets today's order
    threads: int | None = None  # ONNX intra-op threads (None = runtime default)
    tpm: int = DEFAULT_TPM  # the decision model's estimated tokens per rolling minute
    backup_model: str | None = None  # a second decision model (its own tpm), None = no backup

    @classmethod
    def from_env(cls) -> SearchConfig:
        return cls(
            # On unless switched off (M7a Task 10): RERANK_ENABLED=0 is the kill switch.
            rerank=os.getenv("RERANK_ENABLED", "").strip().lower() not in _FALSE,
            pool_n=int(os.getenv("RERANK_POOL_N") or 40),
            model=os.getenv("RERANK_MODEL") or DM_MODEL,
            timeout_ms=int(os.getenv("RERANK_TIMEOUT_MS") or 2000),
            threads=int(os.getenv("RERANK_THREADS") or 0) or None,
            tpm=int(os.getenv("RERANK_TPM") or DEFAULT_TPM),
            # Unset = the default backup; set but empty = no backup.
            backup_model=os.getenv("RERANK_BACKUP_MODEL", BACKUP_MODEL).strip() or None,
        )


@dataclass
class Candidate:
    chunk: RetrievedChunk
    source: str  # "filtered" | "unfiltered" | "graph"


def order_pool(
    pool: list[Candidate],
    scores: list[float],
    k: int,
    entities: list[str],
    entity_prior: bool,
) -> list[RetrievedChunk]:
    """The pool by reranker score, best first (ties keep pool order), cut to k. With
    the prior, a chunk whose page subject is a routed entity gets +0.5 x the population
    SD of the pool's scores first: one fixed value, scaled to each model's score range."""
    adjusted = list(scores)
    if entity_prior and entities and len(scores) > 1:
        lift = 0.5 * statistics.pstdev(scores)
        wanted = {e.lower() for e in entities}
        for i, cand in enumerate(pool):
            if cand.chunk.subject and cand.chunk.subject.lower() in wanted:
                adjusted[i] += lift
    order = sorted(range(len(pool)), key=lambda i: -adjusted[i])
    return [pool[i].chunk for i in order[:k]]


def fallback_order(pool: list[Candidate], k: int) -> list[RetrievedChunk]:
    """Today's order: the filtered chunks as retrieved (boost order), then the other
    sources' extras by vector score."""
    filtered = [c.chunk for c in pool if c.source == "filtered"]
    extras = sorted((c.chunk for c in pool if c.source != "filtered"), key=lambda c: -c.score)
    return (filtered + extras)[:k]


# Two workers: two visitors at once can both be reranked. A timed-out call keeps its
# worker until the model returns; its result is never read.
_RERANK_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rerank")


@dataclass
class _Plan:
    """Everything retrieve_for decides from the routing before searching."""

    k: int
    common: dict
    embed_query: str
    entities: list[str]
    facet_filter: dict | None
    sort: str | None
    det_group: str | None
    det_facets: dict | None  # a named weapon class: narrows the roster only
    enum_group: str | None
    notes: list[str]


class Pipeline:
    def __init__(
        self,
        router: Router | None = None,
        retriever: Retriever | None = None,
        reranker=None,
        search: SearchConfig | None = None,
        graph=None,
        backup_reranker=None,
    ) -> None:
        # Optional injection points for tests; defaults are the production wiring.
        self._router = router if router is not None else Router()
        self._retriever = retriever if retriever is not None else Retriever()
        self._search = search if search is not None else SearchConfig.from_env()
        self._graph = graph  # has neighbourhood(entities) -> list[url] (eval only)
        self._reranker = reranker
        self._backup = backup_reranker
        self._reranker_failed = False
        if reranker is None and self._search.rerank:
            try:
                self._reranker = self._load_reranker(self._search)
                self._backup = self._load_backup(self._search, self._reranker)
            except Exception:
                log.exception("reranker.load_failed")
                self._reranker_failed = True

    @staticmethod
    def _load_reranker(search: SearchConfig):
        if search.model == DM_MODEL:
            if not _llm.GOOGLE_API_KEY:
                raise RuntimeError("RERANK_MODEL=dmyes needs GOOGLE_API_KEY")
            return DmReranker(_llm.GOOGLE_API_KEY, tpm=search.tpm)
        return OnnxReranker(RERANK_MODELS[search.model], threads=search.threads)

    @staticmethod
    def _load_backup(search: SearchConfig, first) -> DmReranker | None:
        """The second decision model. Never the first one again: that would spend its one
        free limit twice."""
        if search.model != DM_MODEL or not search.backup_model:
            return None
        if search.backup_model == MODEL:
            log.warning("rerank.backup_ignored", extra={"fields": {"model": MODEL}})
            return None
        return DmReranker(
            _llm.GOOGLE_API_KEY, client=first.client, tpm=search.tpm, model=search.backup_model
        )

    def reranker_state(self) -> str:
        """ "off" (rerank mode not configured), "ready", "failed" (didn't load: every
        request gets today's order), "gone" (the decision model answered 404/410 and hasn't
        answered since), "cooling" (skipped for now after a 429, 5xx, timeout or lost
        connection) or "backup" (gone or cooling, and the backup model ranks instead)."""
        if not self._search.rerank:
            return "off"
        if self._reranker is None:
            return "failed"
        state = self._availability(self._reranker)
        if state != "ready" and self._backup and self._availability(self._backup) == "ready":
            return "backup"
        return state

    @staticmethod
    def _availability(reranker) -> str:
        gone = getattr(reranker, "gone", None)
        if callable(gone) and gone():
            return "gone"
        cooling = getattr(reranker, "cooling", None)
        return "cooling" if callable(cooling) and cooling() else "ready"

    def warm_up(self) -> dict[str, int]:
        """Warm the retrieval path before serving (see Retriever.warm_up), and the
        reranker's first call when it serves (for the decision model: one tiny request
        that opens the connection). A failing reranker warm-up only logs. The backup is asked
        once too: it is rarely used, so this is what lists a retired one in /health llm_gone."""
        timings = self._retriever.warm_up()
        if self._backup is not None:
            try:
                self._backup.score("warm up", ["warm up"])
            except Exception:
                log.warning("rerank.backup_warmup_failed", exc_info=True)
        if self.reranker_state() == "ready":
            t0 = time.perf_counter()
            try:
                self._reranker.score("warm up", ["warm up"])
            except Exception:
                log.warning("rerank.warmup_failed", exc_info=True)
                return timings
            timings["rerank_ms"] = int((time.perf_counter() - t0) * 1000)
        return timings

    def run(
        self, question: str, history: str | None = None, k: int = DEFAULT_TOP_K
    ) -> PipelineResult:
        _t0 = time.perf_counter()
        decision = self._router.route(question, history)
        router_ms = int((time.perf_counter() - _t0) * 1000)
        result = self.retrieve_for(question, decision, k=k)
        result.timings["router_ms"] = router_ms
        return result

    def retrieve_for(
        self,
        question: str,
        decision: ResolvedDecision,
        k: int = DEFAULT_TOP_K,
        boost: bool = True,
        search: SearchConfig | None = None,
    ) -> PipelineResult:
        """Everything after routing: filters, fallbacks, boosts, roster.

        `run` calls this with the live decision. The retrieval eval (M5a) replays saved
        decisions through it; `boost=False` keeps every filter and fallback but turns off
        the intent boosts, the diversity penalty and the subject boost (its no-boost arm).
        `search` overrides the pipeline's SearchConfig for this call (the M7a eval).
        """
        search = search if search is not None else self._search
        if not decision.needs_retrieval:
            return self._skipped(question, decision)
        if search.rerank:
            return self._reranked(question, decision, k, boost, search)

        plan = self._plan(question, decision, k, boost)
        timings = {"router_ms": 0, "retrieval_ms": 0}
        _tr = time.perf_counter()
        chunks, entity_fallback = self._filtered(plan)
        timings["retrieval_ms"] = int((time.perf_counter() - _tr) * 1000)
        roster = self._roster(plan, decision)
        return PipelineResult(
            question=question,
            decision=decision,
            chunks=chunks,
            retrieved=True,
            entity_fallback=entity_fallback,
            notes=plan.notes,
            timings=timings,
            roster=roster,
            search_entities=plan.entities,
        )

    def candidates(
        self,
        question: str,
        decision: ResolvedDecision,
        n: int,
        search: SearchConfig,
        boost: bool = True,
    ) -> tuple[list[Candidate], PipelineResult]:
        """The rerank pool: filtered@n exactly as today's search builds it (filters,
        fallbacks, boosts), then unfiltered@n (no filter, no boost), then the graph
        neighbourhood@n when configured; a text seen before is dropped (the filtered
        copy wins). The result carries the roster, notes and fallback flag; no chunks."""
        if not decision.needs_retrieval:
            return [], self._skipped(question, decision)
        plan = self._plan(question, decision, DEFAULT_TOP_K, boost)
        timings = {"router_ms": 0, "retrieval_ms": 0}
        _tr = time.perf_counter()
        filtered, entity_fallback = self._filtered(plan, k=n, fetch_k=n)
        sources = [("filtered", filtered)]
        if search.unfiltered:
            sources.append(
                ("unfiltered", self._retriever.retrieve(plan.embed_query, k=n, fetch_k=n))
            )
        if search.graph and self._graph is not None and plan.entities:
            urls = self._graph.neighbourhood(plan.entities)
            if urls:
                graph_chunks = self._retriever.retrieve(plan.embed_query, k=n, fetch_k=n, urls=urls)
                sources.append(("graph", graph_chunks))
        seen: set[str] = set()
        pool: list[Candidate] = []
        for source, chunks in sources:
            for c in chunks:
                if c.raw_text in seen:
                    continue
                seen.add(c.raw_text)
                pool.append(Candidate(c, source))
        timings["retrieval_ms"] = int((time.perf_counter() - _tr) * 1000)
        result = PipelineResult(
            question=question,
            decision=decision,
            chunks=[],
            retrieved=True,
            entity_fallback=entity_fallback,
            notes=plan.notes,
            timings=timings,
            roster=self._roster(plan, decision),
            search_entities=plan.entities,
        )
        return pool, result

    # ── internals ────────────────────────────────────────────────────────────

    @staticmethod
    def _skipped(question: str, decision: ResolvedDecision) -> PipelineResult:
        # Greetings / chitchat — no retrieval.
        return PipelineResult(
            question,
            decision,
            [],
            retrieved=False,
            notes=["needs_retrieval=False → skipped retrieval"],
            timings={"router_ms": 0, "retrieval_ms": 0},
        )

    def _reranked(self, question, decision, k, boost, search) -> PipelineResult:
        pool, result = self.candidates(question, decision, search.pool_n, search, boost=boost)
        k = _k_for(decision.intent, k)
        if not pool:
            return result
        query = decision.retrieval_query or question
        t0 = time.perf_counter()
        texts = [c.chunk.text for c in pool]
        scores, reason, backup_for = self._score(query, texts, search)
        result.timings["rerank_ms"] = int((time.perf_counter() - t0) * 1000)
        if reason:
            result.notes.append(f"rerank fallback: {reason}")
            log.warning("rerank.fallback", extra={"fields": {"reason": reason}})
            result.chunks = fallback_order(pool, k)
        else:
            ranked_by = self._backup if backup_for else self._reranker
            fields = {
                "model": getattr(ranked_by, "name", type(ranked_by).__name__),
                "backup_for": backup_for,
                "rerank_ms": result.timings["rerank_ms"],
            }
            log.info("rerank.done", extra={"fields": fields})
            if backup_for:
                result.notes.append(f"rerank backup: {backup_for}")
            result.chunks = order_pool(pool, scores, k, result.search_entities, search.entity_prior)
        return result

    def _score(self, query: str, texts: list[str], search: SearchConfig):
        """(scores, reason, backup_for). reason (None = ranked): off | failed | timeout | error |
        bad_scores, or the decision model's own quota | cooling | bad_scores. backup_for: why
        the first model didn't rank, when the backup did. Both share one time limit."""
        if self._reranker is None:
            return None, ("failed" if self._reranker_failed else "off"), None
        deadline = time.perf_counter() + search.timeout_ms / 1000
        scores, reason, exc = self._ask(self._reranker, query, texts, search.timeout_ms / 1000)
        if reason is None or self._backup is None or exc is None or not backup_may_help(exc):
            return scores, reason, None
        left = deadline - time.perf_counter()
        if left < BACKUP_MIN_LEFT_S:
            return None, reason, None
        scores, backup_reason, _ = self._ask(self._backup, query, texts, left)
        if backup_reason:
            return None, f"{reason} (backup: {backup_reason})", None
        return scores, None, reason

    @staticmethod
    def _ask(reranker, query: str, texts: list[str], seconds: float):
        """(scores, None, None) or (None, reason, the error; None after a timeout or bad scores)."""
        future = _RERANK_POOL.submit(reranker.score, query, texts)
        try:
            scores = future.result(timeout=seconds)
        except TimeoutError:
            future.cancel()  # no-op once running; the late result is simply never read
            return None, "timeout", None
        except RerankSkipped as e:
            return None, e.reason, e
        except Exception as e:
            log.exception("rerank.error")
            return None, "error", e
        if len(scores) != len(texts) or not all(math.isfinite(s) for s in scores):
            return None, "bad_scores", None
        return scores, None, None

    def _plan(self, question, decision, k, boost) -> _Plan:
        notes: list[str] = []

        # Broad intents (summary/quest/lore) get more chunks for completeness.
        k = _k_for(decision.intent, k)

        has_intent = decision.intent is not None and boost
        boost_kwargs = dict(
            intent=decision.intent,
            boost_section=has_intent,
            boost_breadcrumb=has_intent,
            boost_chunktype=has_intent,
            diversity_penalty=boost,  # always on when serving, intent or not
        )
        if not boost:
            boost_kwargs["subject_boost"] = False

        # category_hint is a HARD Qdrant filter, and the router's category guess is
        # unreliable — e.g. "Who is Vyke?" → category_hint=lore, but the Vyke NPC page
        # is category 'quest', so an entity+category AND-filter excluded the very page
        # we wanted. When an entity is resolved it's already the precision signal, so
        # DON'T also hard-filter by category (which can only over-constrain). Also drop
        # it for BROAD intents: "which bosses are mandatory" gets category_hint='boss',
        # but the answer lives in the Bosses HUB page's "Mandatory Bosses" section (a
        # different category), so category=boss would exclude the very chunk we need.
        # Keep the category filter only for entity-less, narrow-intent queries.
        use_category = not decision.entity_focus and decision.intent not in BROAD_INTENTS

        # chunk_type_bias is ALSO a HARD filter, and Gemma sometimes mis-sets it — e.g.
        # "Why was Godwyn killed?" got chunk_type_bias='item_desc'. That AND-filtered the
        # Godwyn entity down to ~nothing, the fallback dropped the entity but KEPT
        # chunk_type='item_desc', so retrieval scanned every item description and returned
        # junk ("Skills · Item Description") → the model refused garbage context. Only
        # 'dialogue' is a reliable hard constraint (dialogue chunks are sparse and
        # distinctly wanted for "what does X say"); for body/item_desc the intent boost
        # already handles preference, so don't let a stray bias become a hard filter.
        chunk_type_filter = (
            decision.chunk_type_bias if decision.chunk_type_bias == "dialogue" else None
        )

        # Relational facets: the LLM sometimes emits junk keys (e.g. put
        # 'enumerate_group' INSIDE facets) or a valid key with a garbage value
        # ('weapon_type': 'Dexterity scaling weapons'), which as a HARD filter matches
        # nothing → empty context → "couldn't find anything". Whitelist the keys, then
        # split off the superlative `sort`.
        facets = _clean_facets(decision.facets)
        sort = facets.pop("sort", None) if facets else None
        facet_filter = facets or None

        # Deterministic superlative override — the router intermittently omits the
        # sort/group for "heaviest/lightest/cheapest X" and then improvises a wrong
        # ranking (armor by Robustness, not weight). Fill in from the question text
        # when the LLM didn't, so the pattern is reliable regardless of Gemma.
        det_sort, det_group, det_facets = _detect_superlative(question)
        if det_sort and not sort:
            sort = det_sort
            notes.append(f"superlative detected → sort={det_sort} group={det_group}")

        common = dict(
            k=k,
            category=decision.category_hint if use_category else None,
            chunk_type=chunk_type_filter,
            **boost_kwargs,
        )

        # Use a focused retrieval query when the router stripped context noise
        # (e.g. "I am in X, how do I reach Y?" → embed only "how to reach Y").
        # Falls back to the raw question when retrieval_query is None.
        embed_query = decision.retrieval_query or question

        # enumerate_group is meant to be a CATEGORY ("Katanas"), but the router
        # sometimes echoes the resolved item itself ("how many somber smithing stones"
        # → enumerate_group='Somber Ancient Dragon Smithing Stone' AND entity=[same]).
        # Enumerating a single item's own title yields nothing useful and — worse —
        # would drop the entity below → broad search → messy walkthrough chunks. When
        # enumerate_group just names the resolved entity, it's a lookup, not a roster.
        enum_group = decision.enumerate_group
        if (
            enum_group
            and decision.entity_focus
            and any(enum_group.strip().lower() == e.strip().lower() for e in decision.entity_focus)
        ):
            enum_group = None
            notes.append("enumerate_group == entity → treated as lookup, not enumeration")

        # Drop the entity filter ONLY for real enumeration (where a mis-resolved
        # CATEGORY entity like "katanas"→"Katar" would wrongly narrow). For a facet
        # query with a SPECIFIC resolved entity ("stats of the Moonveil" + a spurious
        # weapon_type facet), keep the entity — a named entity beats a hallucinated facet.
        entities = [] if enum_group else list(decision.entity_focus)

        # "I am in X, how do I reach Y?" — the router often resolves the ORIGIN (X)
        # as the entity and hard-filters retrieval to it, burying the destination Y.
        # The rewritten query frames X as an origin ("… from X"), so drop any entity
        # that appears only as a "from <entity>" origin — let the query drive to Y.
        rq_low = (decision.retrieval_query or "").lower()
        if entities and "from " in rq_low:
            kept = [
                e
                for e in entities
                if f"from {e.lower()}" not in rq_low and f"from the {e.lower()}" not in rq_low
            ]
            if kept != entities:
                notes.append(f"dropped origin entity from filter (was {entities}, now {kept})")
                entities = kept

        return _Plan(
            k=k,
            common=common,
            embed_query=embed_query,
            entities=entities,
            facet_filter=facet_filter,
            sort=sort,
            det_group=det_group,
            det_facets=det_facets,
            enum_group=enum_group,
            notes=notes,
        )

    def _filtered(self, plan: _Plan, **overrides) -> tuple[list[RetrievedChunk], bool]:
        """Today's search (filters, graceful fallbacks, boosts). `overrides` replace
        k / add fetch_k for the rerank pool."""
        common = {**plan.common, **overrides}
        entities, facet_filter, embed_query, notes = (
            plan.entities,
            plan.facet_filter,
            plan.embed_query,
            plan.notes,
        )
        # ── Retrieval with graceful fallback ─────────────────────────────────
        entity_fallback = False
        if entities:
            # A specific named entity IS the precision signal — retrieve its own
            # chunks and do NOT also hard-filter by facet. A stray facet ('how many
            # somber stones in the DLC' → dlc=True) would exclude the entity's own
            # page (the smithing-stone item's DLC-locations chunk isn't dlc-tagged)
            # and surface tangential DLC walkthroughs instead. The facet still drives
            # the ROSTER below; here the entity wins.
            chunks = self._retriever.retrieve(embed_query, entities=entities, **common)
            if not chunks:
                entity_fallback = True
                notes.append(f"entity filter {entities} empty → no-entity search")
                chunks = self._retriever.retrieve(embed_query, facets=facet_filter, **common)
        else:
            chunks = self._retriever.retrieve(embed_query, facets=facet_filter, **common)
            # A facet that matched nothing (bad LLM value) shouldn't leave the answer
            # context-less — the roster is authoritative for the LIST anyway.
            if not chunks and facet_filter:
                notes.append(f"facet {facet_filter} empty → no-facet search")
                chunks = self._retriever.retrieve(embed_query, **common)

        return chunks, entity_fallback

    def _roster(self, plan: _Plan, decision) -> list[str]:
        sort, det_group, enum_group = plan.sort, plan.det_group, plan.enum_group
        facet_filter, notes = plan.facet_filter, plan.notes
        if sort and plan.det_facets:  # a named weapon class; the router's weapon_type wins
            facet_filter = {**plan.det_facets, **(facet_filter or {})}
        # Enumeration / relational / superlative: build a precise roster from
        # metadata (the vector chunks above still provide descriptions). Empty →
        # ignore and fall back to the normal answer.
        roster: list[str] = []
        # The deterministic detector's category ('Armor', 'Weapons', 'Sorceries')
        # maps to a REAL breadcrumb; the router's free-text enumerate_group is often
        # bogus ('Armor Sets', 'Dexterity scaling weapons') and matches nothing. So
        # for a superlative, trust the detector; otherwise use enumerate_group.
        group = det_group or enum_group
        if sort:
            # Superlative: "heaviest armor" → sort='weight_desc'. Rank by the facet.
            facet_name, direction = sort.rsplit("_", 1)
            ranked = self._retriever.top_by_facet(
                facet_name,
                group=group,
                category=None if group else decision.category_hint,
                facets=facet_filter,
                desc=(direction != "asc"),
            )
            if not ranked and group:  # bad/absent group → rank across the category
                ranked = self._retriever.top_by_facet(
                    facet_name,
                    group=None,
                    category=decision.category_hint,
                    facets=facet_filter,
                    desc=(direction != "asc"),
                )
                if ranked:
                    notes.append(f"top_by_facet group={group} empty → category-wide")
            roster = [f"{t} ({v})" for t, v in ranked]
            if roster:
                notes.append(f"top_by_facet {sort} (group={group}) → {len(roster)}")
        elif group or (facet_filter and not decision.entity_focus):
            # A facet-only roster makes sense for a category question ("dexterity
            # weapons"), but NOT when a specific item is the focus — there, the facet
            # (e.g. dlc=True) would enumerate every DLC item as noise. Entity wins.
            roster = self._retriever.enumerate_titles(
                group, category=decision.category_hint, facets=facet_filter
            )
            if not roster:  # category_hint may over-constrain — retry without it
                roster = self._retriever.enumerate_titles(group, facets=facet_filter)
            if roster:
                notes.append(
                    f"enumerate group={group} facets={facet_filter} → {len(roster)} titles"
                )

        return roster


# ── CLI test harness ──────────────────────────────────────────────────────────

_SAMPLES = [
    "how do I beat Melania",
    "what does Radahn drop",
    "where can I find the meteorite staff",
    "what does Alexander say when you meet him",
    "tell me the story of Queen Marika",
    "hello there",
]


def _format(res: PipelineResult) -> str:
    d = res.decision
    lines = [
        f"Q: {res.question}",
        f"  routed: entities={d.entity_focus} intent={d.intent} "
        f"chunk_type={d.chunk_type_bias} category={d.category_hint} "
        f"tone={d.tone} needs_image={d.needs_image}",
        f"  raw_mentions={d.raw_mentions} used_call2={d.used_call2}",
    ]
    if res.notes:
        for n in res.notes:
            lines.append(f"  note: {n}")
    if not res.retrieved:
        lines.append("  (no retrieval)")
        lines.append("")
        return "\n".join(lines)
    lines.append(f"  fallback={res.entity_fallback}  chunks={len(res.chunks)}")
    for i, c in enumerate(res.chunks, 1):
        bs = f" final={c.final_score:.3f}" if c.boost else ""
        lines.append(
            f"    {i}. vec={c.score:.3f}{bs}  [{c.chunk_type}]  {c.title} · {c.section_heading}"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description="Test the router→retriever pipeline")
    p.add_argument("question", nargs="*", help="Question (omit for sample set)")
    p.add_argument("-k", type=int, default=DEFAULT_TOP_K)
    p.add_argument("--out", default="pipeline_output.txt")
    args = p.parse_args()

    from rich.console import Console

    console = Console()
    console.print("[dim]Loading pipeline (router + retriever)…[/dim]")
    pipe = Pipeline()

    questions = [" ".join(args.question)] if args.question else _SAMPLES
    blocks = []
    for q in questions:
        res = pipe.run(q, k=args.k)
        blocks.append(_format(res))
        fb = " [yellow](fallback)[/yellow]" if res.entity_fallback else ""
        console.print(f"[green]✓[/green] {q}  [dim]chunks={len(res.chunks)}[/dim]{fb}")

    with open(args.out, "w", encoding="utf-8") as f:
        f.write("Router → Retriever pipeline\n" + "=" * 70 + "\n\n" + "\n".join(blocks))
    console.print(f"\n[green]Wrote {len(questions)} results → {args.out}[/green]")


if __name__ == "__main__":
    main()
