"""Saved routing (eval/routing.py): record, replay, oracle, router-layer accuracy."""

import json
from dataclasses import asdict

from eval.routing import (
    decision_from_dict,
    entity_match,
    oracle,
    read_records,
    record_routing,
    router_layer,
)
from tests.helpers import FakeRouter, make_decision


def gold(**over):
    g = {"needs_retrieval": True, "entity_focus": [], "intent": "lore", "enumerate_group": None}
    g.update(over)
    return g


def question(id, history=None, **gold_over):
    q = {"id": id, "question": f"q {id}", "kind": "passage", "gold": gold(**gold_over)}
    if history:
        q["history"] = history
    return q


def test_a_saved_decision_round_trips():
    d = make_decision(entity_focus=["Malenia"], intent="drops", facets={"dlc": True})
    assert decision_from_dict(json.loads(json.dumps(asdict(d)))) == d


def test_missing_diagnostic_fields_get_defaults():
    d = decision_from_dict({"needs_retrieval": True, "entity_focus": ["X"], "intent": "lore"})
    assert d.raw_mentions == [] and d.resolution_debug == {} and d.used_call2 is False
    assert d.tone == "scholar"


def test_oracle_swaps_the_four_gold_fields_and_keeps_the_rest():
    actual = make_decision(
        needs_retrieval=False,
        entity_focus=["Malenia"],
        intent="lore",
        retrieval_query="malenia drops",
        facets={"dlc": False},
        category_hint="boss",
        chunk_type_bias="dialogue",
    )
    g = gold(entity_focus=["Malenia Blade of Miquella"], intent="drops", enumerate_group=None)
    o = oracle(actual, g)
    assert (o.needs_retrieval, o.entity_focus, o.intent) == (
        True,
        ["Malenia Blade of Miquella"],
        "drops",
    )
    assert (o.retrieval_query, o.facets, o.category_hint, o.chunk_type_bias) == (
        "malenia drops",
        {"dlc": False},
        "boss",
        "dialogue",
    )
    assert actual.entity_focus == ["Malenia"]  # the saved decision is not mutated


def test_oracle_without_a_saved_decision_starts_from_defaults():
    o = oracle(None, gold(entity_focus=["Fia"], intent="quest"))
    assert o.entity_focus == ["Fia"] and o.intent == "quest" and o.retrieval_query is None


def test_entity_match_is_whole_word_and_needs_both_sides_covered():
    assert entity_match(["Malenia"], ["Malenia Blade of Miquella"])
    assert entity_match(["Margit the Fell Omen"], ["Margit, The Fell Omen"])
    assert entity_match(["White Mask Varré"], ["White Mask Varre"])  # accents
    assert not entity_match(["Radagon"], ["Radagon's Soreseal"])
    assert not entity_match(["Crucible Knight"], ["Crucible Knight", "Stormveil Castle"])
    assert not entity_match(["Melina", "Two Fingers"], ["Melina"])  # an extra entity
    assert entity_match([], [])
    assert not entity_match(["Raya Lucaria Academy"], [])  # context noise taken as target


def test_record_routing_saves_one_line_per_question_and_repeat(tmp_path):
    router = FakeRouter(make_decision(entity_focus=["Ranni"], intent="quest"))
    out = tmp_path / "decisions.jsonl"
    qs = [question("a"), question("b", history="User: x\nAssistant: y")]
    n = record_routing(qs, router, out, repeats=2, pace_s=0)
    assert n == 4
    rows = read_records(out)
    assert [(r["qid"], r["repeat"]) for r in rows] == [("a", 1), ("a", 2), ("b", 1), ("b", 2)]
    assert rows[0]["decision"]["entity_focus"] == ["Ranni"] and rows[0]["error"] is None
    assert router.calls[2] == ("q b", "User: x\nAssistant: y")


def test_record_routing_resumes_and_records_errors(tmp_path):
    out = tmp_path / "decisions.jsonl"
    record_routing([question("a")], FakeRouter(make_decision()), out, repeats=1, pace_s=0)

    class Boom:
        calls = 0

        def route(self, q, history=None):
            Boom.calls += 1
            raise RuntimeError("quota")

    n = record_routing([question("a"), question("b")], Boom(), out, repeats=1, pace_s=0)
    assert n == 1 and Boom.calls == 1  # "a" was already recorded
    rows = read_records(out)
    assert rows[-1]["qid"] == "b" and rows[-1]["decision"] is None
    assert "RuntimeError" in rows[-1]["error"]


def test_record_routing_paces_calls(tmp_path):
    slept: list[float] = []
    ticks = iter([0.0, 0.5, 0.5, 1.0])
    record_routing(
        [question("a"), question("b")],
        FakeRouter(make_decision()),
        tmp_path / "d.jsonl",
        pace_s=4.0,
        sleep=slept.append,
        clock=lambda: next(ticks),
    )
    assert slept == [3.5]


def test_router_layer_accuracy_and_flip_rate():
    qs = [
        question("a", entity_focus=["Malenia Blade of Miquella"], intent="drops"),
        question("b", intent="lore"),
        {
            "id": "c",
            "question": "hi",
            "kind": "no_retrieval",
            "gold": gold(needs_retrieval=False, intent=None),
        },
    ]

    def rec(qid, repeat, **d):
        return {"qid": qid, "repeat": repeat, "decision": asdict(make_decision(**d)), "error": None}

    records = [
        rec("a", 1, entity_focus=["Malenia"], intent="drops"),
        rec("a", 2, entity_focus=["Malenia"], intent="strategy"),
        rec("b", 1, intent="quest"),
        rec("b", 2, intent="quest"),
        rec("c", 1, needs_retrieval=False),
        {"qid": "c", "repeat": 2, "decision": None, "error": "RuntimeError: quota"},
    ]
    layer = router_layer(records, qs)
    r1 = layer["repeat_1"]
    assert r1["needs_retrieval_acc"] == 1.0
    assert r1["intent_acc"] == 0.5  # a right, b wrong; c has no gold intent
    assert r1["entity_acc"] == 1.0  # a and b (no entities on either side)
    assert r1["errors"] == 0
    assert layer["repeat_2"]["errors"] == 1
    assert layer["flip_rate"] == 2 / 3  # a flips intent; c flips to an error; b is stable


class Flaky:
    """Fails the first `fail` calls with `error`, then routes."""

    def __init__(self, fail: int, error: str = "AllTiersFailed: 503 unavailable"):
        self.fail, self.error, self.calls = fail, error, 0

    def route(self, q, history=None):
        self.calls += 1
        if self.calls <= self.fail:
            raise RuntimeError(self.error)
        return make_decision(intent="lore")


def test_a_failed_call_is_retried_after_a_wait(tmp_path):
    slept: list[float] = []
    out = tmp_path / "d.jsonl"
    n = record_routing(
        [question("a")], Flaky(1), out, pace_s=0, retries=2, retry_wait_s=65, sleep=slept.append
    )
    rows = read_records(out)
    assert n == 1 and len(rows) == 1  # one line per question, the final outcome
    assert rows[0]["decision"]["intent"] == "lore" and rows[0]["error"] is None
    assert rows[0]["attempts"] == 2 and "503" in rows[0]["retry_errors"][0]
    assert slept == [65]


def test_retries_run_out_and_the_last_error_is_recorded(tmp_path):
    router = Flaky(9)
    out = tmp_path / "d.jsonl"
    record_routing([question("a")], router, out, pace_s=0, retries=2, sleep=lambda s: None)
    row = read_records(out)[0]
    assert router.calls == 3 and row["decision"] is None and row["attempts"] == 3
    assert len(row["retry_errors"]) == 2 and "503" in row["error"]


def test_a_spent_daily_quota_is_not_retried(tmp_path):
    router = Flaky(9, error="AllTiersFailed: (gemini-3.5-flash-lite:quota_day)")
    slept: list[float] = []
    out = tmp_path / "d.jsonl"
    record_routing([question("a")], router, out, pace_s=0, retries=3, sleep=slept.append)
    assert router.calls == 1 and slept == []


def test_router_settings_are_read_from_core_llm(monkeypatch):
    import core.llm as llm
    from eval.routing import router_settings

    monkeypatch.setattr(llm, "ROUTER_TIER_ORDER", ["gemini-3.5-flash-lite"])
    monkeypatch.setattr(llm, "ROUTER_DEADLINE_S", 20.0)
    assert router_settings() == {"tier_order": ["gemini-3.5-flash-lite"], "deadline_s": 20.0}


# ── v6: the holdout is routed with the shipping gazetteer ────────────────────


def test_build_router_resolves_with_the_given_gazetteer(monkeypatch, tmp_path):
    import core.entity_resolver
    import core.router
    from eval import routing

    seen = {}

    class FakeResolver:
        def __init__(self, path):
            seen["path"] = path

    class FakeRouter:
        def __init__(self, resolver=None):
            seen["resolver"] = resolver

    monkeypatch.setattr(core.entity_resolver, "EntityResolver", FakeResolver)
    monkeypatch.setattr(core.router, "Router", FakeRouter)
    gaz = tmp_path / "gazetteer.json"
    routing.build_router(gaz)
    assert seen["path"] == gaz and isinstance(seen["resolver"], FakeResolver)
    routing.build_router(None)
    assert seen["path"] == core.entity_resolver.GAZETTEER_FILE


def test_routing_manifest_records_the_gazetteer_and_its_hash(tmp_path):
    from eval.routing import routing_manifest
    from eval.sections import committed_sha256

    gaz = tmp_path / "gazetteer.json"
    gaz.write_bytes(b'{"names": {}}\r\n')
    qset = tmp_path / "holdout1.json"
    qset.write_text("{}", encoding="utf-8")
    m = routing_manifest(
        {"name": "holdout1"},
        qset,
        n=40,
        pace_s=5.0,
        router={"tier_order": ["m"], "deadline_s": 2.5, "retries": 0, "retry_wait_s": 65.0},
        note=None,
        system={"git": {}},
        gazetteer=gaz,
    )
    assert m["gazetteer"] == {"path": "gazetteer.json", "sha256": committed_sha256(gaz)}
    assert m["question_set"]["path"] == "holdout1.json"  # outside the repo: the name only
    assert m["question_set"]["n"] == 40 and m["router"]["deadline_s"] == 2.5
