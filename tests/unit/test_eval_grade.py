"""Pooling and LLM grading (eval/grade.py), with a fake model: no network."""

import json
import re
from pathlib import Path

import pytest

from eval.grade import (
    RUBRIC_V1,
    TEXT_CAP,
    batches,
    build_prompt,
    parse_grades,
    pool,
    run_grading,
)
from eval.sections import build_units

PREREG = Path(__file__).resolve().parents[2] / "backend" / "eval" / "preregistration-v2.md"


def _flat(text):
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


def test_the_rubric_is_the_preregistered_text_word_for_word():
    prereg = _flat(PREREG.read_text(encoding="utf-8"))
    for line in RUBRIC_V1.splitlines():
        assert _flat(line) in prereg, line


def test_pool_is_the_union_of_every_list_without_unmapped_chunks():
    rows = [
        {"qid": "q1", "lists": {"vector": ["a", None, "b"], "boost_actual": ["b", "c"]}},
        {"qid": "q2", "lists": {"vector": []}},
    ]
    assert pool(rows) == {"q1": ["a", "b", "c"], "q2": []}


def test_batches_are_balanced_seeded_and_cover_every_unit_once():
    pools = {"q1": [f"u{i}" for i in range(30)], "q2": ["x", "y"]}
    out = batches(pools, size=25, seed=1)
    assert out == batches(pools, size=25, seed=1)
    assert sorted(len(b) for _, b in out) == [2, 15, 15]
    assert sorted(u for q, b in out if q == "q1" for u in b) == sorted(pools["q1"])
    assert [u for q, b in out if q == "q1" for u in b] != pools["q1"]  # shuffled


UNITS = build_units(
    [
        {
            "url": "https://w/Malenia",
            "title": "Malenia Blade of Miquella",
            "section_heading": "Drops",
            "raw_text": "Remembrance of the Rot Goddess.",
            "breadcrumb": ["Bosses"],
        },
        {
            "url": "https://w/Long",
            "title": "Long Page",
            "section_heading": "Notes",
            "raw_text": "x" * (TEXT_CAP + 50),
            "breadcrumb": [],
        },
    ]
)
U1 = UNITS.unit_of("https://w/Malenia", "Drops")
U2 = UNITS.unit_of("https://w/Long", "Notes")
Q = {
    "id": "q1",
    "question": "What does she drop?",
    "history": "User: Who is Malenia?\nAssistant: Miquella's twin.",
}


def test_the_prompt_shows_question_history_and_passages_but_no_ids_or_arms():
    prompt = build_prompt(Q, [UNITS[U1], UNITS[U2]])
    assert "What does she drop?" in prompt and "Who is Malenia?" in prompt
    assert "[P1] Page: Malenia Blade of Miquella | Path: Bosses | Section: Drops" in prompt
    assert "Remembrance of the Rot Goddess." in prompt
    assert U1 not in prompt and U2 not in prompt
    for arm in ("vector", "filters", "boost", "rerank", "oracle"):
        assert arm not in prompt.lower()


def test_the_prompt_opens_with_the_instructions_the_audit_app_shows():
    from eval.grade import INSTRUCTIONS

    assert RUBRIC_V1 in INSTRUCTIONS
    assert build_prompt(Q, [UNITS[U1]]).startswith(INSTRUCTIONS)


def test_long_sections_are_capped_and_marked():
    prompt = build_prompt(Q, [UNITS[U2]])
    assert "x" * TEXT_CAP in prompt and "x" * (TEXT_CAP + 1) not in prompt
    assert "[truncated]" in prompt


def test_parse_grades_reads_fenced_json():
    text = '```json\n{"P1": {"grade": 2, "reason": "lists drops"}, "P2": {"grade": "0"}}\n```'
    assert parse_grades(text, 2) == {1: (2, "lists drops"), 2: (0, "")}


@pytest.mark.parametrize(
    "text",
    [
        '{"P1": {"grade": 2}}',  # P2 missing
        '{"P1": {"grade": 3}, "P2": {"grade": 0}}',  # out of range
        "not json",
        '["P1", "P2"]',
    ],
)
def test_parse_grades_rejects_bad_output(text):
    with pytest.raises(ValueError):
        parse_grades(text, 2)


def test_parse_grades_reads_a_list_of_one_entry_objects():
    # gemini-3.5-flash-lite answered user_greatsword's batch this way, twice, at temperature 0
    text = '[{"P1": {"grade": 0, "reason": "a"}}, {"P2": {"grade": 2, "reason": "b"}}]'
    assert parse_grades(text, 2) == {1: (0, "a"), 2: (2, "b")}


def test_parse_grades_rejects_a_list_that_repeats_a_passage():
    text = '[{"P1": {"grade": 0}}, {"P1": {"grade": 2}}, {"P2": {"grade": 1}}]'
    with pytest.raises(ValueError):
        parse_grades(text, 2)


def one_short_model(fail_alone=()):
    """Answers every batch of 2+ passages one passage short (as on user_scadutree_shadow_keep);
    a single passage is graded 2, unless its page is in `fail_alone`."""
    calls = []

    def invoke(prompt):
        n = prompt.count("[P")
        calls.append(n)
        if n > 1 or any(page in prompt for page in fail_alone):
            return json.dumps({f"P{i}": {"grade": 1, "reason": "r"} for i in range(1, n)})
        return json.dumps({"P1": {"grade": 2, "reason": "alone"}})

    return invoke, calls


def test_a_batch_that_fails_twice_is_split_and_each_half_graded(tmp_path):
    out = tmp_path / "q.jsonl"
    invoke, calls = one_short_model()
    stats = run_grading(
        {"q1": Q}, [("q1", [U1, U2])], UNITS, invoke, out, model="m", thinking="low", pace_s=0
    )
    assert calls == [2, 2, 1, 1]  # the batch twice, then each half
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert {(r["unit"], r["grade"]) for r in rows} == {(U1, 2), (U2, 2)}
    assert stats == {"batches": 1, "labelled": 2, "failed_batches": 0, "skipped": 0}


def test_after_a_split_a_passage_that_still_fails_stays_unlabelled(tmp_path):
    out = tmp_path / "q.jsonl"
    invoke, calls = one_short_model(fail_alone=("Long Page",))
    stats = run_grading(
        {"q1": Q}, [("q1", [U1, U2])], UNITS, invoke, out, model="m", thinking="low", pace_s=0
    )
    assert calls == [2, 2, 1, 1, 1]
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["unit"] for r in rows] == [U1]
    assert stats == {"batches": 1, "labelled": 1, "failed_batches": 1, "skipped": 0}


def fake_model(responses):
    calls = []

    def invoke(prompt):
        calls.append(prompt)
        return responses.pop(0)

    return invoke, calls


def test_run_grading_writes_labels_and_resumes(tmp_path):
    out = tmp_path / "qrels.jsonl"
    good = json.dumps({"P1": {"grade": 2, "reason": "r"}, "P2": {"grade": 0, "reason": "n"}})
    invoke, calls = fake_model([good])
    stats = run_grading(
        {"q1": Q}, [("q1", [U1, U2])], UNITS, invoke, out, model="m", thinking="low", pace_s=0
    )
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert {(r["unit"], r["grade"]) for r in rows} == {(U1, 2), (U2, 0)}
    assert rows[0]["source"] == "grader" and rows[0]["rubric"] == "v1" and rows[0]["model"] == "m"
    assert stats == {"batches": 1, "labelled": 2, "failed_batches": 0, "skipped": 0}
    # a second run finds everything labelled and makes no call
    stats = run_grading(
        {"q1": Q}, [("q1", [U1, U2])], UNITS, invoke, out, model="m", thinking="low", pace_s=0
    )
    assert len(calls) == 1 and stats["skipped"] == 1


def test_run_grading_retries_once_then_leaves_the_batch_unlabelled(tmp_path):
    invoke, calls = fake_model(["nope", "still nope"])
    stats = run_grading(
        {"q1": Q},
        [("q1", [U1])],
        UNITS,
        invoke,
        tmp_path / "q.jsonl",
        model="m",
        thinking="low",
        pace_s=0,
    )
    assert len(calls) == 2
    assert stats["failed_batches"] == 1 and stats["labelled"] == 0


def test_recheck_sample_is_a_seeded_tenth_of_the_graders_labels():
    from eval.grade import recheck_sample

    rows = [{"qid": f"q{i % 7}", "unit": f"u{i}", "source": "grader"} for i in range(100)]
    rows.append({"qid": "q0", "unit": "audited", "source": "maintainer"})
    picked = recheck_sample(rows, share=0.10, seed=1)
    assert sum(len(v) for v in picked.values()) == 10
    assert picked == recheck_sample(rows, share=0.10, seed=1)
    assert all(u != "audited" for us in picked.values() for u in us)


def test_self_consistency_compares_the_same_question_and_unit():
    from eval.grade import self_consistency

    first = [{"qid": "q", "unit": u, "grade": g} for u, g in [("a", 2), ("b", 0), ("c", 1)]]
    second = [{"qid": "q", "unit": "a", "grade": 2}, {"qid": "q", "unit": "c", "grade": 0}]
    report = self_consistency(first, second)
    assert report["n"] == 2 and report["exact"] == 0.5


class ServerError503(Exception):
    code = 503


@pytest.mark.parametrize("first", [ServerError503("unavailable"), TimeoutError("slow")])
def test_a_server_error_or_timeout_is_retried_after_a_wait(first):
    from eval.grade import RATE_LIMIT_WAIT_S, _call

    calls: list[str] = []

    def invoke(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            raise first
        return "ok"

    slept: list[float] = []
    assert _call(invoke, "p", slept.append) == "ok"
    assert slept == [RATE_LIMIT_WAIT_S]


def test_a_spent_daily_quota_stops_the_run_at_once():
    from core.fallback import ProviderRateLimitError
    from eval.grade import _call

    def invoke(prompt):
        raise ProviderRateLimitError("429 GenerateRequestsPerDayPerProjectPerModel")

    slept: list[float] = []
    with pytest.raises(ProviderRateLimitError):
        _call(invoke, "p", slept.append)
    assert slept == []


def test_an_error_that_is_not_transient_is_raised_without_retrying():
    from eval.grade import _call

    class BadRequest(Exception):
        code = 400

    slept: list[float] = []
    with pytest.raises(BadRequest):
        _call(lambda p: (_ for _ in ()).throw(BadRequest("bad")), "p", slept.append)
    assert slept == []


# ── a second corpus (M4): known pairs, recheck of another labels file ────────


def _grading_inputs(tmp_path, texts):
    """A one-question set, payloads with one section per text, and a lists run that ranks
    every unit; returns the paths and the unit ids in text order."""
    payloads = tmp_path / "payloads.jsonl"
    rows = [
        {"url": f"https://w/{i}", "section_heading": "S", "raw_text": t, "title": f"T{i}"}
        for i, t in enumerate(texts)
    ]
    payloads.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    units = build_units(rows)
    ids = [units.unit_of(f"https://w/{i}", "S") for i in range(len(texts))]
    qset = tmp_path / "set.json"
    question = {"id": "q1", "question": "Where is it?", "split": "dev", "kind": "passage"}
    qset.write_text(json.dumps({"questions": [question]}), encoding="utf-8")
    lists = tmp_path / "lists.jsonl"
    lists.write_text(json.dumps({"qid": "q1", "lists": {"vector": ids}}) + "\n", encoding="utf-8")
    return ["--lists", str(lists), "--set", str(qset), "--payloads", str(payloads)], ids


def _fake_make_invoke(prompts):
    def make_invoke(model, thinking):
        def invoke(prompt):
            prompts.append(prompt)
            n = len(re.findall(r"^\[P\d+\]", prompt, re.M))
            return json.dumps({f"P{i}": {"grade": 2, "reason": "ok"} for i in range(1, n + 1)})

        return invoke

    return make_invoke


def test_known_pairs_are_not_graded(tmp_path, monkeypatch, capsys):
    from eval import grade

    args, ids = _grading_inputs(tmp_path, ["alpha text", "beta text", "gamma text"])
    known = tmp_path / "v2.jsonl"
    known.write_text(
        json.dumps({"qid": "q1", "unit": ids[1], "grade": 0, "source": "grader"}) + "\n",
        encoding="utf-8",
    )
    prompts: list[str] = []
    monkeypatch.setattr(grade, "make_invoke", _fake_make_invoke(prompts))
    out = tmp_path / "v2_m4.jsonl"
    argv = [*args, "--known", str(known), "--out", str(out), "--pace", "0"]
    assert grade.main(argv) == 0
    assert sorted(r["unit"] for r in grade.read_jsonl(out)) == sorted([ids[0], ids[2]])
    assert "beta text" not in "".join(prompts)
    assert "1 known pairs skipped" in capsys.readouterr().out


def test_recheck_regrades_a_share_of_the_labels_file_given(tmp_path, monkeypatch):
    from eval import grade

    args, ids = _grading_inputs(tmp_path, [f"passage number {i}" for i in range(20)])
    labels = tmp_path / "v2_m4.jsonl"
    labels.write_text(
        "".join(
            json.dumps({"qid": "q1", "unit": u, "grade": 1, "source": "grader"}) + "\n" for u in ids
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(grade, "make_invoke", _fake_make_invoke([]))
    out = tmp_path / "v2_m4_recheck.jsonl"
    argv = [*args, "--recheck", "--qrels", str(labels), "--out", str(out), "--pace", "0"]
    assert grade.main(argv) == 0
    again = grade.read_jsonl(out)
    assert len(again) == 2 and {r["unit"] for r in again} <= set(ids)


@pytest.mark.parametrize("extra", [[], ["--recheck"]])
def test_out_is_required_so_frozen_label_files_are_never_appended(tmp_path, monkeypatch, extra):
    from eval import grade

    args, _ = _grading_inputs(tmp_path, ["alpha text"])
    monkeypatch.setattr(grade, "make_invoke", _fake_make_invoke([]))
    with pytest.raises(SystemExit) as exc:
        grade.main([*args, *extra, "--pace", "0"])
    assert exc.value.code == 2
