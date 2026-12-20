"""Blind dev audit of the decision-model arm (eval/dm_audit.py): which pairs decide the gain,
and the frozen, side-balanced, grade-stratified sample the audit tools read."""

import json
from collections import Counter

import pytest

from eval.dm_audit import disagreements, draw, main


def lists_row(qid, base, *arms):
    names = ["rr_fu80_dmyes_p0_actual", "rr_f40_dmyes_p0_actual"]
    return {"qid": qid, "lists": {"boost_actual": base, **dict(zip(names, arms, strict=False))}}


def test_disagreements_split_promoted_and_demoted_pairs():
    row = lists_row("q1", ["a", "b", "c", "x"], ["a", "d", "b", "y"], ["e", "a", "b", "c"])
    sides = disagreements([row], arms=["rr_fu80_dmyes_p0_actual", "rr_f40_dmyes_p0_actual"], k=3)
    # production top 3 = a b c; fu80 top 3 = a d b; f40 top 3 = e a b
    assert sides["promoted"] == {("q1", "d"), ("q1", "e")}
    assert sides["demoted"] == {("q1", "c")}


def test_a_pair_in_both_top_lists_is_not_drawn():
    row = lists_row("q1", ["a", "b"], ["b", "a"])
    sides = disagreements([row], arms=["rr_fu80_dmyes_p0_actual"], k=2)
    assert sides == {"promoted": set(), "demoted": set()}


def grader_rows(pairs, grade_of):
    return [{"qid": q, "unit": u, "grade": grade_of(u), "source": "grader"} for q, u in pairs]


def test_draw_takes_half_from_each_side_stratified_by_grade():
    promoted = {(f"q{i % 5}", f"p{i}") for i in range(60)}
    demoted = {(f"q{i % 5}", f"d{i}") for i in range(60)}
    rows = grader_rows(promoted | demoted, lambda u: int(u[1:]) % 3)
    grades = {(r["qid"], r["unit"]): r["grade"] for r in rows}
    picked = draw(rows, {"promoted": promoted, "demoted": demoted}, n=12, seed=1)
    assert len(picked) == len(set(picked)) == 12
    assert len(set(picked) & promoted) == len(set(picked) & demoted) == 6
    for side in (promoted, demoted):
        assert Counter(grades[p] for p in picked if p in side) == {0: 2, 1: 2, 2: 2}


def test_draw_skips_pairs_the_maintainer_already_graded():
    promoted = {("q1", f"p{i}") for i in range(10)}
    demoted = {("q1", f"d{i}") for i in range(10)}
    rows = grader_rows(promoted | demoted, lambda u: 1)
    seen = {("q1", "p0"), ("q1", "d0")}
    picked = draw(rows, {"promoted": promoted, "demoted": demoted}, n=20, seed=1, exclude=seen)
    assert len(picked) == 18 and not set(picked) & seen


def test_draw_is_fixed_by_the_seed_and_mixes_the_sides():
    promoted = {("q1", f"p{i}") for i in range(30)}
    demoted = {("q1", f"d{i}") for i in range(30)}
    rows = grader_rows(promoted | demoted, lambda u: int(u[1:]) % 3)
    sides = {"promoted": promoted, "demoted": demoted}
    first = draw(rows, sides, n=20, seed=7)
    assert first == draw(rows, sides, n=20, seed=7)
    halves = {first[i][1][0] for i in range(10)}
    assert halves == {"p", "d"}  # not all of one side first


@pytest.fixture
def dm_run(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    rows = [lists_row(f"q{j}", [f"a{j}", f"b{j}"], [f"c{j}", f"a{j}"]) for j in range(4)]
    (run / "lists.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    labels = tmp_path / "labels.jsonl"
    pairs = [(f"q{j}", f"{x}{j}") for j in range(4) for x in "abc"]
    labels.write_text(
        "".join(json.dumps(r) + "\n" for r in grader_rows(pairs, lambda u: 2)), "utf-8"
    )
    return run, labels


def test_main_writes_a_blind_items_file_and_never_overwrites_it(dm_run, tmp_path):
    run, labels = dm_run
    out = tmp_path / "items.json"
    argv = ["--run", str(run), "--qrels", str(labels), "--arms", "rr_fu80_dmyes_p0_actual"]
    argv += ["--k", "2", "--n", "8", "--out", str(out), "--exclude", str(tmp_path / "none.jsonl")]
    assert main(argv) == 0
    saved = json.loads(out.read_text("utf-8"))
    assert sorted(map(tuple, saved["items"])) == sorted(
        [(f"q{j}", f"c{j}") for j in range(4)] + [(f"q{j}", f"b{j}") for j in range(4)]
    )
    text = out.read_text("utf-8")
    assert "promoted" not in text and "demoted" not in text and '"grade' not in text
    with pytest.raises(SystemExit):
        main(argv)


# ── the read-out (design addendum, fixed before the draw) ────────────────────

from eval.dm_audit import (  # noqa: E402
    bias,
    cells,
    corrected,
    corrected_gain,
    diffs,
    grade_mix,
    plain,
    verdict,
)

SIDES_1 = {"promoted": {("q1", "p1"), ("q1", "p2")}, "demoted": {("q1", "d1"), ("q1", "d2")}}


def test_cells_group_the_maintainers_grades_by_side_and_grader_grade():
    grader = {("q1", "p1"): 2, ("q1", "p2"): 2, ("q1", "d1"): 0, ("q1", "d2"): 1}
    audited = {("q1", "p1"): 1, ("q1", "p2"): 2, ("q1", "d1"): 1}
    got = cells(audited, SIDES_1, grader)
    assert got[("promoted", 2)] == [1, 2]
    assert got[("demoted", 0)] == [1]
    assert got[("demoted", 1)] == [] and got[("promoted", 0)] == []


def test_corrected_uses_the_cell_mean_keeps_exact_grades_and_empty_cells():
    grades = {"q1": {"p1": 2, "p2": 2, "d1": 0, "d2": 1, "x": 2}}
    grader = {("q1", u): g for u, g in grades["q1"].items()}
    means = {("promoted", 2): 1.5, ("demoted", 0): 1.0, ("demoted", 1): None}
    exact = {("q1", "p1")}  # the maintainer's own grade stays
    got = corrected(grades, SIDES_1, grader, means, exact)["q1"]
    assert got == {"p1": 2, "p2": 1.5, "d1": 1.0, "d2": 1, "x": 2}
    assert grades["q1"]["p2"] == 2  # input untouched


def test_diffs_are_ndcg_at_k_of_the_arm_minus_production_per_question():
    rows = [lists_row("q1", ["d1", "x"], ["p1", "x"]), lists_row("q2", ["a"], ["b"])]
    grades = {"q1": {"p1": 2, "d1": 0, "x": 1}, "q2": {}}
    got = diffs(rows, grades, "rr_fu80_dmyes_p0_actual", k=2)
    assert list(got) == ["q1"]  # q2 has nothing relevant: nDCG undefined
    assert got["q1"] > 0


def test_grade_mix_is_each_sides_share_of_grader_grades():
    grader = {("q1", "p1"): 2, ("q1", "p2"): 0, ("q1", "d1"): 0, ("q1", "d2"): 0}
    mix = grade_mix(SIDES_1, grader)
    assert mix["promoted"] == {0: 0.5, 1: 0.0, 2: 0.5}
    assert mix["demoted"] == {0: 1.0, 1: 0.0, 2: 0.0}


def test_bias_is_positive_when_the_grader_overrates_promoted_sections():
    c = {(s, g): [] for s in ("promoted", "demoted") for g in (0, 1, 2)}
    c[("promoted", 2)] = [1, 1]  # grader said 2, maintainer 1
    c[("demoted", 2)] = [2, 2]  # agreement
    mix = {s: {0: 0.0, 1: 0.0, 2: 1.0} for s in ("promoted", "demoted")}
    assert bias(c, mix) == pytest.approx(1.0)
    assert plain(c, mix) == {"promoted": pytest.approx(1.0), "demoted": pytest.approx(2.0)}


def test_bias_weights_cells_by_the_sides_grade_mix():
    c = {(s, g): [] for s in ("promoted", "demoted") for g in (0, 1, 2)}
    c[("promoted", 0)] = [0]  # agree
    c[("promoted", 2)] = [0]  # overrated by 2
    c[("demoted", 0)] = [0]
    mix = {"promoted": {0: 0.75, 1: 0.0, 2: 0.25}, "demoted": {0: 1.0, 1: 0.0, 2: 0.0}}
    assert bias(c, mix) == pytest.approx(0.5)


def test_corrected_gain_shrinks_when_promoted_sections_are_overrated():
    rows = [lists_row(f"q{i}", [f"d{i}", f"x{i}"], [f"p{i}", f"x{i}"]) for i in range(6)]
    grades = {f"q{i}": {f"p{i}": 2, f"d{i}": 0, f"x{i}": 1} for i in range(6)}
    grader = {(q, u): g for q, gs in grades.items() for u, g in gs.items()}
    sides = disagreements(rows, arms=["rr_fu80_dmyes_p0_actual"], k=2)
    arm = "rr_fu80_dmyes_p0_actual"
    agree = cells({("q0", "p0"): 2, ("q0", "d0"): 0}, sides, grader)
    flat = cells({("q0", "p0"): 0, ("q0", "d0"): 0}, sides, grader)
    plain_gain = sum(diffs(rows, grades, arm, k=2).values()) / 6
    same = corrected_gain(rows, grades, sides, grader, agree, set(), arm, k=2, n_boot=200)
    gone = corrected_gain(rows, grades, sides, grader, flat, set(), arm, k=2, n_boot=200)
    assert same[0] == pytest.approx(plain_gain)
    assert gone[0] < same[0]
    assert same[1] <= same[0] <= same[2]


def test_the_gain_holds_only_above_zero_and_the_cross_encoder():
    assert verdict((0.20, 0.10, 0.30)) == "holds"
    assert verdict((0.20, -0.01, 0.30)) == "does not hold"
    assert verdict((0.08, 0.02, 0.12)) == "does not hold"  # below +0.088


def test_report_writes_the_read_out_to_the_run(dm_run, tmp_path):
    run, labels = dm_run  # production a b, DM c a: c promoted, b demoted; all graded 2
    items = tmp_path / "items.json"
    items.write_text(json.dumps({"items": [["q0", "c0"], ["q0", "b0"]]}), "utf-8")
    answers = tmp_path / "answers.jsonl"
    answers.write_text(
        json.dumps({"qid": "q0", "unit": "c0", "grade": 0})
        + "\n"
        + json.dumps({"qid": "q0", "unit": "b0", "grade": 2})
        + "\n",
        "utf-8",
    )
    argv = ["--report", "--run", str(run), "--qrels", str(labels), "--k", "2"]
    argv += ["--arms", "rr_fu80_dmyes_p0_actual", "--items", str(items)]
    argv += ["--answers", str(answers), "--audit", str(tmp_path / "none.jsonl"), "--n-boot", "50"]
    assert main(argv) == 0
    out = json.loads((run / "audit.json").read_text("utf-8"))
    assert out["n"] == 2
    assert out["bias"]["point"] == pytest.approx(2.0)  # promoted overrated by 2, demoted by 0
    arm = out["arms"]["rr_fu80_dmyes_p0_actual"]
    assert arm["grader"]["point"] == pytest.approx(0.0)
    assert arm["corrected"]["point"] < 0 and arm["verdict"] == "does not hold"
    assert "does not hold" in (run / "audit.md").read_text("utf-8")
