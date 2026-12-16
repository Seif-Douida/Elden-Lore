"""Rule C (eval/change.py): a corpus change against the M5a baseline, on one label set."""

import copy
import json

import pytest

from eval.change import comparable, rule_c
from eval.change import test_gate as gate  # aliased: pytest would collect test_*

BASE = {f"q{i}": (0.5, 0.40 + i / 100) for i in range(20)}  # qid → (recall@8, ndcg@8)


def rows(values, judged=1.0, dlc=(), intents=None, split="dev"):
    """Metrics rows of passage questions (dev by default) for the boost_actual arm."""
    return [
        {
            "qid": qid,
            "split": split,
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


MANIFEST = {
    "routing": {"path": "backend/eval/routing/r/decisions.jsonl", "sha256": "r1", "repeat": 1},
    "depth": 20,
    "question_set": {"path": "backend/eval/sets/v2.json", "sha256": "s1", "n": 4},
}


def _clean_git(*args):
    if args[0] == "ls-files":
        return args[-1]
    return "c0ffee" if args[0] in ("log", "rev-parse") else ""


def _cli_args(tmp_path, splits=("dev",) * 4, manifests=(MANIFEST, MANIFEST), new_test=None):
    """Two runs (base ranks old, good; new ranks good, new, or `new_test` on `test`
    questions when given) and their argv up to --out."""
    questions = [
        {"id": f"q{i}", "question": "?", "split": split, "kind": "passage", "gold": {}}
        for i, split in enumerate(splits)
    ]
    qset = tmp_path / "set.json"
    qset.write_text(json.dumps({"questions": questions}), encoding="utf-8")
    base, new = tmp_path / "base", tmp_path / "new"
    for run, ranked, manifest in (
        (base, ["old", "good"], manifests[0]),
        (new, ["good", "new"], manifests[1]),
    ):
        run.mkdir()
        _jsonl(
            run / "lists.jsonl",
            [
                {
                    "qid": q["id"],
                    "lists": {
                        "boost_actual": new_test
                        if run == new and new_test and q["split"] == "test"
                        else ranked
                    },
                }
                for q in questions
            ],
        )
        (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    labels = [
        {"qid": q["id"], "unit": u, "grade": g, "source": "grader"}
        for q in questions
        for u, g in (("old", 0), ("good", 2), ("new", 1))
    ]
    qrels = _jsonl(tmp_path / "v2.jsonl", labels)
    return ["--base", str(base), "--new", str(new), "--set", str(qset), "--qrels", str(qrels)]


def test_cli_scores_both_runs_on_one_label_set(tmp_path, monkeypatch):
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    out = tmp_path / "change"
    argv = _cli_args(tmp_path) + ["--audit", str(tmp_path / "no_audit.jsonl"), "--out", str(out)]
    assert change.main(argv) == 0

    result = json.loads((out / "change.json").read_text(encoding="utf-8"))
    assert result["labels"] == "audited"
    assert (
        result["rule_c"]["metrics"]["ndcg@8"]["new"] > result["rule_c"]["metrics"]["ndcg@8"]["base"]
    )
    assert result["prereg_commits"]["preregistration-v4.md"] == "c0ffee"
    assert sorted(result["inputs"]["label_files"]) == ["no_audit.jsonl", "v2.jsonl"]
    assert result["inputs"]["routing"] == MANIFEST["routing"]
    assert result["inputs"]["depth"] == 20
    assert "test_gate" not in result and "verdict" not in result
    assert "Rule C" in (out / "change.md").read_text(encoding="utf-8")


def test_cli_grader_only_ignores_every_audit_file(tmp_path, monkeypatch):
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    audit = _jsonl(
        tmp_path / "v2_audit2.jsonl",
        [{"qid": f"q{i}", "unit": "good", "grade": 0} for i in range(4)],
    )
    out = tmp_path / "change"
    argv = _cli_args(tmp_path) + ["--audit", str(audit), "--grader-only", "--out", str(out)]
    assert change.main(argv) == 0

    result = json.loads((out / "change.json").read_text(encoding="utf-8"))
    assert result["labels"] == "grader-only"
    assert "v2_audit2.jsonl" not in result["inputs"]["label_files"]
    # good keeps grade 2; the audit would have made every base list all zeros
    assert result["rule_c"]["metrics"]["ndcg@8"]["base"] > 0


def test_cli_test_gate_adds_the_v5_verdict(tmp_path, monkeypatch):
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    out = tmp_path / "change"
    argv = _cli_args(tmp_path, splits=("dev", "dev", "test", "test"))
    assert change.main([*argv, "--test-gate", "--out", str(out)]) == 0

    result = json.loads((out / "change.json").read_text(encoding="utf-8"))
    assert result["test_gate"]["population"] == "test|passage"
    assert result["test_gate"]["metrics"]["ndcg@8"]["n"] == 2
    assert result["verdict"] == {
        "rule": "v5",
        "pass": result["rule_c"]["pass"] and result["test_gate"]["pass"],
    }
    text = (out / "change.md").read_text(encoding="utf-8")
    assert "## Test gate (v5)" in text and "**v5: " in text


def test_cli_v5_fails_when_only_the_test_gate_fails(tmp_path, monkeypatch):
    """v5 = rule C AND the test gate: a corpus that helps `dev` but hurts `test` fails."""
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    out = tmp_path / "change"
    argv = _cli_args(tmp_path, splits=("dev", "dev", "test", "test"), new_test=["new", "old"])
    assert change.main([*argv, "--test-gate", "--out", str(out)]) == 0

    result = json.loads((out / "change.json").read_text(encoding="utf-8"))
    assert result["rule_c"]["pass"] is True
    assert result["test_gate"]["pass"] is False
    assert result["verdict"] == {"rule": "v5", "pass": False}
    assert "**v5: fail**" in (out / "change.md").read_text(encoding="utf-8")


def test_runs_with_different_routing_are_refused(tmp_path, monkeypatch, capsys):
    from eval import change, score

    assert comparable(MANIFEST, copy.deepcopy(MANIFEST)) is None
    other = copy.deepcopy(MANIFEST)
    other["routing"]["sha256"] = "r2"
    assert "routing" in comparable(MANIFEST, other)
    assert "depth" in comparable(MANIFEST, {**MANIFEST, "depth": 40})
    no_set = {k: v for k, v in MANIFEST.items() if k != "question_set"}
    assert "question_set" in comparable(MANIFEST, no_set)
    assert "question_set" in comparable(no_set, MANIFEST)

    monkeypatch.setattr(score, "_git", _clean_git)
    out = tmp_path / "change"
    argv = _cli_args(tmp_path, manifests=(MANIFEST, other))
    assert change.main([*argv, "--out", str(out)]) == 2
    assert "routing" in capsys.readouterr().out
    assert not out.exists()


# ── the v5 test gate ─────────────────────────────────────────────────────────


def test_test_gate_passes_when_test_is_not_significantly_worse():
    res = gate(rows(BASE, split="test"), rows(BASE, split="test"), n_boot=500)
    assert res["population"] == "test|passage"
    assert res["checks"] == {"not_worse": True, "judged": True}
    assert res["pass"] is True


def test_test_gate_fails_when_test_is_significantly_worse():
    new = shifted(lambda i: -0.1, lambda i: -0.1)
    res = gate(rows(BASE, split="test"), rows(new, split="test"), n_boot=500)
    assert res["checks"]["not_worse"] is False
    assert res["pass"] is False


def test_test_gate_ignores_dev_questions():
    worse = shifted(lambda i: -0.1, lambda i: -0.1)
    base = rows(BASE) + rows({f"t{q}": v for q, v in BASE.items()}, split="test")
    new = rows(worse) + rows({f"t{q}": v for q, v in BASE.items()}, split="test")
    res = gate(base, new, n_boot=500)
    assert res["metrics"]["ndcg@8"]["n"] == 20
    assert res["pass"] is True


def test_low_judged_on_test_fails_the_gate():
    res = gate(rows(BASE, split="test"), rows(BASE, split="test", judged=0.9), n_boot=500)
    assert res["checks"]["judged"] is False
    assert res["pass"] is False


def test_test_gate_lists_unpaired_and_none_questions():
    base = rows(BASE, split="test")
    new = [r for r in rows(BASE, split="test") if r["qid"] != "q0"]  # q0: base only
    new[0]["metrics"]["boost_actual"]["recall@8"] = None  # q1: no recall in the new run
    res = gate(base, new, n_boot=500)
    assert res["metrics"]["recall@8"]["n"] == 18
    assert res["metrics"]["ndcg@8"]["n"] == 19
    assert res["unpaired"] == ["q0"]


# ── named arms (M7a: the new run's arm is the reranked list) ─────────────────

NEW_ARM = "rr_fu40_dmyes_p0_actual"


def renamed(rows_, arm):
    """The same rows with their boost_actual metrics under another arm's name."""
    return [{**r, "metrics": {arm: r["metrics"]["boost_actual"]}} for r in rows_]


def test_rule_c_and_the_test_gate_read_the_named_arms():
    new = shifted(lambda i: 0.01, lambda i: 0.03)
    res = rule_c(rows(BASE), renamed(rows(new), NEW_ARM), n_boot=500, new_arm=NEW_ARM)
    assert res["pass"] is True
    assert res["arms"] == {"base": "boost_actual", "new": NEW_ARM}
    assert res["metrics"]["ndcg@8"]["diff"] == pytest.approx(0.03)

    worse = shifted(lambda i: -0.1, lambda i: -0.1)
    test_new = renamed(rows(worse, split="test"), NEW_ARM)
    res = gate(rows(BASE, split="test"), test_new, n_boot=500, new_arm=NEW_ARM)
    assert res["arms"] == {"base": "boost_actual", "new": NEW_ARM}
    assert res["checks"]["not_worse"] is False


# ── v6: the holdout rule ─────────────────────────────────────────────────────


def holdout_rows(values, arm="boost_actual", judged=1.0, kind="passage"):
    """Metrics rows of holdout questions (every holdout question is `test`)."""
    return [
        {**r, "kind": kind, "metrics": {arm: r["metrics"]["boost_actual"]}}
        for r in rows(values, judged=judged, split="test")
    ]


def _holdout(new, judged=1.0, extra_base=(), extra_new=()):
    from eval.change import holdout_rule

    return holdout_rule(
        holdout_rows(BASE) + list(extra_base),
        holdout_rows(new, NEW_ARM, judged=judged) + list(extra_new),
        "boost_actual",
        NEW_ARM,
        n_boot=500,
    )


def test_holdout_rule_passes_on_a_significant_ndcg_gain():
    res = _holdout(shifted(lambda i: 0.0, lambda i: 0.05))
    assert res["population"] == "holdout|passage"
    assert res["arms"] == {"base": "boost_actual", "new": NEW_ARM}
    assert res["checks"] == {"gain": True, "recall_not_worse": True, "judged": True}
    assert res["metrics"]["ndcg@8"]["lo"] > 0
    assert res["pass"] is True


def test_holdout_rule_fails_when_the_gain_is_not_significant():
    # +0.01 on average, but noisily: the CI reaches below 0
    res = _holdout(shifted(lambda i: 0.0, lambda i: 0.20 if i % 2 else -0.18))
    assert res["metrics"]["ndcg@8"]["diff"] == pytest.approx(0.01)
    assert res["metrics"]["ndcg@8"]["lo"] <= 0
    assert res["checks"]["gain"] is False
    assert res["pass"] is False


def test_holdout_rule_fails_when_recall_is_significantly_worse():
    res = _holdout(shifted(lambda i: -0.05, lambda i: 0.05))
    assert res["metrics"]["recall@8"]["hi"] < 0
    assert res["checks"] == {"gain": True, "recall_not_worse": False, "judged": True}
    assert res["pass"] is False


def test_holdout_rule_fails_below_judged_0_95():
    res = _holdout(shifted(lambda i: 0.0, lambda i: 0.05), judged=0.94)
    assert res["judged"]["new"] == pytest.approx(0.94)
    assert res["checks"]["judged"] is False
    assert res["pass"] is False


def test_holdout_rule_reads_only_the_named_arms_and_passage_questions():
    new = holdout_rows(shifted(lambda i: 0.0, lambda i: 0.05), NEW_ARM)
    for r in new:  # the new run's production arm is worse: reading it would fail the rule
        r["metrics"]["boost_actual"] = {"recall@8": 0.0, "ndcg@8": 0.0, "judged@8": 1.0}
    roster_base = holdout_rows({"r1": (1.0, 1.0)}, kind="roster")
    roster_new = holdout_rows({"r1": (0.0, 0.0)}, NEW_ARM, kind="roster")
    from eval.change import holdout_rule

    res = holdout_rule(
        holdout_rows(BASE) + roster_base, new + roster_new, "boost_actual", NEW_ARM, n_boot=500
    )
    assert res["metrics"]["ndcg@8"]["n"] == 20
    assert res["pass"] is True


def _run(path, qids, arm, ranked, manifest):
    path.mkdir()
    _jsonl(path / "lists.jsonl", [{"qid": q, "lists": {arm: list(ranked)}} for q in qids])
    (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return path


def _v6_args(tmp_path, new_holdout=("good", "new"), new_test=("good", "new")):
    """Holdout runs (h0-h3) and v2 `test` runs (t0-t3): base lists boost_actual (old, good),
    new lists the reranked arm. Each pair has its own set, labels and manifests."""
    args = []
    for name, prefix, new_ranked in (("holdout", "h", new_holdout), ("test", "t", new_test)):
        qids = [f"{prefix}{i}" for i in range(4)]
        questions = [
            {"id": q, "question": "?", "split": "test", "kind": "passage", "gold": {}} for q in qids
        ]
        qset = tmp_path / f"{name}_set.json"
        qset.write_text(json.dumps({"questions": questions}), encoding="utf-8")
        manifest = copy.deepcopy(MANIFEST)
        manifest["routing"]["sha256"] = f"routing-{name}"
        base = _run(tmp_path / f"{name}_base", qids, "boost_actual", ("old", "good"), manifest)
        new = _run(tmp_path / f"{name}_new", qids, NEW_ARM, new_ranked, manifest)
        labels = _jsonl(
            tmp_path / f"{name}_qrels.jsonl",
            [
                {"qid": q, "unit": u, "grade": g, "source": "grader"}
                for q in qids
                for u, g in (("old", 0), ("good", 2), ("new", 1))
            ],
        )
        if name == "holdout":
            args += ["--base", str(base), "--new", str(new), "--set", str(qset)]
            args += ["--qrels", str(labels)]
        else:
            args += ["--test-base", str(base), "--test-new", str(new), "--test-set", str(qset)]
            args += ["--test-qrels", str(labels)]
    return [*args, "--holdout", "--new-arm", NEW_ARM]


def test_cli_holdout_gives_the_v6_verdict(tmp_path, monkeypatch):
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    out = tmp_path / "change"
    assert change.main([*_v6_args(tmp_path), "--out", str(out)]) == 0

    result = json.loads((out / "change.json").read_text(encoding="utf-8"))
    assert result["seed"] == change.V6_SEED
    assert result["holdout"]["arms"] == {"base": "boost_actual", "new": NEW_ARM}
    assert result["holdout"]["metrics"]["ndcg@8"]["n"] == 4
    assert result["test_gate"]["population"] == "test|passage"
    assert result["holdout"]["pass"] is True and result["test_gate"]["pass"] is True
    assert result["verdict"] == {"rule": "v6", "pass": True}
    assert "rule_c" not in result
    assert result["inputs"]["test_routing"]["sha256"] == "routing-test"
    text = (out / "change.md").read_text(encoding="utf-8")
    assert "## Holdout rule (v6)" in text and "## Test gate (v6)" in text
    assert "**v6: pass**" in text


def test_cli_v6_fails_when_only_the_test_gate_fails(tmp_path, monkeypatch):
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    out = tmp_path / "change"
    argv = _v6_args(tmp_path, new_test=("new", "old"))
    assert change.main([*argv, "--out", str(out)]) == 0

    result = json.loads((out / "change.json").read_text(encoding="utf-8"))
    assert result["holdout"]["pass"] is True
    assert result["test_gate"]["pass"] is False
    assert result["verdict"] == {"rule": "v6", "pass": False}
    assert "**v6: fail**" in (out / "change.md").read_text(encoding="utf-8")


def test_cli_holdout_needs_the_test_runs(tmp_path, monkeypatch, capsys):
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    argv = _v6_args(tmp_path)
    cut = argv.index("--test-base")
    out = tmp_path / "change"
    assert change.main([*argv[:cut], *argv[cut + 2 :], "--out", str(out)]) == 2
    assert "--test-base" in capsys.readouterr().out
    assert not out.exists()


def test_cli_holdout_reports_the_maintainers_audit_read_out(tmp_path, monkeypatch):
    """Reported only: with the maintainer's answers, the read-out (agreement, bias, corrected
    gain) goes into the result; grader-only leaves it out."""
    from eval import change, score

    monkeypatch.setattr(score, "_git", _clean_git)
    audit = _jsonl(
        tmp_path / "holdout1_audit.jsonl",
        [{"qid": f"h{i}", "unit": u, "grade": 1} for i in range(4) for u in ("old", "new")],
    )
    out = tmp_path / "change"
    assert change.main([*_v6_args(tmp_path), "--audit", str(audit), "--out", str(out)]) == 0
    readout = json.loads((out / "change.json").read_text(encoding="utf-8"))["audit_readout"]
    assert readout["n"] == 8
    assert readout["pairs"] == {"promoted": 4, "demoted": 4}
    assert set(readout["corrected"]) == {"point", "lo", "hi"}
    assert "kappa" in readout["agreement"]
    assert "Maintainer's audit (reported only)" in (out / "change.md").read_text(encoding="utf-8")

    out2 = tmp_path / "change2"
    (tmp_path / "x").mkdir()
    argv = [*_v6_args(tmp_path / "x"), "--audit", str(audit), "--grader-only", "--out", str(out2)]
    assert change.main(argv) == 0
    assert "audit_readout" not in json.loads((out2 / "change.json").read_text(encoding="utf-8"))
