"""Scoring (eval/score.py): pre-registration check, per-question metrics, verdicts, report."""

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
