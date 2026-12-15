"""Ranked lists per arm × routing (eval/lists.py), replayed from saved decisions."""

import pytest

from core.pipeline import PipelineResult
from eval.lists import LIST_NAMES, run_question
from eval.sections import build_units
from tests.helpers import make_chunk, make_decision

PAGES = ["Malenia", "Haligtree", "Miquella", "Scarlet Rot"]


def chunk(title, heading="Overview"):
    return make_chunk(title, section_heading=heading, raw_text=f"{title} {heading} text")


UNITS = build_units(
    [
        {"url": chunk(t).url, "title": t, "section_heading": "Overview", "raw_text": f"{t} text"}
        for t in PAGES
    ]
)


def uid(title):
    return UNITS.unit_of(chunk(title).url, "Overview")


class FakePipeline:
    """retrieve_for returns pages chosen by (boost, k); records every call."""

    def __init__(self):
        self.calls = []

    def retrieve_for(self, question, decision, k=8, boost=True):
        self.calls.append({"q": question, "decision": decision, "k": k, "boost": boost})
        titles = ["Malenia", "Haligtree"] if boost else ["Haligtree", "Malenia", "Miquella"]
        return PipelineResult(question, decision, [chunk(t) for t in titles], retrieved=True)


class FakeVectorRetriever:
    def __init__(self):
        self.calls = []

    def retrieve(self, query, **kw):
        self.calls.append({"query": query, **kw})
        return [chunk("Scarlet Rot"), chunk("Unknown Page")]


class FakeReranker:
    def __init__(self):
        self.calls = []

    def score(self, query, texts):
        self.calls.append((query, texts))
        return [3.0 if "Miquella" in t else 1.0 for t in texts]


QUESTION = {
    "id": "q1",
    "question": "where do I fight her?",
    "history": "User: Who is Malenia?\nAssistant: Miquella's twin.",
    "gold": {
        "needs_retrieval": True,
        "entity_focus": ["Malenia"],
        "intent": "location",
        "enumerate_group": None,
    },
}


def run(decisions=None, reranker=None):
    pipe, ret = FakePipeline(), FakeVectorRetriever()
    actual = make_decision(entity_focus=["Malenia"], intent="lore", retrieval_query="malenia arena")
    decisions = decisions or {"actual": actual, "oracle": make_decision(intent="location")}
    out = run_question(QUESTION, decisions, pipe, ret, UNITS, reranker=reranker, depth=20)
    return out, pipe, ret


def test_every_list_is_built_and_mapped_to_units():
    out, _, _ = run(reranker=FakeReranker())
    assert set(out["lists"]) == set(LIST_NAMES)
    assert out["lists"]["boost_actual"] == [uid("Malenia"), uid("Haligtree")]
    assert out["lists"]["vector"] == [uid("Scarlet Rot"), None]  # an unknown section → None


def test_the_vector_arm_embeds_the_bare_question_with_no_filter_or_boost():
    _, _, ret = run()
    assert ret.calls == [{"query": "where do I fight her?", "k": 20}]


def test_filters_and_boost_replay_each_saved_decision():
    _, pipe, _ = run()
    seen = {(c["decision"].intent, c["boost"], c["k"]) for c in pipe.calls}
    assert ("lore", False, 20) in seen and ("lore", True, 20) in seen  # actual
    assert ("location", False, 20) in seen and ("location", True, 20) in seen  # oracle


def test_rerank_rescores_the_unboosted_depth_40_list_with_the_rewritten_query():
    rr = FakeReranker()
    out, pipe, _ = run(reranker=rr)
    assert {"lore": 40, "location": 40} == {
        c["decision"].intent: c["k"] for c in pipe.calls if c["k"] == 40
    }
    assert rr.calls[0][0] == "malenia arena"  # the actual decision's retrieval_query
    assert rr.calls[1][0] == "where do I fight her?"  # oracle has none → the question
    assert out["lists"]["rerank_actual"][0] == uid("Miquella")


def test_without_a_reranker_the_rerank_lists_are_left_out():
    out, _, _ = run()
    assert not any(name.startswith("rerank") for name in out["lists"])


def test_a_routing_error_gives_empty_actual_lists():
    out, _, _ = run(decisions={"actual": None, "oracle": make_decision(intent="location")})
    assert out["lists"]["filters_actual"] == [] and out["lists"]["boost_actual"] == []
    assert out["lists"]["boost_oracle"] != []


# ── M7a: the rerank grid ─────────────────────────────────────────────────────

from core.pipeline import Candidate, order_pool  # noqa: E402
from eval.lists import ARM_GRID, POOLS  # noqa: E402
from eval.rerank_cache import ScoreCache  # noqa: E402
from tests.helpers import FakeReranker as ScoringFake  # noqa: E402


class GridPipeline(FakePipeline):
    """candidates() returns a pool shaped by the config: filtered pages first, then
    unfiltered and graph extras; records every call."""

    def __init__(self):
        super().__init__()
        self.candidate_calls = []

    def candidates(self, question, decision, n, search):
        self.candidate_calls.append((decision.intent, n, search.unfiltered, search.graph))
        pool = [
            Candidate(
                make_chunk(
                    "Malenia",
                    subject="Malenia",
                    raw_text="Malenia Overview text",
                    section_heading="Overview",
                ),
                "filtered",
            )
        ]
        if search.unfiltered:
            pool.append(Candidate(chunk("Haligtree"), "unfiltered"))
        if search.graph:
            pool.append(Candidate(chunk("Miquella"), "graph"))
        res = PipelineResult(question, decision, [], retrieved=True, search_entities=["Malenia"])
        return pool, res


def run_grid(arms, cache=None):
    pipe, ret = GridPipeline(), FakeVectorRetriever()
    actual = make_decision(entity_focus=["Malenia"], intent="lore", retrieval_query="malenia arena")
    decisions = {"actual": actual, "oracle": make_decision(intent="location")}
    rerankers = {
        "minilm6": ScoringFake(scores=lambda q, ps: [3.0 if "Miquella" in p else 1.0 for p in ps]),
        "minilm12": ScoringFake(
            scores=lambda q, ps: [2.0 if "Haligtree" in p else 1.0 for p in ps]
        ),
    }
    out = run_question(
        QUESTION, decisions, pipe, ret, UNITS, depth=20, arms=arms, rerankers=rerankers, cache=cache
    )
    return out, pipe, rerankers


def test_arm_grid_is_pools_by_models_by_prior():
    from core.reranker import RERANK_MODELS

    assert set(POOLS) == {"f20", "fu20", "f40", "fu40", "fu80", "fug40", "fug80"}
    assert len(ARM_GRID) == 7 * len(RERANK_MODELS) * 2
    assert (POOLS["fu20"].pool_n, POOLS["fu20"].unfiltered, POOLS["fu20"].graph) == (
        20,
        True,
        False,
    )
    assert (POOLS["f20"].pool_n, POOLS["f20"].unfiltered, POOLS["f20"].graph) == (20, False, False)
    assert ARM_GRID["fug80_mxbai_xs_p1"] == ("fug80", "mxbai_xs", True)
    assert (POOLS["f40"].pool_n, POOLS["f40"].unfiltered, POOLS["f40"].graph) == (40, False, False)
    assert (POOLS["fug80"].pool_n, POOLS["fug80"].unfiltered, POOLS["fug80"].graph) == (
        80,
        True,
        True,
    )


def test_grid_lists_follow_order_pool_on_each_pool():
    arms = ["fu40_minilm6_p0", "fug40_minilm6_p0", "fug40_minilm12_p1", "f40_minilm12_p0"]
    out, pipe, _ = run_grid(arms)
    names = {f"rr_{a}_{r}" for a in arms for r in ("actual", "oracle")}
    assert names <= set(out["lists"]) and set(out["lists"]) - names == set(LIST_NAMES) - {
        n for n in LIST_NAMES if n.startswith("rerank")
    }
    assert out["lists"]["rr_fug40_minilm6_p0_actual"][0] == uid("Miquella")
    assert out["lists"]["rr_fu40_minilm6_p0_actual"] == [uid("Malenia"), uid("Haligtree")]
    assert out["lists"]["rr_fug40_minilm12_p1_oracle"][0] == uid("Haligtree")
    assert out["lists"]["rr_f40_minilm12_p0_actual"] == [uid("Malenia")]
    # one pool per (pool shape, routing): models and priors reuse it
    assert sorted(set(pipe.candidate_calls)) == sorted(pipe.candidate_calls)
    assert len(pipe.candidate_calls) == 3 * 2


def test_entity_prior_arm_matches_order_pool():
    out, _, _ = run_grid(["fu40_minilm12_p1", "fu40_minilm12_p0"])
    pool = [
        Candidate(make_chunk("Malenia", subject="Malenia"), "filtered"),
        Candidate(chunk("Haligtree"), "unfiltered"),
    ]
    want = order_pool(pool, [1.0, 2.0], 20, ["Malenia"], True)
    assert [c.title for c in want] == ["Haligtree", "Malenia"]  # +0.25 is not enough
    assert out["lists"]["rr_fu40_minilm12_p1_actual"] == [uid("Haligtree"), uid("Malenia")]


def test_grid_rows_record_pool_sizes_and_no_chunks():
    out, _, _ = run_grid(["fug40_minilm6_p0", "f40_minilm6_p0"])
    assert out["pool_sizes"] == {
        "fug40_actual": 3,
        "fug40_oracle": 3,
        "f40_actual": 1,
        "f40_oracle": 1,
    }
    assert not any(name.startswith("rr_") for name in out["chunks"])


def test_grid_scores_go_through_the_cache(tmp_path):
    cache = ScoreCache(tmp_path / "c.sqlite")
    _, _, rerankers = run_grid(["fu40_minilm6_p0", "fug40_minilm6_p0", "fu40_minilm6_p1"], cache)
    pairs = [(q, t) for q, ts in rerankers["minilm6"].calls for t in ts]
    assert len(pairs) == len(set(pairs)) == 3 + 3  # each pair once: 3 texts x 2 queries


def test_a_routing_error_gives_empty_grid_lists():
    pipe, ret = GridPipeline(), FakeVectorRetriever()
    decisions = {"actual": None, "oracle": make_decision(intent="location")}
    out = run_question(
        QUESTION,
        decisions,
        pipe,
        ret,
        UNITS,
        depth=20,
        arms=["fu40_minilm6_p0"],
        rerankers={"minilm6": ScoringFake()},
    )
    assert out["lists"]["rr_fu40_minilm6_p0_actual"] == []
    assert out["lists"]["rr_fu40_minilm6_p0_oracle"] != []


def test_arms_spec_expands_patterns_over_the_grid():
    from eval.lists import expand_arms

    assert expand_arms("grid") == list(ARM_GRID)
    assert expand_arms("fu40_minilm6_p0,f20_minilm12_p1") == ["fu40_minilm6_p0", "f20_minilm12_p1"]
    picked = expand_arms("f20,fu20,f40,fu40,fu80:minilm6,minilm12")
    assert len(picked) == 5 * 2 * 2
    assert "fu80_minilm12_p1" in picked and "fug40_minilm6_p0" not in picked
    with pytest.raises(ValueError, match="unknown"):
        expand_arms("fu40_nope_p0")
    with pytest.raises(ValueError, match="unknown"):
        expand_arms("fu30:minilm6")


def test_split_keeps_only_that_split_and_drops_no_retrieval():
    from eval.lists import pick_questions

    qs = [
        {"id": "a", "kind": "passage", "split": "dev"},
        {"id": "b", "kind": "passage", "split": "test"},
        {"id": "c", "kind": "no_retrieval", "split": "dev"},
        {"id": "d", "kind": "roster", "split": "dev"},
    ]
    assert [q["id"] for q in pick_questions(qs)] == ["a", "b", "d"]
    assert [q["id"] for q in pick_questions(qs, split="dev")] == ["a", "d"]
    assert [q["id"] for q in pick_questions(qs, split="dev", limit=1)] == ["a"]
