"""deploy/bench/dm_bench.py: the VM check of the decision-model reranker (serving addendum).

The check runs on the VM inside the API image (the maintainer runs it). These tests pin its
pure parts on fakes: which questions it takes, how it waits for the budget instead of
skipping, what each row records (never passage text) and the read-out.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from core.decisions import DecisionError
from core.dm_reranker import RerankSkipped
from tests.helpers import make_chunk, make_decision

_PATH = Path(__file__).resolve().parents[2] / "deploy" / "bench" / "dm_bench.py"
_spec = importlib.util.spec_from_file_location("dm_bench", _PATH)
bench = importlib.util.module_from_spec(_spec)
sys.modules["dm_bench"] = bench
_spec.loader.exec_module(bench)


def q(qid, split="dev", kind="passage"):
    return {"id": qid, "question": f"question {qid}", "split": split, "kind": kind}


def rec(qid, decision=None, repeat=1):
    d = decision if decision is not None else {"needs_retrieval": True}
    return {"qid": qid, "repeat": repeat, "decision": d}


def test_pick_takes_dev_retrieval_questions_with_saved_routing_in_set_order():
    questions = [q("a"), q("b", split="test"), q("c", kind="no_retrieval"), q("d"), q("e"), q("f")]
    records = [
        rec("a"),
        rec("d", repeat=2),  # only repeat 1 counts
        rec("e", decision={}),  # routing failed: no decision
        rec("f", decision={"needs_retrieval": False}),
        rec("f", repeat=2),
    ]
    records[0]["decision"] = {"needs_retrieval": True}
    picked = bench.pick(questions, records, n=10)
    assert [p[0]["id"] for p in picked] == ["a"]
    assert bench.pick(questions + [q("g")], records + [rec("g")], n=1)[0][0]["id"] == "a"


def test_percentiles_and_miss_shares():
    ms = [100, 900, 1200, 1600, 2100, 2500, 3500, 400, 500, 600]
    p = bench.percentiles(ms)
    assert p == {"p50": 900, "p90": 2500, "p95": 3500, "max": 3500, "n": 10}
    assert bench.over_shares(ms) == {"1000": 0.5, "1500": 0.4, "2000": 0.3, "3000": 0.1}
    assert bench.percentiles([]) == {"n": 0}


class FakePipe:
    def __init__(self, n=3):
        self.calls = []
        self.n = n

    def candidates(self, question, decision, n, search):
        from core.pipeline import Candidate

        self.calls.append((question, n, search.unfiltered))
        pool = [
            Candidate(make_chunk(f"T{i}", raw_text=f"secret passage {i}"), "filtered")
            for i in range(self.n)
        ]
        return pool, None


class FakeReranker:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def score(self, query, texts):
        self.calls.append(query)
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


class Clock:
    def __init__(self):
        self.now = 0.0
        self.slept = 0.0

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.slept += s
        self.now += s


def items(*qids):
    return [(q(x), make_decision(retrieval_query=f"rq {x}", needs_retrieval=True)) for x in qids]


def test_run_waits_for_the_budget_and_records_rows_without_text():
    clock = Clock()
    rr = FakeReranker([RerankSkipped("quota"), RerankSkipped("quota"), [0.9, -1.0, 0.1]])
    rows = bench.run(items("a"), FakePipe(), rr, clock=clock, sleep=clock.sleep)
    assert clock.slept == 2 * bench.WAIT_S and rr.calls == ["rq a"] * 3
    (row,) = rows
    assert row["qid"] == "a" and row["status"] == "ok" and row["passages"] == 3
    assert row["missing"] == 1 and row["tokens"] > 0
    assert "pool_ms" in row and "dm_ms" in row
    assert "secret" not in json.dumps(rows)


def test_run_uses_the_combined_40_pool():
    pipe = FakePipe()
    bench.run(items("a"), pipe, FakeReranker([[0.5] * 3]), clock=Clock(), sleep=lambda s: None)
    assert pipe.calls == [("question a", 40, True)]


def test_run_records_errors_and_goes_on():
    rr = FakeReranker([DecisionError(503, "unavailable"), TimeoutError("slow"), [0.5] * 3])
    rows = bench.run(items("a", "b", "c"), FakePipe(), rr, clock=Clock(), sleep=lambda s: None)
    assert [r["status"] for r in rows] == ["http_503", "TimeoutError", "ok"]


def test_run_stops_when_cooling_outlasts_the_wait():
    clock = Clock()
    rr = FakeReranker([RerankSkipped("cooling")] * 1000)
    rows = bench.run(items("a", "b"), FakePipe(), rr, clock=clock, sleep=clock.sleep)
    assert rows == [{"qid": "a", "status": "stopped_cooling"}]
    assert clock.slept <= bench.MAX_WAIT_S + bench.WAIT_S


def test_summary_counts_statuses_and_misses_over_sent_requests():
    rows = [
        {"status": "ok", "dm_ms": 500, "pool_ms": 100, "tokens": 12000, "passages": 40},
        {"status": "ok", "dm_ms": 2500, "pool_ms": 120, "tokens": 15000, "passages": 45},
        {"status": "http_503", "dm_ms": 300, "pool_ms": 90, "tokens": 9000, "passages": 30},
    ]
    s = bench.summarise(rows)
    assert s["statuses"] == {"ok": 2, "http_503": 1}
    assert s["over_ms"]["2000"] == pytest.approx(1 / 3)
    assert s["dm_ms"]["max"] == 2500 and s["pool_ms"]["n"] == 3
    assert s["rule"] == {"limit_ms": 2000, "max_share": 0.2, "stop": True}
