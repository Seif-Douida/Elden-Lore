"""Rule C (eval/change.py): a corpus change against the M5a baseline, on one label set."""

import json

import pytest

from eval.change import rule_c

BASE = {f"q{i}": (0.5, 0.40 + i / 100) for i in range(20)}  # qid → (recall@8, ndcg@8)


def rows(values, judged=1.0, dlc=(), intents=None):
    """Metrics rows of dev passage questions for the boost_actual arm."""
    return [
        {
            "qid": qid,
            "split": "dev",
            "kind": "passage",
            "tags": ["dlc"] if qid in dlc else [],
            "intent": (intents or {}).get(qid, "lore"),
            "metrics": {"boost_actual": {"recall@8": r, "ndcg@8": n, "judged@8": judged}},
        }
        for qid, (r, n) in values.items()
    ]


def shifted(d_recall, d_ndcg):
    """BASE with each question's change given by the two callables of its index."""
    return {q: (r + d_recall(i), n + d_ndcg(i)) for i, (q, (r, n)) in enumerate(BASE.items())}


def test_rule_c_passes():
    new = shifted(lambda i: 0.01, lambda i: 0.03)
    res = rule_c(rows(BASE), rows(new), n_boot=500)
    assert res["checks"] == {
        "not_worse": True,
        "no_drop": True,
        "slice_improves": True,
        "judged": True,
    }
    assert res["pass"] is True
    assert res["slice_significant"] is True
    nd = res["metrics"]["ndcg@8"]
    assert nd["diff"] == pytest.approx(0.03) and nd["new"] - nd["base"] == pytest.approx(0.03)
    assert nd["n"] == 20


def test_drop_over_0_02_fails():
    # Recall falls 0.03 on average but noisily: the CI still reaches 0, so only the
    # point-estimate margin catches it.
    new = shifted(lambda i: -0.16 if i % 2 else 0.10, lambda i: 0.03)
    res = rule_c(rows(BASE), rows(new), n_boot=500)
    assert res["metrics"]["recall@8"]["diff"] == pytest.approx(-0.03)
    assert res["checks"]["not_worse"] is True
    assert res["checks"]["no_drop"] is False
    assert res["pass"] is False


def test_low_judged_fails():
    new = shifted(lambda i: 0.01, lambda i: 0.03)
    res = rule_c(rows(BASE), rows(new, judged=0.9), n_boot=500)
    assert res["judged"] == {"base": pytest.approx(1.0), "new": pytest.approx(0.9)}
    assert res["checks"]["judged"] is False
    assert res["pass"] is False


def test_flat_slice_fails():
    res = rule_c(rows(BASE), rows(BASE), n_boot=500)
    assert res["checks"]["not_worse"] and res["checks"]["no_drop"]
    assert res["checks"]["slice_improves"] is False
    assert res["slice_significant"] is False
    assert res["pass"] is False


def test_only_dev_passage_questions_count():
    base, new = rows(BASE), rows(shifted(lambda i: 0.01, lambda i: 0.03))
    worse = {"q_test": (1.0, 1.0)}
    base += [{**r, "split": "test"} for r in rows(worse)]
    new += [{**r, "split": "test"} for r in rows({"q_test": (0.0, 0.0)})]
    res = rule_c(base, new, n_boot=500)
    assert res["metrics"]["ndcg@8"]["n"] == 20 and res["pass"] is True


def test_slices_by_intent_and_dlc_are_reported():
    intents = {q: ("location" if i < 5 else "lore") for i, q in enumerate(BASE)}
    dlc = {"q0", "q1", "q2"}
    new = shifted(lambda i: 0.0, lambda i: 0.10 if i < 5 else 0.0)
    res = rule_c(rows(BASE, dlc=dlc, intents=intents), rows(new, dlc=dlc, intents=intents), 500)
    assert res["slices"]["intent:location"]["n"] == 5
    assert res["slices"]["intent:location"]["diff"] == pytest.approx(0.10)
    assert res["slices"]["intent:lore"]["diff"] == pytest.approx(0.0)
    assert res["slices"]["dlc"]["n"] == 3 and res["slices"]["dlc"]["diff"] == pytest.approx(0.10)


def _jsonl(path, rows_):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows_), encoding="utf-8")
    return path


def test_grader_only_ignores_audits(tmp_path):
    from eval.change import label_grades

    qrels = _jsonl(
        tmp_path / "v2.jsonl", [{"qid": "q1", "unit": "a", "grade": 0, "source": "grader"}]
    )
    audit = _jsonl(tmp_path / "v2_audit2.jsonl", [{"qid": "q1", "unit": "a", "grade": 2}])
    assert label_grades([qrels], [audit]) == {"q1": {"a": 2}}
    assert label_grades([qrels], [audit], grader_only=True) == {"q1": {"a": 0}}


def test_cli_scores_both_runs_on_one_label_set(tmp_path, monkeypatch):
    from eval import change, score

    def git(*args):
        if args[0] == "ls-files":
            return args[-1]
        return "c0ffee" if args[0] in ("log", "rev-parse") else ""

    monkeypatch.setattr(score, "_git", git)
    questions = [
        {"id": f"q{i}", "question": "?", "split": "dev", "kind": "passage", "gold": {}}
        for i in range(4)
    ]
    qset = tmp_path / "set.json"
    qset.write_text(json.dumps({"questions": questions}), encoding="utf-8")
    base, new = tmp_path / "base", tmp_path / "new"
    for run, ranked in ((base, ["old", "good"]), (new, ["good", "new"])):
        run.mkdir()
        lines = [{"qid": f"q{i}", "lists": {"boost_actual": ranked}} for i in range(4)]
        _jsonl(run / "lists.jsonl", lines)
    labels = [
        {"qid": f"q{i}", "unit": u, "grade": g, "source": "grader"}
        for i in range(4)
        for u, g in (("old", 0), ("good", 2), ("new", 1))
    ]
    qrels = _jsonl(tmp_path / "v2.jsonl", labels)
    out = tmp_path / "change"
    argv = ["--base", str(base), "--new", str(new), "--set", str(qset), "--qrels", str(qrels)]
    argv += ["--audit", str(tmp_path / "no_audit.jsonl"), "--out", str(out)]
    assert change.main(argv) == 0

    result = json.loads((out / "change.json").read_text(encoding="utf-8"))
    assert result["labels"] == "audited"
    assert (
        result["rule_c"]["metrics"]["ndcg@8"]["new"] > result["rule_c"]["metrics"]["ndcg@8"]["base"]
    )
    assert result["prereg_commits"]["preregistration-v4.md"] == "c0ffee"
    assert sorted(result["inputs"]["label_files"]) == ["no_audit.jsonl", "v2.jsonl"]
    assert "Rule C" in (out / "change.md").read_text(encoding="utf-8")
