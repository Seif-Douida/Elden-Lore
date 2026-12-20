"""Evaluation recorder (eval/record.py): per-question records + the standard run files."""

import hashlib
import json
from datetime import UTC, datetime
from types import SimpleNamespace

from eval.record import record_run, run_one


def _decision(**kw):
    base = dict(
        needs_retrieval=True,
        intent="drops",
        entity_focus=["Starscourge Radahn"],
        raw_mentions=["Radahn"],
        tone="scholar",
        retrieval_query=None,
        enumerate_group=None,
        facets=None,
        category_hint=None,
        chunk_type_bias=None,
        needs_image=False,
        used_call2=True,
        resolution_debug={
            "_call1": {
                "tier": "gemini-3.5-flash-lite",
                "failures": [{"tier": "gemma-4-26b-a4b-it", "kind": "unavailable", "ms": 900}],
            },
            "_call2": {"tier": "gemini-decision-1"},
        },
    )
    return SimpleNamespace(**{**base, **kw})


def _chunk(title, rank_score=0.8):
    return SimpleNamespace(
        url=f"https://wiki/{title}",
        section_heading="Drops",
        title=title,
        chunk_type="prose",
        score=rank_score,
        boost=0.05,
        final_score=rank_score + 0.05,
        raw_text=f"text of {title}",
        text=f"text of {title}",
    )


class FakePipeline:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def run(self, question, history=None, k=8):
        self.calls.append((question, history, k))
        if self.fail:
            raise RuntimeError("503 UNAVAILABLE high demand")
        return SimpleNamespace(
            decision=_decision(),
            chunks=[_chunk("Starscourge Radahn"), _chunk("Bosses", 0.7)],
            timings={"router_ms": 900, "retrieval_ms": 80},
            roster=[],
            entity_fallback=False,
            retrieved=True,
        )


class FakeGenerator:
    def __init__(self, tokens=("Radahn ", "drops ", "his Remembrance."), fail_after=None):
        self.tokens = tokens
        self.fail_after = fail_after

    def stream(self, result, history=None, trace=None):
        trace["model"] = "gemini-test"
        for i, t in enumerate(self.tokens):
            if self.fail_after is not None and i == self.fail_after:
                raise RuntimeError("stream broke")
            yield t


class Clock:
    """Each call advances by the next step (seconds)."""

    def __init__(self, steps):
        self.t = 0.0
        self.steps = list(steps)

    def __call__(self):
        now = self.t
        if self.steps:
            self.t += self.steps.pop(0)
        return now


Q = {"id": "drops_radahn", "question": "What does Radahn drop?", "history": None}


def test_run_one_success_measures_like_the_api():
    # t0=0 → pipeline done at 1.0 → first token at 1.4 → end at 2.0
    clock = Clock([1.0, 0.4, 0.6, 0.0])
    rec = run_one(Q, FakePipeline(), FakeGenerator(), k=8, clock=clock)

    assert rec["ok"] is True
    assert rec["error"] is None
    assert rec["answer"] == "Radahn drops his Remembrance."
    assert rec["model"] == "gemini-test"
    assert rec["timings"]["router_ms"] == 900
    assert rec["timings"]["pipeline_ms"] == 1000
    assert rec["timings"]["gen_ttft_ms"] == 400
    assert rec["timings"]["first_word_ms"] == 1400
    assert rec["timings"]["total_ms"] == 2000
    assert rec["decision"]["intent"] == "drops"
    assert rec["llm"] == {
        "call1": "gemini-3.5-flash-lite",
        "call1_failures": [{"tier": "gemma-4-26b-a4b-it", "kind": "unavailable", "ms": 900}],
        "call2": "gemini-decision-1",
        "gen": "gemini-test",
        "gen_failures": [],
    }
    assert rec["retrieved"][0]["rank"] == 1
    assert rec["retrieved"][0]["section"] == "Drops"
    assert (
        rec["retrieved"][0]["text_sha1"]
        == hashlib.sha1(b"text of Starscourge Radahn").hexdigest()[:12]
    )


def test_run_one_pipeline_failure_is_recorded_not_raised():
    rec = run_one(Q, FakePipeline(fail=True), FakeGenerator(), k=8, clock=Clock([2.5, 0.0]))
    assert rec["ok"] is False
    assert rec["decision"] is None
    assert rec["error"]["stage"] == "pipeline"
    assert rec["error"]["type"] == "RuntimeError"
    assert "503" in rec["error"]["message"]
    assert rec["timings"]["total_ms"] == 2500


def test_run_one_failure_after_first_word_keeps_partial_answer():
    rec = run_one(Q, FakePipeline(), FakeGenerator(fail_after=1), k=8, clock=Clock([1.0, 0.3, 0.5]))
    assert rec["ok"] is False
    assert rec["error"]["stage"] == "generation"
    assert rec["error"]["after_first_token"] is True
    assert rec["answer"] == "Radahn "


def test_record_run_writes_the_standard_files(tmp_path):
    qset = {
        "name": "t1",
        "questions": [
            {
                "id": "a",
                "question": "What does Radahn drop?",
                "expected_intent": "drops",
                "expected_entity": "Starscourge Radahn",
            },
            {"id": "b", "question": "hi", "expected_intent": "", "expected_entity": ""},
        ],
    }
    set_path = tmp_path / "t1.json"
    set_path.write_text(json.dumps(qset), encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"
    sleeps = []

    run_dir = record_run(
        questions_path=set_path,
        label="baseline",
        pipeline=FakePipeline(),
        generator=FakeGenerator(),
        out_root=tmp_path / "runs",
        ledger_path=ledger,
        pace_s=30,
        k=8,
        sleep=sleeps.append,
        now=lambda: datetime(2026, 12, 1, 15, 0, tzinfo=UTC),
        manifest_extra={"git": {"sha": "abc"}},
    )

    assert run_dir.name == "20261201-1500_baseline"
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["label"] == "baseline"
    assert manifest["question_set"]["sha256"] == hashlib.sha256(set_path.read_bytes()).hexdigest()
    assert manifest["question_set"]["n"] == 2
    assert manifest["settings"] == {"k": 8, "pace_s": 30}
    assert manifest["git"] == {"sha": "abc"}

    lines = (run_dir / "records.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["id"] for x in lines] == ["a", "b"]

    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["n"] == 2 and summary["answer_rate"] == 1.0

    rows = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["run_id"] == "20261201-1500_baseline"
    assert rows[0]["answer_rate"] == 1.0
    assert rows[0]["hit@1"] == 1.0

    assert len(sleeps) == 1  # paced between questions, not after the last one


class NotedPipeline(FakePipeline):
    """A pipeline whose search reranked late: it fell back and says so in its notes."""

    def run(self, question, history=None, k=8):
        result = super().run(question, history=history, k=k)
        result.notes = ["rerank fallback: timeout"]
        result.timings["rerank_ms"] = 2001
        return result


def test_run_one_keeps_the_pipeline_notes_and_rerank_time():
    # gate 5 counts how often the reranked search fell back to today's order
    rec = run_one(Q, NotedPipeline(), FakeGenerator(), k=8)

    assert rec["notes"] == ["rerank fallback: timeout"]
    assert rec["timings"]["rerank_ms"] == 2001


def test_run_one_without_rerank_has_no_rerank_time():
    rec = run_one(Q, FakePipeline(), FakeGenerator(), k=8)

    assert rec["notes"] == []
    assert rec["timings"]["rerank_ms"] is None


def test_search_manifest_names_the_rerank_settings_and_the_gazetteer(tmp_path):
    from core.pipeline import Pipeline, SearchConfig
    from eval.record import search_manifest

    gaz = tmp_path / "gazetteer.json"
    gaz.write_bytes(b'{"a": 1}\r\n')  # a Windows checkout: hashed as git stores it (LF)
    search = SearchConfig(rerank=True, model="dmyes", tpm=40_000)
    pipeline = Pipeline(router=object(), retriever=object(), reranker=object(), search=search)

    m = search_manifest(pipeline, gaz)

    assert m["search"]["rerank"] is True
    assert m["search"]["model"] == "dmyes"
    assert m["search"]["pool_n"] == 40 and m["search"]["unfiltered"] is True
    assert m["search"]["timeout_ms"] == 2000 and m["search"]["tpm"] == 40_000
    assert m["reranker"] == "ready"
    assert m["gazetteer"]["sha256"] == hashlib.sha256(b'{"a": 1}\n').hexdigest()
    assert m["gazetteer"]["path"] == "gazetteer.json"  # outside the repo: the name only


def test_search_manifest_of_todays_search_says_off(tmp_path):
    from core.pipeline import Pipeline, SearchConfig
    from eval.record import search_manifest

    pipeline = Pipeline(router=object(), retriever=object(), search=SearchConfig())

    m = search_manifest(pipeline, tmp_path / "missing.json")

    assert m["search"]["rerank"] is False
    assert m["reranker"] == "off"
    assert m["gazetteer"]["sha256"] is None
