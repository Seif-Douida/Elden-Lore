"""Evaluation metrics (eval/metrics.py): pure functions over saved run records."""

import pytest

from eval.metrics import first_relevant_rank, page_relevant, percentile, summarize


def test_percentile_nearest_rank():
    values = list(range(1, 11))
    assert percentile(values, 50) == 5
    assert percentile(values, 95) == 10
    assert percentile([7], 95) == 7
    assert percentile([], 50) is None


@pytest.mark.parametrize(
    "title, expected, relevant",
    [
        ("Margit, The Fell Omen", "Margit the Fell Omen", True),  # case + comma
        ("Nokron, Eternal City", "Nokron, the Eternal City", False),
        ("Nokron", "Nokron, the Eternal City", True),  # page title inside the expected name
        ("Starscourge Radahn", "Starscourge Radahn", True),
        ("Radahn", "Starscourge Radahn", True),
        ("Messmer", "Messmer the Impaler", True),
        ("Messmer Soldier", "Messmer the Impaler", False),
        ("Bosses", "Margit the Fell Omen", False),
        ("Fia", "Fia", True),
        ("Fia's Set", "Fia", True),  # interim rule: expected name inside the title counts
        ("Lore", "Queen Marika", False),
        ("Rot", "Malenia Blade of Miquella", False),  # too short to count as contained
    ],
)
def test_page_relevant(title, expected, relevant):
    assert page_relevant(title, expected) is relevant


def _rec(qid, ok=True, titles=(), intent=None, focus=(), stage=None, model="m", **timings):
    rec = {
        "id": qid,
        "ok": ok,
        "model": model if ok else None,
        "decision": {"intent": intent, "entity_focus": list(focus), "used_call2": False}
        if stage != "pipeline"
        else None,
        "retrieved": [{"rank": i + 1, "title": t} for i, t in enumerate(titles)],
        "timings": {
            "router_ms": timings.get("router", 1000),
            "retrieval_ms": timings.get("retrieval", 100),
            "gen_ttft_ms": timings.get("ttft", 500),
            "first_word_ms": timings.get("first", 1600),
            "total_ms": timings.get("total", 3000),
        },
        "error": {"stage": stage, "type": "ServerError"} if stage else None,
    }
    return rec


QUESTIONS = [
    {"id": "a", "expected_intent": "drops", "expected_entity": "Starscourge Radahn"},
    {"id": "b", "expected_intent": "strategy", "expected_entity": "Margit the Fell Omen"},
    {"id": "c", "expected_intent": "lore", "expected_entity": "Queen Marika"},
    {"id": "d", "expected_intent": "", "expected_entity": ""},
]


def test_summarize_counts_failures_against_the_system():
    records = [
        _rec(
            "a",
            titles=["Starscourge Radahn", "Bosses"],
            intent="drops",
            focus=["Starscourge Radahn"],
            first=1000,
        ),
        _rec(
            "b",
            titles=["Bosses", "Walkthrough", "Margit, The Fell Omen"],
            intent="lore",
            focus=["Margit, the Fell Omen"],
            first=2000,
        ),
        _rec("c", ok=False, stage="pipeline"),
        _rec("d", titles=[], intent=None, first=3000),
    ]
    s = summarize(records, QUESTIONS)

    assert s["n"] == 4
    assert s["answered"] == 3
    assert s["answer_rate"] == pytest.approx(0.75)
    assert s["errors"] == {"pipeline": 1}

    # latency over answered questions only
    assert s["latency_ms"]["first_word"] == {"p50": 2000, "p95": 3000, "n": 3}

    # router: a failed question counts as wrong (end to end); when_routed excludes it
    assert s["router"]["intent_acc"] == {"value": pytest.approx(1 / 3), "n": 3}
    assert s["router"]["entity_acc"] == {"value": pytest.approx(2 / 3), "n": 3}
    assert s["router"]["when_routed"]["intent_acc"] == {"value": pytest.approx(1 / 2), "n": 2}

    # retrieval (page level): ranks 1, 3, miss → over 3 questions with an expected page
    r = s["retrieval_page"]
    assert r["n"] == 3
    assert r["hit@1"] == pytest.approx(1 / 3)
    assert r["hit@5"] == pytest.approx(2 / 3)
    assert r["mrr@8"] == pytest.approx((1 + 1 / 3) / 3)
    assert r["when_routed"]["n"] == 2
    assert r["when_routed"]["hit@5"] == pytest.approx(1.0)

    assert s["models"] == {"m": 3}


def test_summarize_counts_the_models_used_and_fallbacks():
    def llm(call1, call2, failures):
        return {
            "call1": call1,
            "call1_failures": failures,
            "call2": call2,
            "gen": "fl",
            "gen_failures": [],
        }

    records = [
        {**_rec("a"), "llm": llm("fl", "decision", [{"tier": "gemma"}])},
        {**_rec("b"), "llm": llm("fl", None, [])},
        _rec("c"),  # runs recorded before M3c have no llm block
    ]
    s = summarize(records, QUESTIONS)
    assert s["llm"] == {
        "n": 2,
        "call1": {"fl": 2},
        "call2": {"decision": 1},
        "gen": {"fl": 2},
        "fallback_rate": 0.5,
    }


def test_first_relevant_rank_ignores_ranks_beyond_k():
    rec = _rec("x", titles=["a"] * 8 + ["Starscourge Radahn"])
    assert first_relevant_rank(rec, "Starscourge Radahn", k=8) is None
    assert first_relevant_rank(rec, "Starscourge Radahn", k=14) == 9
