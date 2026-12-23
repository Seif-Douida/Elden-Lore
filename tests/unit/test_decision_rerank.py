"""eval/decision_rerank.py: the decision model as a reranker (M7a addendum, a `dev` probe).
No network: httpx.MockTransport plays the API (answer shapes captured live, 2026-12-14)."""

from __future__ import annotations

import json

import httpx
import pytest

from eval.decision_rerank import (
    DecisionReranker,
    TokenPacer,
    arm_name,
    ask_order,
    build_request,
    merge_row,
    parse_answers,
    rank_scores,
    score_key,
    split_parts,
)


def noul(p):
    return {"type": "noul", "noul": p, "confidence": max(p, 1 - p)}


def score(s):
    return {"type": "score", "score": s, "confidence": 0.9, "probabilities": {}, "legend": {}}


def test_request_labels_each_passage_and_asks_one_question_per_passage_and_kind():
    body = build_request("what does radahn drop", ["drops text", "lore text"], ("yes", "score"))
    text = body["input"][0]["text"]
    assert text.startswith("Question: what does radahn drop")
    assert "[P1] drops text" in text and "[P2] lore text" in text
    assert body["model"] == "gemini-decision-1"
    assert set(body["questions"]) == {"yes1", "yes2", "score1", "score2"}
    assert body["questions"]["yes2"]["type"] == "noul"
    assert "[P2]" in body["questions"]["yes2"]["instructions"]
    assert body["questions"]["score1"]["type"] == "score"
    assert body["questions"]["score1"]["criteria"] == [
        "does not help",
        "related or partly answers",
        "directly answers",
    ]


def test_request_keeps_global_passage_labels_for_a_later_part():
    body = build_request("q", ["c", "d"], ("yes",), first=3)
    assert "[P3] c" in body["input"][0]["text"] and "[P4] d" in body["input"][0]["text"]
    assert set(body["questions"]) == {"yes3", "yes4"}


def test_parse_reads_noul_and_score_and_leaves_missing_as_none():
    resp = {"answers": {"yes1": noul(0.99), "score1": score(1.7), "score2": {"type": "score"}}}
    got = parse_answers(resp, first=1, n=2, kinds=("yes", "score"))
    assert got == {"yes": [0.99, None], "score": [1.7, None]}


def test_missing_answers_rank_last():
    assert rank_scores([0.5, None, 0.9]) == [0.5, -1.0, 0.9]


def test_split_keeps_parts_under_the_cap_and_covers_every_passage():
    texts = ["x" * 4000] * 5  # ~1,000 tokens each
    parts = split_parts(texts, max_tokens=2500, kinds=("yes",))
    assert parts == [(0, 2), (2, 4), (4, 5)]
    assert split_parts(["a"] * 3, max_tokens=2500, kinds=("yes",)) == [(0, 3)]


def test_split_sends_an_oversized_passage_alone():
    assert split_parts(["x" * 40000, "y"], max_tokens=2500, kinds=("yes",)) == [(0, 1), (1, 2)]


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def time(self):
        return self.now

    def sleep(self, s):
        self.slept.append(s)
        self.now += s


def test_pacer_waits_until_the_window_has_room():
    clock = FakeClock()
    pacer = TokenPacer(limit=1000, window_s=60, clock=clock.time, sleep=clock.sleep)
    pacer.wait(600)
    pacer.record(600)
    clock.now = 10
    pacer.wait(600)  # 1,200 > 1,000: waits until the first request leaves the window
    assert clock.now == pytest.approx(60, abs=0.01)
    pacer.record(600)
    assert clock.slept


def test_pacer_lets_an_oversized_request_through_an_empty_window():
    clock = FakeClock()
    pacer = TokenPacer(limit=1000, window_s=60, clock=clock.time, sleep=clock.sleep)
    pacer.wait(5000)
    assert clock.slept == []


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ok(request):
    qs = json.loads(request.content)["questions"]
    answers = {k: noul(0.9) if k.startswith("yes") else score(1.0) for k in qs}
    return httpx.Response(200, json={"answers": answers, "usage": {"total_input_tokens": 123}})


def test_reranker_scores_a_pool_and_records_tokens_and_parts():
    clock = FakeClock()
    rr = DecisionReranker(
        "k", client=_client(_ok), kinds=("yes", "score"), clock=clock.time, sleep=clock.sleep
    )
    scores, meta = rr.score_pool("q", ["a", "b", "c"])
    assert scores == {"yes": [0.9, 0.9, 0.9], "score": [1.0, 1.0, 1.0]}
    assert meta["parts"] == 1 and meta["tokens"] == 123 and meta["missing"] == 0
    assert len(meta["ms"]) == 1


def test_reranker_merges_parts_in_global_order():
    def handler(request):
        qs = json.loads(request.content)["questions"]
        # each passage's yes-probability encodes its global index
        answers = {k: noul(int(k[3:]) / 10) for k in qs}
        return httpx.Response(200, json={"answers": answers, "usage": {"total_input_tokens": 1}})

    clock = FakeClock()
    rr = DecisionReranker(
        "k",
        client=_client(handler),
        kinds=("yes",),
        max_tokens=2500,
        clock=clock.time,
        sleep=clock.sleep,
    )
    scores, meta = rr.score_pool("q", ["x" * 4000] * 5)
    assert scores["yes"] == [0.1, 0.2, 0.3, 0.4, 0.5]
    assert meta["parts"] == 3


def test_reranker_retries_a_429_then_succeeds():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, text="quota") if len(calls) == 1 else _ok(request)

    clock = FakeClock()
    rr = DecisionReranker(
        "k", client=_client(handler), kinds=("yes",), clock=clock.time, sleep=clock.sleep
    )
    scores, _ = rr.score_pool("q", ["a"])
    assert scores == {"yes": [0.9]} and len(calls) == 2 and clock.slept


def test_reranker_raises_on_a_400():
    clock = FakeClock()
    rr = DecisionReranker(
        "k",
        client=_client(lambda r: httpx.Response(400, text="bad")),
        kinds=("yes",),
        clock=clock.time,
        sleep=clock.sleep,
    )
    with pytest.raises(RuntimeError, match="400"):
        rr.score_pool("q", ["a"])


def test_merge_row_copies_production_and_the_cross_encoder_lists_for_those_pools():
    dev = {
        "qid": "q1",
        "lists": {
            "boost_actual": ["u1"],
            "rr_f40_minilm6_p0_actual": ["u2"],
            "rr_f40_minilm6_p1_actual": ["u3"],
            "rr_f20_minilm6_p0_actual": ["u4"],
            "vector": ["u5"],
        },
        "fallback": {"boost_actual": False, "rr_f40_minilm6_p0_actual": True},
        "pool_sizes": {"f40_actual": 39, "f20_actual": 20, "f40_oracle": 38},
    }
    row = merge_row(dev, {"rr_f40_dmyes_p0_actual": (["u9"], True)}, pools=["f40"])
    assert row["qid"] == "q1"
    assert row["lists"] == {
        "boost_actual": ["u1"],
        "rr_f40_minilm6_p0_actual": ["u2"],
        "rr_f40_dmyes_p0_actual": ["u9"],
    }
    assert row["fallback"]["rr_f40_dmyes_p0_actual"] is True
    assert row["pool_sizes"] == {"f40_actual": 39}


# ── two models on the same pools (v7) ────────────────────────────────────────


def test_each_model_has_its_own_arm_and_decision_1_keeps_its_name():
    assert arm_name("fu40", "gemini-decision-1", "yes") == "rr_fu40_dmyes_p0_actual"
    assert arm_name("fu40", "gemini-decision-2", "yes") == "rr_fu40_dm2yes_p0_actual"
    with pytest.raises(KeyError):
        arm_name("fu40", "gemini-decision-9", "yes")


def test_a_saved_score_without_a_model_is_decision_1s():
    old = {"qid": "q1", "pool": "fu40"}
    assert score_key(old) == ("q1", "fu40", "gemini-decision-1")
    assert score_key({**old, "model": "gemini-decision-2"}) == ("q1", "fu40", "gemini-decision-2")


def test_the_model_asked_first_alternates_by_question():
    models = ["d1", "d2"]
    assert [ask_order(models, i) for i in range(3)] == [["d1", "d2"], ["d2", "d1"], ["d1", "d2"]]
    assert ask_order(["d1"], 1) == ["d1"]


def test_reranker_sends_its_model_and_counts_retries():
    sent = []

    def handler(request):
        sent.append(json.loads(request.content)["model"])
        return httpx.Response(503, text="busy") if len(sent) == 1 else _ok(request)

    clock = FakeClock()
    rr = DecisionReranker(
        "k",
        client=_client(handler),
        kinds=("yes",),
        clock=clock.time,
        sleep=clock.sleep,
        model="gemini-decision-2",
    )
    _, meta = rr.score_pool("q", ["a"])
    assert sent == ["gemini-decision-2"] * 2
    assert meta["retries"] == {"503": 1}


def test_two_models_can_share_one_token_budget():
    clock = FakeClock()
    pacer = TokenPacer(limit=200, window_s=60, clock=clock.time, sleep=clock.sleep)
    kw = {"client": _client(_ok), "kinds": ("yes",), "clock": clock.time, "sleep": clock.sleep}
    DecisionReranker("k", pacer=pacer, **kw).score_pool("q", ["a"])  # 123 tokens
    assert clock.slept == []
    other = DecisionReranker("k", pacer=pacer, model="gemini-decision-2", **kw)
    other.score_pool("q", ["x" * 200])  # 20 + 50 + 4 + 50 = 124: waits for the window
    assert clock.now == pytest.approx(60, abs=0.01)
