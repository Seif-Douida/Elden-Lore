"""Ranked lists per arm × routing (eval/lists.py), replayed from saved decisions."""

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
