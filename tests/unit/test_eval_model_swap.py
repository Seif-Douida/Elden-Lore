"""eval/model_swap.py (preregistration-v7.md): one decision model against another on the same
pools. Synthetic lists and labels only."""

from __future__ import annotations

import json

import pytest

from eval import model_swap as ms

D1, D2 = ms.BASE_ARM, ms.NEW_ARM


def row(qid, d1, d2, group="dev", kind="passage", recall=None, judged=(1.0, 1.0)):
    r1, r2 = recall or (0.5, 0.5)
    return {
        "qid": qid,
        "set": group,
        "kind": kind,
        "metrics": {
            D1: {"ndcg@8": d1, "recall@8": r1, "judged@8": judged[0]},
            D2: {"ndcg@8": d2, "recall@8": r2, "judged@8": judged[1]},
        },
    }


def rows_with(diffs, **kw):
    return [row(f"q{i}", 0.5, 0.5 + d, **kw) for i, d in enumerate(diffs)]


# ── the rule ─────────────────────────────────────────────────────────────────


def test_a_clear_gain_is_better():
    got = ms.swap_rule(rows_with([0.05, 0.06, 0.04, 0.05] * 5), n_boot=500)
    assert got["quality"] == "better" and got["metrics"]["ndcg@8"]["lo"] > 0


def test_no_difference_with_a_tight_interval_is_level():
    got = ms.swap_rule(rows_with([0.01, -0.01] * 40), n_boot=500)
    assert got["quality"] == "level"
    assert -0.02 < got["metrics"]["ndcg@8"]["lo"] <= 0


def test_a_loss_of_more_than_the_margin_not_ruled_out_keeps_the_base():
    got = ms.swap_rule(rows_with([0.3, -0.3] * 5), n_boot=500)
    assert got["quality"] == "keep" and not got["checks"]["loss_ruled_out"]


def test_a_gain_with_a_clear_recall_loss_keeps_the_base():
    got = ms.swap_rule(rows_with([0.05] * 20, recall=(0.6, 0.4)), n_boot=500)
    assert got["checks"]["gain"] and not got["checks"]["recall_not_worse"]
    assert got["quality"] == "keep"


def test_unjudged_lists_give_no_verdict():
    got = ms.swap_rule(rows_with([0.05] * 20, judged=(1.0, 0.9)), n_boot=500)
    assert not got["checks"]["judged"] and got["quality"] == "not judged"


def test_only_passage_questions_count_and_each_set_is_reported():
    rows = rows_with([0.05] * 10) + [row("h1", 0.5, 0.4, group="holdout")]
    rows += [row("r1", 0.0, 1.0, kind="roster")]
    got = ms.swap_rule(rows, n_boot=200)
    assert got["metrics"]["ndcg@8"]["n"] == 11
    assert got["by_set"]["dev"]["ndcg@8"]["n"] == 10
    assert got["by_set"]["holdout"]["ndcg@8"]["diff"] == pytest.approx(-0.1)
    assert got["counts"] == {"better": 10, "worse": 1, "same": 0}


# ── the yes/no audit ─────────────────────────────────────────────────────────


def label(qid, unit, grade):
    return {"qid": qid, "unit": unit, "grade": grade, "source": "grader"}


def test_yes_and_no_correct_only_the_line_they_answer():
    grader = [label("q", "a", 1), label("q", "b", 2), label("q", "c", 2), label("q", "d", 0)]
    answers = [
        {"qid": "q", "unit": "a", "yes": True},  # the grader missed an answer
        {"qid": "q", "unit": "b", "yes": False},  # the grader was too generous
        {"qid": "q", "unit": "c", "yes": True},
        {"qid": "q", "unit": "d", "yes": False},  # "no" doesn't say 0 or 1: the grade stays
    ]
    got = {r["unit"]: (r["grade"], r["source"]) for r in ms.with_answers(grader, answers)}
    assert got == {
        "a": (2, "maintainer"),
        "b": (1, "maintainer"),
        "c": (2, "maintainer"),
        "d": (0, "maintainer"),
    }


def test_the_last_answer_counts_and_a_skip_withdraws_it():
    grader = [label("q", "a", 1), label("q", "b", 1)]
    answers = [
        {"qid": "q", "unit": "a", "yes": False},
        {"qid": "q", "unit": "a", "yes": True},
        {"qid": "q", "unit": "b", "yes": True},
        {"qid": "q", "unit": "b", "skip": True},
    ]
    got = {r["unit"]: r["grade"] for r in ms.with_answers(grader, answers)}
    assert got == {"a": 2, "b": 1}


def test_audit_read_out_counts_agreement_on_each_side():
    grader = [label("q", "a", 2), label("q", "b", 0), label("q", "c", 2)]
    answers = [
        {"qid": "q", "unit": "a", "yes": True},
        {"qid": "q", "unit": "b", "yes": True},
        {"qid": "q", "unit": "c", "yes": False},
    ]
    sides = {"promoted": {("q", "a"), ("q", "b")}, "demoted": {("q", "c")}}
    got = ms.audit_readout(grader, answers, sides)
    assert got["promoted"] == {"n": 2, "yes": 2, "grader_yes": 1, "agree": 1}
    assert got["demoted"] == {"n": 1, "yes": 0, "grader_yes": 1, "agree": 0}


def test_open_items_are_the_ones_never_answered():
    items = [("q", "a"), ("q", "b")]
    assert ms.open_items(items, [{"qid": "q", "unit": "a", "skip": True}]) == [("q", "b")]


def test_the_sample_takes_half_from_each_side_and_nothing_already_audited():
    rows = [
        {"qid": f"q{i}", "lists": {D1: [f"x{i}", f"o{i}"], D2: [f"x{i}", f"n{i}"]}}
        for i in range(20)
    ]
    questions = {f"q{i}": {"kind": "passage"} for i in range(20)}
    grader = [label(f"q{i}", u, i % 3) for i in range(20) for u in (f"x{i}", f"o{i}", f"n{i}")]
    items = ms.draw_items(rows, questions, grader, exclude={("q0", "n0")}, n=10, seed=1)
    assert len(items) == len(set(items)) == 10 and ("q0", "n0") not in items
    assert sum(u.startswith("n") for _, u in items) == 5
    assert not any(u.startswith("x") for _, u in items)
    assert items == ms.draw_items(rows, questions, grader, exclude={("q0", "n0")}, n=10, seed=1)


# ── latency ──────────────────────────────────────────────────────────────────


def test_latency_pairs_the_two_models_question_by_question():
    def s(qid, model, ms_, retries=None):
        return {"qid": qid, "pool": "fu40", "model": model, "ms": [ms_], "retries": retries or {}}

    rows = [
        s("a", "gemini-decision-1", 400),
        s("a", "gemini-decision-2", 300),
        s("b", "gemini-decision-1", 500),
        s("b", "gemini-decision-2", 350, {"503": 2}),
        s("c", "gemini-decision-1", 9000),  # no pair: left out
    ]
    got = ms.latency(rows, n_boot=200)
    assert got["n"] == 2
    assert got["gemini-decision-1"]["p50"] == 400 and got["gemini-decision-2"]["max"] == 350
    assert got["median_diff"]["point"] == -125
    assert got["retries"] == {"gemini-decision-1": {}, "gemini-decision-2": {"503": 2}}


# ── refusing to score early ──────────────────────────────────────────────────


def test_scoring_refuses_while_audit_items_are_open(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ms, "prereg_commits", lambda: {"preregistration-v7.md": "abc"})
    items = tmp_path / "items.json"
    items.write_text(json.dumps({"items": [["q", "a"]]}), encoding="utf-8")
    argv = ["score", "--items", str(items), "--answers", str(tmp_path / "none.jsonl")]
    argv += ["--out", str(tmp_path / "out")]
    assert ms.main(argv) == 2
    assert "1 of 1 audit items" in capsys.readouterr().out
    assert not (tmp_path / "out").exists()


# ── drawing the audit ────────────────────────────────────────────────────────


def _draw_setup(tmp_path, monkeypatch, graded):
    run = tmp_path / "run"
    run.mkdir()
    line = {"qid": "q", "lists": {D1: ["x", "old"], D2: ["x", "new"]}}
    (run / "lists.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")
    monkeypatch.setattr(ms, "_questions", lambda: {"q": {"kind": "passage"}})
    monkeypatch.setattr(ms, "_labels", lambda audits: [label("q", u, 1) for u in graded])
    monkeypatch.setattr(ms, "EARLIER_ROUNDS", ())
    items = tmp_path / "items.json"
    return ["draw", "--run", f"dev={run}", "--items", str(items)], items


def test_the_draw_refuses_while_a_disagreeing_pair_is_ungraded(tmp_path, monkeypatch, capsys):
    argv, items = _draw_setup(tmp_path, monkeypatch, graded=("x", "old"))
    assert ms.main(argv) == 2 and not items.exists()
    assert "1 pairs in the top 8s are not graded yet" in capsys.readouterr().out


def test_a_drawn_sample_is_frozen_and_names_no_side_or_grade(tmp_path, monkeypatch):
    argv, items = _draw_setup(tmp_path, monkeypatch, graded=("x", "old", "new"))
    assert ms.main(argv) == 0
    first = items.read_text(encoding="utf-8")
    assert sorted(json.loads(first)["items"]) == [["q", "new"], ["q", "old"]]
    assert "promoted" not in first and "grade" not in first
    assert ms.main(argv) == 2 and items.read_text(encoding="utf-8") == first
