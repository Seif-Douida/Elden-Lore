"""Maintainer's blind audit (eval/audit.py): sample, CLI loop, agreement, merge."""

import json
from collections import Counter

import pytest

from eval.audit import (
    AUDIT,
    EARLIER_AUDITS,
    N_AUDIT,
    agreement,
    answer_row,
    audited,
    last_actions,
    latest,
    merged,
    next_open,
    passage,
    render,
    run_audit,
    sample,
    yes_no_row,
)
from eval.grade import TEXT_CAP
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


def test_a_second_round_never_draws_a_unit_already_audited():
    rows = qrels(100, 30, 10)
    grades = {(r["qid"], r["unit"]): r["grade"] for r in rows}
    first = sample(rows, n=15, seed=1)
    second = sample(rows, n=15, seed=1, exclude=set(first))
    assert not set(first) & set(second)
    assert Counter(grades[p] for p in second) == {0: 5, 1: 5, 2: 5}
    assert second == sample(rows, n=15, seed=1, exclude=set(first))


def test_audited_reads_every_pair_shown_in_earlier_rounds_skips_included(tmp_path):
    a, b = tmp_path / "r1.jsonl", tmp_path / "r2.jsonl"
    a.write_text(
        json.dumps(answer_row(("q1", "u1"), 2)) + "\n" + json.dumps(answer_row(("q1", "u2"), None)),
        encoding="utf-8",
    )
    b.write_text(json.dumps(answer_row(("q2", "u3"), 0)) + "\n", encoding="utf-8")
    assert audited([a, b, tmp_path / "missing.jsonl"]) == {("q1", "u1"), ("q1", "u2"), ("q2", "u3")}


def test_round_two_has_its_own_file_and_skips_round_one():
    # pre-registration, amendment 1: round 1 (200, G failed) stays untouched as a record
    assert AUDIT.name == "v2_audit2.jsonl" and N_AUDIT == 100
    assert EARLIER_AUDITS == (AUDIT.with_name("v2_audit.jsonl"),)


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


ITEMS = [("q1", "a"), ("q1", "b"), ("q2", "c"), ("q3", "d")]


def test_next_open_goes_to_the_next_unanswered_item():
    assert next_open(ITEMS, {("q1", "a"), ("q1", "b")}, start=1) == 2


def test_next_open_wraps_round_to_an_earlier_unanswered_item():
    # re-answering near the end after going back: the item left open earlier comes next
    assert next_open(ITEMS, {("q1", "a"), ("q2", "c"), ("q3", "d")}, start=3) == 1


def test_next_open_is_the_end_once_every_item_is_answered():
    assert next_open(ITEMS, set(ITEMS), start=0) == len(ITEMS)


def test_answer_row_records_a_grade_or_a_skip():
    graded, skipped = answer_row(("q1", "a"), 2), answer_row(("q1", "a"), None)
    assert (graded["qid"], graded["unit"], graded["grade"]) == ("q1", "a", 2)
    assert "skip" not in graded and graded["at"].endswith("+00:00")
    assert skipped["skip"] is True and "grade" not in skipped
    assert latest([graded, skipped]) == {}  # a later skip withdraws the grade


def test_last_actions_keep_the_latest_answer_including_a_skip():
    rows = [answer_row(("q1", "a"), 2), answer_row(("q1", "b"), None), answer_row(("q1", "a"), 0)]
    assert last_actions(rows) == {("q1", "a"): 0, ("q1", "b"): "skip"}


def test_passage_is_what_the_grader_saw():
    long = build_units(
        [{"url": "https://w/X", "title": "X", "section_heading": "S", "raw_text": "w " * TEXT_CAP}]
    )
    uid = long.unit_of("https://w/X", "S")
    p = passage(long[uid])
    assert p["text"] == long[uid].text[:TEXT_CAP] + " [truncated]"
    assert (p["title"], p["path"], p["section"], p["url"]) == ("X", "-", "S", "https://w/X")
    assert passage(UNITS[UID])["path"] == "Bosses"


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


def test_the_report_pools_another_rounds_answers(tmp_path, capsys):
    from eval.audit import main

    rows = qrels(3, 3, 3)
    q, a, b = tmp_path / "qrels.jsonl", tmp_path / "r1.jsonl", tmp_path / "r2.jsonl"
    q.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    for path, part in ((a, rows[:4]), (b, rows[4:])):
        answers = [answer_row((r["qid"], r["unit"]), r["grade"]) for r in part]
        path.write_text("".join(json.dumps(x) + "\n" for x in answers), encoding="utf-8")

    main(["--report", "--qrels", str(q), "--out", str(a)])
    assert json.loads(capsys.readouterr().out)["n"] == 4
    main(["--report", "--qrels", str(q), "--out", str(a), "--also", str(b)])
    assert json.loads(capsys.readouterr().out)["n"] == 9


def test_merged_labels_take_the_maintainers_grade():
    rows = [label("q", "a", 2), label("q", "b", 1)]
    out = merged(rows, [{"qid": "q", "unit": "b", "grade": 0}])
    b = next(r for r in out if r["unit"] == "b")
    assert (b["grade"], b["source"], b["grader_grade"]) == (0, "maintainer", 1)
    assert next(r for r in out if r["unit"] == "a")["source"] == "grader"


# ── a second corpus (M4): spot audit of new units only ───────────────────────


def test_sample_only_new_units():
    rows = qrels(30, 30, 30)  # units u0..u89, a third of each grade
    grades = {(r["qid"], r["unit"]): r["grade"] for r in rows}
    old = {f"u{i}" for i in range(0, 90, 2)}  # every even unit was in the old corpus
    picked = sample(rows, n=12, seed=1, old_units=old)
    assert not {u for _, u in picked} & old
    assert Counter(grades[p] for p in picked) == {0: 4, 1: 4, 2: 4}


def test_cli_screen_shows_the_instructions():
    from eval.grade import INSTRUCTIONS

    text = render({"id": "q", "question": "What does she drop?"}, UNITS[UID], 1, 60)
    assert INSTRUCTIONS in text


def test_only_new_units_reads_the_old_payloads(tmp_path, monkeypatch, capsys):
    from eval import audit

    def payloads(name, texts):
        rows = [
            {"url": f"https://w/{i}", "section_heading": "S", "raw_text": t, "title": "T"}
            for i, t in enumerate(texts)
        ]
        path = tmp_path / name
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return path, build_units(rows)

    old, _ = payloads("old.jsonl", ["kept text", "dropped text"])
    new, units = payloads("new.jsonl", ["kept text", "brand new text"])
    labels = tmp_path / "v2_m4.jsonl"
    labels.write_text(
        "".join(
            json.dumps(label("q1", units.unit_of(f"https://w/{i}", "S"), 1)) + "\n" for i in (0, 1)
        ),
        encoding="utf-8",
    )
    qset = tmp_path / "set.json"
    qset.write_text(
        json.dumps({"questions": [{"id": "q1", "question": "Where?"}]}), encoding="utf-8"
    )
    monkeypatch.setattr("builtins.input", lambda _prompt="": "q")
    argv = ["--qrels", str(labels), "--payloads", str(new), "--set", str(qset), "--n", "5"]
    argv += ["--only-new-units", str(old), "--out", str(tmp_path / "audit.jsonl")]
    argv += ["--exclude", str(tmp_path / "no_earlier_round.jsonl")]
    assert audit.main(argv) == 0
    out = capsys.readouterr().out
    assert "==== 1 / 1 " in out and "brand new text" in out and "kept text" not in out


def test_sample_draws_only_the_given_pairs():
    rows = qrels(30, 30, 30)
    grades = {(r["qid"], r["unit"]): r["grade"] for r in rows}
    allowed = {(r["qid"], r["unit"]) for r in rows if int(r["unit"][1:]) % 3 == 0}
    picked = sample(rows, n=9, seed=1, only=allowed)
    assert set(picked) <= allowed
    assert Counter(grades[p] for p in picked) == {0: 3, 1: 3, 2: 3}


def test_an_items_file_replaces_the_draw_and_keeps_its_order(tmp_path, monkeypatch, capsys):
    from eval import audit

    rows = [
        {"url": f"https://w/{i}", "section_heading": "S", "raw_text": f"text {i}", "title": "T"}
        for i in range(3)
    ]
    payloads = tmp_path / "payloads.jsonl"
    payloads.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    units = build_units(rows)
    uid = [units.unit_of(f"https://w/{i}", "S") for i in range(3)]
    labels = tmp_path / "labels.jsonl"
    labels.write_text("".join(json.dumps(label("q1", u, 1)) + "\n" for u in uid), encoding="utf-8")
    items = tmp_path / "items.json"
    items.write_text(json.dumps({"items": [["q1", uid[2]], ["q1", uid[0]]]}), encoding="utf-8")
    qset = tmp_path / "set.json"
    qset.write_text(
        json.dumps({"questions": [{"id": "q1", "question": "Where?"}]}), encoding="utf-8"
    )
    answers = iter(["2", "q"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    argv = ["--qrels", str(labels), "--payloads", str(payloads), "--set", str(qset)]
    argv += ["--items", str(items), "--out", str(tmp_path / "audit.jsonl")]
    assert audit.main(argv) == 0
    out = capsys.readouterr().out
    assert "==== 1 / 2 " in out and "text 2" in out and "text 1" not in out
    saved = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text().splitlines()]
    assert [(r["unit"], r["grade"]) for r in saved] == [(uid[2], 2)]


def test_the_report_reads_labels_from_several_qrels_files(tmp_path, capsys):
    from eval import audit

    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text(json.dumps(label("q1", "u1", 2)) + "\n", encoding="utf-8")
    b.write_text(json.dumps(label("q1", "u2", 0)) + "\n", encoding="utf-8")
    out = tmp_path / "audit.jsonl"
    out.write_text(
        "".join(
            json.dumps(answer_row(p, g)) + "\n" for p, g in ((("q1", "u1"), 2), (("q1", "u2"), 0))
        ),
        encoding="utf-8",
    )
    assert audit.main(["--qrels", str(a), "--qrels", str(b), "--out", str(out), "--report"]) == 0
    assert json.loads(capsys.readouterr().out)["n"] == 2


# ── v6: two runs, two corpora (the holdout audit) ────────────────────────────

PASSAGE = {"id": "q1", "question": "Where?", "kind": "passage"}


def _lists(qid, arm, units):
    return {"qid": qid, "lists": {arm: list(units)}}


def test_discordant_pairs_are_the_units_in_exactly_one_top_8():
    from eval.audit import discordant_pairs

    base = [_lists("q1", "boost_actual", ["a", "b", "c", *[f"x{i}" for i in range(5)], "late"])]
    new = [_lists("q1", "rr", ["b", "c", "d", *[f"x{i}" for i in range(5)], "a"])]
    pairs = discordant_pairs(base, "boost_actual", new, "rr", {"q1": PASSAGE})
    # "a" is 9th in the new list and "late" 9th in the base list: neither is in that top 8
    assert pairs == {("q1", "a"): "base", ("q1", "d"): "new"}


def test_discordant_pairs_skip_other_questions_and_read_the_named_arms():
    from eval.audit import discordant_pairs

    questions = {
        "q1": PASSAGE,
        "r1": {"id": "r1", "question": "List?", "kind": "roster"},
        "q2": {**PASSAGE, "id": "q2"},
    }
    base = [
        {"qid": "q1", "lists": {"boost_actual": ["a"], "rr": ["z"]}},
        _lists("r1", "boost_actual", ["a"]),
        _lists("q2", "boost_actual", ["a"]),  # q2 is in the base run only
    ]
    new = [_lists("q1", "rr", ["b"]), _lists("r1", "rr", ["b"])]
    pairs = discordant_pairs(base, "boost_actual", new, "rr", questions)
    assert pairs == {("q1", "a"): "base", ("q1", "b"): "new"}


def test_the_sample_is_seeded():
    rows = qrels(30, 30, 30)
    allowed = {(r["qid"], r["unit"]) for r in rows}
    assert sample(rows, n=12, seed=7, only=allowed) == sample(rows, n=12, seed=7, only=allowed)
    assert sample(rows, n=12, seed=7, only=allowed) != sample(rows, n=12, seed=8, only=allowed)


def test_cli_two_runs_draw_discordant_pairs_and_show_each_from_its_own_corpus(
    tmp_path, monkeypatch, capsys
):
    """A pair is rendered from the corpus of the run that listed it: the new run's unit also
    exists in the base corpus with older text, and the screen shows the new corpus' text."""
    from eval import audit

    def payloads(name, rows):
        path = tmp_path / name
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return path, build_units(rows)

    row = lambda url, text: {"url": url, "section_heading": "S", "raw_text": text, "title": "T"}  # noqa: E731
    base_p, base_u = payloads(
        "base.jsonl",
        [
            row("https://w/old", "base only text"),
            row("https://w/both", "shared"),
            row("https://w/new", "stale base text"),
        ],
    )
    new_p, new_u = payloads(
        "new.jsonl", [row("https://w/both", "shared"), row("https://w/new", "fresh new text")]
    )
    old_id, both_id = base_u.unit_of("https://w/old", "S"), base_u.unit_of("https://w/both", "S")
    new_id = new_u.unit_of("https://w/new", "S")
    base_lists = tmp_path / "base_lists.jsonl"
    base_lists.write_text(json.dumps(_lists("q1", "boost_actual", [old_id, both_id])) + "\n")
    new_lists = tmp_path / "new_lists.jsonl"
    new_lists.write_text(json.dumps(_lists("q1", "rr", [both_id, new_id])) + "\n")
    labels = tmp_path / "holdout1.jsonl"
    labels.write_text(
        "".join(
            json.dumps(label("q1", u, g)) + "\n"
            for u, g in ((old_id, 0), (both_id, 2), (new_id, 1))
        ),
        encoding="utf-8",
    )
    qset = tmp_path / "holdout.json"
    qset.write_text(json.dumps({"questions": [PASSAGE]}), encoding="utf-8")
    answers = iter(["1", "q"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    argv = ["--qrels", str(labels), "--set", str(qset), "--seed", "5"]
    argv += ["--base-lists", str(base_lists), "--base-payloads", str(base_p)]
    argv += ["--new-lists", str(new_lists), "--new-arm", "rr", "--new-payloads", str(new_p)]
    argv += ["--out", str(tmp_path / "holdout1_audit.jsonl")]
    assert audit.main(argv) == 0

    out = capsys.readouterr().out
    assert "==== 1 / 2 " in out and "==== 2 / 2 " in out
    assert "base only text" in out and "fresh new text" in out
    assert "stale base text" not in out and "shared" not in out
    expected = sample(
        [label("q1", u, g) for u, g in ((old_id, 0), (both_id, 2), (new_id, 1))],
        n=100,
        seed=5,
        only={("q1", old_id), ("q1", new_id)},
    )
    saved = [
        json.loads(line) for line in (tmp_path / "holdout1_audit.jsonl").read_text().splitlines()
    ]
    assert [(r["qid"], r["unit"]) for r in saved] == expected[:1]


def test_cli_two_runs_need_both_lists_and_payloads(tmp_path, capsys):
    from eval import audit

    argv = ["--base-lists", str(tmp_path / "b.jsonl"), "--out", str(tmp_path / "a.jsonl")]
    assert audit.main(argv) == 2
    assert "--new-lists" in capsys.readouterr().out


def test_a_yes_no_answer_is_recorded_and_shown_on_going_back():
    a, b, c = ("q1", "a"), ("q1", "b"), ("q1", "c")
    rows = [yes_no_row(a, True), yes_no_row(b, False), yes_no_row(c, None)]
    assert [r.get("yes") for r in rows] == [True, False, None]
    assert rows[2]["skip"] is True and not any("grade" in r for r in rows)
    assert last_actions(rows) == {a: "yes", b: "no", c: "skip"}
