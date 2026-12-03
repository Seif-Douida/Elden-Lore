"""Maintainer's blind audit (eval/audit.py): sample, CLI loop, agreement, merge."""

import json
from collections import Counter

import pytest

from eval.audit import agreement, latest, merged, render, run_audit, sample
from eval.sections import build_units


def label(qid, unit, grade, source="grader", reason="because"):
    return {"qid": qid, "unit": unit, "grade": grade, "source": source, "reason": reason}


def qrels(n0, n1, n2):
    rows, i = [], 0
    for grade, n in ((0, n0), (1, n1), (2, n2)):
        for _ in range(n):
            rows.append(label(f"q{i % 9}", f"u{i}", grade))
            i += 1
    return rows


def test_sample_takes_a_third_of_each_grade():
    picked = sample(qrels(100, 30, 10), n=30, seed=1)
    grades = {(r["qid"], r["unit"]): r["grade"] for r in qrels(100, 30, 10)}
    assert Counter(grades[p] for p in picked) == {0: 10, 1: 10, 2: 10}


def test_a_short_grade_is_taken_whole_and_the_rest_fill_up():
    rows = qrels(100, 30, 10)
    grades = {(r["qid"], r["unit"]): r["grade"] for r in rows}
    picked = sample(rows, n=60, seed=1)
    assert Counter(grades[p] for p in picked) == {0: 25, 1: 25, 2: 10}
    assert len(set(picked)) == 60
    assert picked == sample(rows, n=60, seed=1)


UNITS = build_units(
    [
        {
            "url": "https://w/Malenia",
            "title": "Malenia Blade of Miquella",
            "section_heading": "Drops",
            "raw_text": "Remembrance of the Rot Goddess.",
            "breadcrumb": ["Bosses"],
        }
    ]
)
UID = UNITS.unit_of("https://w/Malenia", "Drops")


def test_render_is_blind_to_the_graders_grade_and_reason():
    q = {"id": "q", "question": "What does she drop?", "history": "User: Malenia?\nAssistant: Yes."}
    text = render(q, UNITS[UID], position=3, total=200)
    assert "What does she drop?" in text and "User: Malenia?" in text
    assert "Remembrance of the Rot Goddess." in text and "Malenia Blade of Miquella" in text
    # render never receives the grader's label; its reason must not leak through the unit
    assert "because" not in text


def test_the_audit_loop_saves_skips_goes_back_quits_and_resumes(tmp_path):
    out = tmp_path / "audit.jsonl"
    items = [("q1", "a"), ("q1", "b"), ("q2", "c")]
    keys = iter(["2", "s", "b", "1", "q"])
    shown = []
    run_audit(items, lambda item, i, n: shown.append(item) or "", lambda: next(keys), out)
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [(r["unit"], r.get("grade"), r.get("skip", False)) for r in rows] == [
        ("a", 2, False),
        ("b", None, True),
        ("b", 1, False),
    ]
    assert latest(rows) == {("q1", "a"): 2, ("q1", "b"): 1}
    shown.clear()
    run_audit(items, lambda item, i, n: shown.append(item) or "", lambda: "q", out)
    assert shown == [("q2", "c")]  # resumes at the first unanswered item


def test_unknown_keys_are_asked_again(tmp_path):
    keys = iter(["x", "", "0", "q"])
    out = tmp_path / "a.jsonl"
    run_audit([("q", "a")], lambda *a: "", lambda: next(keys), out)
    assert latest([json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]) == {
        ("q", "a"): 0
    }


def test_agreement_reports_kappa_confusion_and_reweighted_agreement():
    rows = [label("q", "a", 2), label("q", "b", 1), label("q", "c", 0), label("q", "d", 0)]
    audit = [
        {"qid": "q", "unit": "a", "grade": 2},
        {"qid": "q", "unit": "b", "grade": 2},
        {"qid": "q", "unit": "c", "grade": 0},
        {"qid": "q", "unit": "d", "skip": True},
    ]
    rep = agreement(rows, audit, n_boot=200)
    assert rep["n"] == 3
    assert rep["raw_agreement"] == pytest.approx(2 / 3)
    assert rep["confusion"] == [[1, 0, 0], [0, 0, 1], [0, 0, 1]]  # rows grader, cols maintainer
    assert rep["per_grade"] == {"0": 1.0, "1": 0.0, "2": 1.0}
    # pool mix: 0 → 2/4, 1 → 1/4, 2 → 1/4
    assert rep["reweighted_agreement"] == pytest.approx(0.5 * 1.0 + 0.25 * 0.0 + 0.25 * 1.0)
    assert rep["kappa"] <= 1 and rep["kappa_lo"] <= rep["kappa"] <= rep["kappa_hi"]


def test_merged_labels_take_the_maintainers_grade():
    rows = [label("q", "a", 2), label("q", "b", 1)]
    out = merged(rows, [{"qid": "q", "unit": "b", "grade": 0}])
    b = next(r for r in out if r["unit"] == "b")
    assert (b["grade"], b["source"], b["grader_grade"]) == (0, "maintainer", 1)
    assert next(r for r in out if r["unit"] == "a")["source"] == "grader"
