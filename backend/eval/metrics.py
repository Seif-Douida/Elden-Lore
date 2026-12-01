"""
backend/eval/metrics.py

Metrics over saved run records (eval/runs/<run>/records.jsonl). Pure functions, so any
past run can be re-scored later, e.g. once section-level relevance labels exist (M5).

Conventions:
- End to end: a question the system failed on counts AGAINST it (wrong intent, retrieval
  miss). `when_routed` variants only count questions whose routing succeeded.
- Latency percentiles use the nearest-rank method, over answered questions only.
- Retrieval relevance is INTERIM and page level: a retrieved chunk is relevant when its page
  title and the question's expected entity name each other (whole words; see
  `page_relevant`). Section-level graded labels replace it in M5.
"""

from __future__ import annotations

import math
import re
from collections import Counter

RETRIEVAL_K = 8


def _norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("‘", "'")
    s = re.sub(r"[,.]", " ", s)
    return " ".join(s.split())


def _contains_words(haystack: str, needle: str) -> bool:
    """`needle` appears in `haystack` as whole words (apostrophes count as boundaries)."""
    if not needle:
        return False
    return re.search(rf"(?<![\w]){re.escape(needle)}(?![\w])", haystack) is not None


def page_relevant(title: str, expected: str) -> bool:
    """Interim page-level relevance: the expected name is in the title, or the (≥ 4 char)
    title is in the expected name — 'Radahn' for 'Starscourge Radahn'."""
    t, e = _norm(title), _norm(expected)
    if not t or not e:
        return False
    return _contains_words(t, e) or (len(t) >= 4 and _contains_words(e, t))


def entity_match(focus: list[str], expected: str) -> bool:
    e = _norm(expected)
    return any(_contains_words(_norm(f), e) or _contains_words(e, _norm(f)) for f in focus if f)


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile; None for no values."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


def first_relevant_rank(record: dict, expected: str, k: int = RETRIEVAL_K) -> int | None:
    for chunk in record.get("retrieved") or []:
        if chunk["rank"] > k:
            break
        if page_relevant(chunk.get("title", ""), expected):
            return chunk["rank"]
    return None


def _rate(hits: int, n: int) -> float | None:
    return hits / n if n else None


def _acc(pairs: list[tuple[dict, dict]], label: str, correct) -> dict:
    scored = [(r, q) for r, q in pairs if q.get(label)]
    hits = sum(1 for r, q in scored if r.get("decision") and correct(r["decision"], q[label]))
    return {"value": _rate(hits, len(scored)), "n": len(scored)}


def _retrieval(pairs: list[tuple[dict, dict]], k: int) -> dict:
    scored = [(r, q) for r, q in pairs if q.get("expected_entity")]
    ranks = [first_relevant_rank(r, q["expected_entity"], k) for r, q in scored]
    n = len(ranks)
    return {
        "n": n,
        "hit@1": _rate(sum(1 for x in ranks if x == 1), n),
        "hit@5": _rate(sum(1 for x in ranks if x is not None and x <= 5), n),
        f"hit@{k}": _rate(sum(1 for x in ranks if x is not None), n),
        f"mrr@{k}": (sum(1 / x for x in ranks if x is not None) / n) if n else None,
    }


def summarize(records: list[dict], questions: list[dict], k: int = RETRIEVAL_K) -> dict:
    by_id = {q["id"]: q for q in questions}
    pairs = [(r, by_id[r["id"]]) for r in records if r["id"] in by_id]
    routed = [(r, q) for r, q in pairs if r.get("decision")]
    answered = [r for r in records if r.get("ok")]

    latency = {}
    for name, key in (
        ("first_word", "first_word_ms"),
        ("total", "total_ms"),
        ("router", "router_ms"),
        ("retrieval", "retrieval_ms"),
        ("gen_ttft", "gen_ttft_ms"),
    ):
        values = [r["timings"][key] for r in answered if r["timings"].get(key) is not None]
        latency[name] = {
            "p50": percentile(values, 50),
            "p95": percentile(values, 95),
            "n": len(values),
        }

    def intent_ok(d, exp):
        return d.get("intent") == exp

    def entity_ok(d, exp):
        return entity_match(d.get("entity_focus") or [], exp)

    used_call2 = [r for r, _ in routed if r["decision"].get("used_call2")]
    traced = [r["llm"] for r in records if r.get("llm")]  # runs recorded since M3c
    return {
        "n": len(records),
        "answered": len(answered),
        "answer_rate": _rate(len(answered), len(records)),
        "errors": dict(Counter(r["error"]["stage"] for r in records if r.get("error"))),
        "latency_ms": latency,
        "router": {
            "intent_acc": _acc(pairs, "expected_intent", intent_ok),
            "entity_acc": _acc(pairs, "expected_entity", entity_ok),
            "call2_rate": _rate(len(used_call2), len(routed)),
            "when_routed": {
                "intent_acc": _acc(routed, "expected_intent", intent_ok),
                "entity_acc": _acc(routed, "expected_entity", entity_ok),
            },
        },
        "retrieval_page": {**_retrieval(pairs, k), "when_routed": _retrieval(routed, k)},
        "models": dict(Counter(r["model"] for r in answered if r.get("model"))),
        "llm": {
            "n": len(traced),
            "call1": dict(Counter(t["call1"] for t in traced if t.get("call1"))),
            "call2": dict(Counter(t["call2"] for t in traced if t.get("call2"))),
            "gen": dict(Counter(t["gen"] for t in traced if t.get("gen"))),
            "fallback_rate": _rate(
                sum(1 for t in traced if t.get("call1_failures") or t.get("gen_failures")),
                len(traced),
            ),
        },
    }
