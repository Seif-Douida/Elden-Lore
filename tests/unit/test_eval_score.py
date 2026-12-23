"""Scoring (eval/score.py): pre-registration check, per-question metrics, verdicts, report."""

import hashlib
import json

import pytest

from eval.score import (
    PreregistrationError,
    h1_verdict,
    h2_verdict,
    h3_verdict,
    preregistration_commit,
    render_report,
    score_question,
    summarise,
)


def fake_git(tracked=True, dirty="", sha="abc123"):
    def git(*args):
        if args[0] == "ls-files":
            return "backend/eval/preregistration-v2.md" if tracked else ""
        if args[0] == "status":
            return dirty
        if args[0] == "log":
            return sha
        raise AssertionError(args)

    return git


def test_the_preregistration_must_be_committed():
    with pytest.raises(PreregistrationError, match="not committed"):
        preregistration_commit(git=fake_git(tracked=False))


def test_the_preregistration_must_be_unmodified():
    with pytest.raises(PreregistrationError, match="modified"):
        preregistration_commit(git=fake_git(dirty=" M backend/eval/preregistration-v2.md"))


def test_a_clean_preregistration_gives_its_commit():
    assert preregistration_commit(git=fake_git(sha="f00d")) == "f00d"


def test_every_preregistration_file_must_be_committed():
    from eval.score import preregistration_commits

    def git(*args):
        if args[0] == "ls-files":
            return "" if args[-1].endswith("v3.md") else args[-1]
        return ""

    with pytest.raises(PreregistrationError, match="preregistration-v3.md is not committed"):
        preregistration_commits(git=git)


def test_preregistration_commits_name_each_file():
    from eval.score import PREREG_FILES, preregistration_commits

    assert [f.rsplit("/", 1)[-1] for f in PREREG_FILES] == [
        "preregistration-v2.md",
        "preregistration-v3.md",
        "preregistration-v4.md",
        "preregistration-v5.md",
        "preregistration-v6.md",
        "preregistration-v7.md",
    ]

    def git(*args):
        if args[0] == "ls-files":
            return args[-1]
        if args[0] == "status":
            return ""
        return "sha-" + args[-1].rsplit("-", 1)[-1]

    assert preregistration_commits(git=git) == {
        "preregistration-v2.md": "sha-v2.md",
        "preregistration-v3.md": "sha-v3.md",
        "preregistration-v4.md": "sha-v4.md",
        "preregistration-v5.md": "sha-v5.md",
        "preregistration-v6.md": "sha-v6.md",
        "preregistration-v7.md": "sha-v7.md",
    }


def test_score_question_computes_every_metric_at_5_and_8():
    grades = {"a": 2, "b": 1}
    m = score_question({"boost_actual": ["a", "b", "x"], "vector": []}, grades)
    assert m["boost_actual"]["recall@5"] == 1.0
    assert m["boost_actual"]["precision@8"] == pytest.approx(2 / 3)
    assert m["boost_actual"]["mrr@8"] == 1.0
    assert m["boost_actual"]["judged@5"] == pytest.approx(2 / 3)
    assert m["vector"]["ndcg@8"] == 0.0 and m["vector"]["judged@8"] is None


@pytest.mark.parametrize(
    "lo, hi, verdict",
    [
        (0.01, 0.05, "helps"),
        (-0.015, -0.005, "hurts"),  # inside the margin but significantly worse
        (-0.03, -0.001, "hurts"),
        (-0.019, 0.02, "harmless"),
        (-0.05, 0.03, "inconclusive"),
    ],
)
def test_h2_verdicts_are_checked_in_order(lo, hi, verdict):
    assert h2_verdict(lo, hi) == verdict


def test_h1_and_h3_verdicts():
    assert h1_verdict(0.001) == "pass" and h1_verdict(0.0) == "fail"
    assert h3_verdict(0.01) == "reopen" and h3_verdict(-0.2) == "stands"


def row(qid, split, kind, lists_metrics, tags=()):
    return {"qid": qid, "split": split, "kind": kind, "tags": list(tags), "metrics": lists_metrics}


def metrics(ndcg, recall=0.5):
    return {
        "ndcg@8": ndcg,
        "recall@8": recall,
        "precision@8": 0.5,
        "mrr@8": 0.5,
        "judged@8": 1.0,
        "ndcg@5": ndcg,
        "recall@5": recall,
        "precision@5": 0.5,
        "mrr@5": 0.5,
        "judged@5": 1.0,
    }


def lists(vector, filters, boost, rerank):
    out = {"vector": metrics(vector)}
    for routing in ("actual", "oracle"):
        out[f"filters_{routing}"] = metrics(filters)
        out[f"boost_{routing}"] = metrics(boost)
        out[f"rerank_{routing}"] = metrics(rerank)
    return out


def test_summarise_judges_the_rules_on_dev_passage_questions_only():
    rows = [
        row("d1", "dev", "passage", lists(0.2, 0.5, 0.6, 0.4)),
        row("d2", "dev", "passage", lists(0.3, 0.6, 0.7, 0.5)),
        row("d3", "dev", "passage", lists(0.1, 0.4, 0.5, 0.3)),
        row("t1", "test", "passage", lists(0.9, 0.0, 0.0, 0.9)),  # must not move H1–H3
        row("r1", "dev", "roster", lists(0.9, 0.0, 0.0, 0.9)),
    ]
    s = summarise(rows, n_boot=500)
    h1, h2, h3 = s["rules"]["H1"], s["rules"]["H2"], s["rules"]["H3"]
    assert h1["n"] == 3 and h1["diff"] == pytest.approx(0.3)
    assert h1["verdict"] == "pass"
    assert h2["diff"] == pytest.approx(0.1) and h2["verdict"] == "helps"
    assert h3["verdict"] == "stands"
    assert s["slices"]["dev|passage"]["boost_actual"]["ndcg@8"]["n"] == 3
    assert "test|passage" in s["slices"] and "dev|roster" in s["slices"]


def test_summarise_lists_questions_without_an_answer_in_the_pool():
    no_answer = lists(0.2, 0.5, 0.6, 0.4)
    for m in no_answer.values():
        m["recall@8"] = None
        m["recall@5"] = None
    rows = [
        row("d1", "dev", "passage", lists(0.2, 0.5, 0.6, 0.4)),
        row("d2", "dev", "passage", no_answer),
    ]
    s = summarise(rows, n_boot=200)
    assert s["excluded"]["no_grade_2"] == ["d2"]
    assert s["slices"]["dev|passage"]["boost_actual"]["recall@8"]["n"] == 1


def test_g_is_judged_on_the_kappa_point_estimate():
    from eval.score import with_g

    assert with_g({"n": 100, "kappa": 0.60})["G"] == "pass"
    assert with_g({"n": 100, "kappa": 0.599})["G"] == "fail"
    assert "G" not in with_g({"n": 0})


def test_the_report_shows_an_earlier_audit_round_that_failed():
    rows = [row(f"d{i}", "dev", "passage", lists(0.1 * i, 0.5, 0.6, 0.4)) for i in range(1, 4)]
    s = summarise(rows, n_boot=200)
    s["grader"] = {"n": 100, "kappa": 0.71, "kappa_lo": 0.6, "kappa_hi": 0.8, "G": "pass"}
    s["grader_earlier"] = [
        {"file": "v2_audit.jsonl", "n": 200, "kappa": 0.587, "kappa_lo": 0.486, "kappa_hi": 0.68}
        | {"G": "fail"}
    ]
    s["prereg_commits"] = {"preregistration-v2.md": "a" * 40, "preregistration-v3.md": "b" * 40}
    text = render_report(s)
    assert "Earlier round `v2_audit.jsonl`: kappa 0.59 [0.49, 0.68] on 200" in text
    assert "**fail**" in text and "0.71" in text
    assert "preregistration-v2.md `aaaaaaa`, preregistration-v3.md `bbbbbbb`" in text


def test_the_report_rounds_agreement_per_grader_grade():
    rows = [row(f"d{i}", "dev", "passage", lists(0.1 * i, 0.5, 0.6, 0.4)) for i in range(1, 4)]
    s = summarise(rows, n_boot=200)
    s["grader"] = {
        "n": 100,
        "kappa": 0.71,
        "kappa_lo": 0.57,
        "kappa_hi": 0.82,
        "G": "pass",
        "raw_agreement": 0.73,
        "reweighted_agreement": 0.794,
        "per_grade": {"0": 0.8823529411764706, "1": 2 / 3, "2": None},
    }
    text = render_report(s)
    assert "per grader grade 0: 0.88, 1: 0.67, 2: n/a." in text
    assert "0.8823529411764706" not in text


def test_the_report_states_every_verdict():
    rows = [row(f"d{i}", "dev", "passage", lists(0.1 * i, 0.5, 0.6, 0.4)) for i in range(1, 4)]
    s = summarise(rows, n_boot=200)
    s["grader"] = {"n": 200, "kappa": 0.71, "kappa_lo": 0.6, "kappa_hi": 0.8, "G": "pass"}
    text = render_report(s)
    for word in ("H1", "H2", "H3", "pass", "helps", "stands", "0.71"):
        assert word in text


# ── a second corpus (M4): several label files, v4, scoring manifest ──────────


def _jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _graded(qid, unit, grade):
    return {"qid": qid, "unit": unit, "grade": grade, "source": "grader"}


def test_several_qrels_and_audits_merge_in_order(tmp_path):
    from eval.score import grades_of, load_labels

    v2 = _jsonl(tmp_path / "v2.jsonl", [_graded("q1", "a", 0), _graded("q1", "b", 1)])
    m4 = _jsonl(tmp_path / "v2_m4.jsonl", [_graded("q1", "c", 2), _graded("q2", "d", 1)])
    round2 = _jsonl(
        tmp_path / "v2_audit2.jsonl",
        [{"qid": "q1", "unit": "a", "grade": 2}, {"qid": "q1", "unit": "b", "grade": 0}],
    )
    spot = _jsonl(
        tmp_path / "v2_m4_audit.jsonl",
        [{"qid": "q1", "unit": "b", "grade": 1}, {"qid": "q2", "unit": "d", "skip": True}],
    )
    qrels_rows, audit_rows, labels = load_labels([v2, m4], [round2, spot])
    assert (len(qrels_rows), len(audit_rows), len(labels)) == (4, 4, 4)
    assert grades_of(labels) == {"q1": {"a": 2, "b": 1, "c": 2}, "q2": {"d": 1}}


def test_report_shows_self_consistency_kappa():
    rows = [row(f"d{i}", "dev", "passage", lists(0.1 * i, 0.5, 0.6, 0.4)) for i in range(1, 4)]
    s = summarise(rows, n_boot=200)
    s["self_consistency"] = [
        {"file": "v2_recheck.jsonl", "n": 395, "exact": 0.857, "kappa": 0.7851}
    ]
    text = render_report(s)
    assert (
        "Self-consistency `v2_recheck.jsonl`: quadratic kappa 0.79 (exact agreement 0.86) "
        "on 395 re-graded labels" in text
    )


def test_report_shows_a_spot_audit_without_a_rule():
    rows = [row(f"d{i}", "dev", "passage", lists(0.1 * i, 0.5, 0.6, 0.4)) for i in range(1, 4)]
    s = summarise(rows, n_boot=200)
    s["spot_audits"] = [
        {"file": "v2_m4_audit.jsonl", "n": 60, "kappa": 0.66, "kappa_lo": 0.5, "kappa_hi": 0.79}
    ]
    text = render_report(s)
    assert "Spot audit `v2_m4_audit.jsonl`: kappa 0.66 [0.50, 0.79] on 60 units" in text
    assert "no rule" in text


def test_manifest_records_label_file_hashes_and_scoring_commit(tmp_path):
    from eval.score import label_file_hashes, scoring_code

    present = tmp_path / "v2.jsonl"
    present.write_bytes(b'{"x": 1}\r\n')
    hashes = label_file_hashes([present, tmp_path / "v2_m4_audit.jsonl"])
    assert hashes == {
        "v2.jsonl": hashlib.sha256(b'{"x": 1}\n').hexdigest(),
        "v2_m4_audit.jsonl": None,
    }

    def git(*args):
        if args[0] == "rev-parse":
            return "c0ffee"
        if args[0] == "status":
            assert args[-1] == "backend/eval"
            return " M backend/eval/score.py"
        raise AssertionError(args)

    assert scoring_code(git) == {"sha": "c0ffee", "dirty": True}


def _clean_git(*args):
    if args[0] == "ls-files":
        return args[-1]
    if args[0] in ("log", "rev-parse"):
        return "c0ffee"
    return ""


def test_refuses_while_v4_is_uncommitted(tmp_path, monkeypatch, capsys):
    from eval import change, score

    def git(*args):
        if args[0] == "ls-files" and args[-1].endswith("v4.md"):
            return ""
        return _clean_git(*args)

    monkeypatch.setattr(score, "_git", git)
    assert score.main(["--run", str(tmp_path)]) == 2
    argv = ["--base", str(tmp_path), "--new", str(tmp_path), "--out", str(tmp_path / "c")]
    assert change.main(argv) == 2
    assert capsys.readouterr().out.count("preregistration-v4.md is not committed") == 2


def test_scores_into_out_and_records_every_label_file(tmp_path, monkeypatch):
    from eval import score

    monkeypatch.setattr(score, "_git", _clean_git)
    run = tmp_path / "run"
    run.mkdir()
    (run / "manifest.json").write_text(
        json.dumps({"routing": {"path": str(tmp_path / "no_routing.jsonl")}}), encoding="utf-8"
    )
    _jsonl(
        run / "lists.jsonl",
        [{"qid": "q1", "lists": {"vector": ["a", "c"], "boost_actual": ["c", "a"]}}],
    )
    qset = tmp_path / "set.json"
    question = {"id": "q1", "question": "?", "split": "dev", "kind": "passage", "gold": {}}
    qset.write_text(json.dumps({"questions": [question]}), encoding="utf-8")
    files = {
        "qrels": [
            _jsonl(tmp_path / "v2.jsonl", [_graded("q1", "a", 1)]),
            _jsonl(tmp_path / "v2_m4.jsonl", [_graded("q1", "c", 2)]),
        ],
        "audit": [_jsonl(tmp_path / "v2_audit2.jsonl", [{"qid": "q1", "unit": "a", "grade": 0}])],
        "spot-audit": [
            _jsonl(tmp_path / "v2_m4_audit.jsonl", [{"qid": "q1", "unit": "c", "grade": 2}])
        ],
        "earlier-audit": [
            _jsonl(tmp_path / "v2_audit.jsonl", [{"qid": "q1", "unit": "a", "grade": 1}])
        ],
        "recheck": [
            _jsonl(tmp_path / "v2_recheck.jsonl", [_graded("q1", "a", 1)]),
            _jsonl(tmp_path / "v2_m4_recheck.jsonl", [_graded("q1", "c", 2)]),
        ],
    }
    argv = ["--run", str(run), "--set", str(qset), "--out", str(tmp_path / "out"), "--no-ledger"]
    for flag, paths in files.items():
        for path in paths:
            argv += [f"--{flag}", str(path)]
    assert score.main(argv) == 0

    assert not (run / "summary.json").exists()
    summary = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert sorted(summary["inputs"]["label_files"]) == sorted(
        p.name for paths in files.values() for p in paths
    )
    assert summary["inputs"]["scoring_code"] == {"sha": "c0ffee", "dirty": False}
    assert summary["grader"]["n"] == 1 and summary["spot_audits"][0]["file"] == "v2_m4_audit.jsonl"
    assert [c["file"] for c in summary["self_consistency"]] == [
        "v2_recheck.jsonl",
        "v2_m4_recheck.jsonl",
    ]
    assert summary["inputs"]["maintainer_labels"] == 2


def _scoring_inputs(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "manifest.json").write_text(
        json.dumps({"routing": {"path": str(tmp_path / "no_routing.jsonl")}}), encoding="utf-8"
    )
    _jsonl(run / "lists.jsonl", [{"qid": "q1", "lists": {"boost_actual": ["c", "a"]}}])
    qset = tmp_path / "set.json"
    question = {"id": "q1", "question": "?", "split": "dev", "kind": "passage", "gold": {}}
    qset.write_text(json.dumps({"questions": [question]}), encoding="utf-8")
    v2 = _jsonl(tmp_path / "v2.jsonl", [_graded("q1", "a", 1)])
    m4 = _jsonl(tmp_path / "v2_m4.jsonl", [_graded("q1", "c", 2)])
    audit = _jsonl(tmp_path / "v2_audit2.jsonl", [])
    base = ["--run", str(run), "--set", str(qset), "--audit", str(audit), "--no-ledger"]
    base += ["--earlier-audit", str(audit), "--recheck", str(audit)]
    return run, base, v2, m4


def test_never_overwrites_results_scored_on_other_labels(tmp_path, monkeypatch, capsys):
    from eval import score

    monkeypatch.setattr(score, "_git", _clean_git)
    run, base, v2, m4 = _scoring_inputs(tmp_path)
    legacy = {"inputs": {"qrels_sha256": "x", "audit_sha256": "y"}}  # M5a's published format
    (run / "summary.json").write_text(json.dumps(legacy), encoding="utf-8")
    assert score.main([*base, "--qrels", str(v2), "--qrels", str(m4)]) == 2
    assert json.loads((run / "summary.json").read_text(encoding="utf-8")) == legacy
    assert not (run / "metrics.jsonl").exists()
    assert "scored on other label files" in capsys.readouterr().out

    out = ["--out", str(tmp_path / "out")]
    assert score.main([*base, *out, "--qrels", str(v2), "--qrels", str(m4)]) == 0
    assert score.main([*base, *out, "--qrels", str(v2), "--qrels", str(m4)]) == 0  # same labels
    assert score.main([*base, *out, "--qrels", str(v2)]) == 2


def test_a_legacy_record_may_be_rescored_only_on_the_default_labels(tmp_path):
    from eval.score import out_conflict

    (tmp_path / "summary.json").write_text(json.dumps({"inputs": {}}), encoding="utf-8")
    assert out_conflict(tmp_path, {"v2.jsonl": "h"}, default_labels=True) is None
    assert out_conflict(tmp_path, {"v2.jsonl": "h"}, default_labels=False)
    assert out_conflict(tmp_path / "empty", {"v2.jsonl": "h"}, default_labels=False) is None


def test_scoring_code_ignores_untracked_result_files():
    from eval.score import scoring_code

    def git(*args):
        if args[0] == "rev-parse":
            return "c0ffee"
        assert args[0] == "status"
        return "" if "--untracked-files=no" in args else "?? backend/eval/runs/x/lists.jsonl"

    assert scoring_code(git)["dirty"] is False


def test_scoring_code_counts_a_modified_tracked_file():
    from eval.score import scoring_code

    def git(*args):
        return "c0ffee" if args[0] == "rev-parse" else " M backend/eval/score.py"

    assert scoring_code(git)["dirty"] is True


def _q1_ndcg(out_dir):
    rows = [json.loads(line) for line in (out_dir / "metrics.jsonl").open(encoding="utf-8")]
    return next(r for r in rows if r["qid"] == "q1")["metrics"]["boost_actual"]["ndcg@8"]


def test_spot_audits_come_from_their_own_flag(tmp_path, monkeypatch):
    from eval import score

    monkeypatch.setattr(score, "_git", _clean_git)
    run, base, v2, m4 = _scoring_inputs(tmp_path)
    labels = ["--qrels", str(v2), "--qrels", str(m4)]
    assert score.main([*base, *labels, "--out", str(tmp_path / "plain")]) == 0
    assert _q1_ndcg(tmp_path / "plain") == pytest.approx(1.0)  # c (grade 2) ranks first

    spot = _jsonl(tmp_path / "v2_m4_audit.jsonl", [{"qid": "q1", "unit": "c", "grade": 0}])
    out = tmp_path / "spot"
    assert score.main([*base, *labels, "--spot-audit", str(spot), "--out", str(out)]) == 0
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["spot_audits"][0]["file"] == "v2_m4_audit.jsonl"
    assert "v2_m4_audit.jsonl" in summary["inputs"]["label_files"]
    assert _q1_ndcg(out) < 1.0


def test_a_second_audit_is_refused(tmp_path, monkeypatch, capsys):
    from eval import score

    monkeypatch.setattr(score, "_git", _clean_git)
    run, base, v2, m4 = _scoring_inputs(tmp_path)
    spot = _jsonl(tmp_path / "v2_m4_audit.jsonl", [{"qid": "q1", "unit": "c", "grade": 0}])
    out = tmp_path / "out"
    argv = [*base, "--qrels", str(v2), "--audit", str(spot), "--out", str(out)]
    assert score.main(argv) == 2
    assert "--spot-audit" in capsys.readouterr().out
    assert not (out / "metrics.jsonl").exists()
