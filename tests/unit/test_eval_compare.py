"""eval/compare.py: ledger rows → a markdown comparison table."""

import json

from eval.compare import main, table

BASE = {
    "run_id": "20261201-1501_baseline",
    "label": "baseline",
    "started_at": "2026-12-01T15:01:00+00:00",
    "set_sha256": "aaa",
    "answer_rate": 0.25,
    "first_word_p50": 61234,
    "first_word_p95": None,
    "intent_acc": 0.8,
    "mrr@8": 0.51234,
}
NEW = {
    **BASE,
    "run_id": "20261202-1500_m3c",
    "label": "m3c",
    "answer_rate": 1.0,
    "first_word_p50": 1960,
    "started_at": "2026-12-02T15:00:00+00:00",
}


def test_table_formats_rates_latencies_and_missing_values():
    md = table([BASE, NEW])
    lines = md.splitlines()
    assert lines[0] == "| Metric | baseline (2026-12-01) | m3c (2026-12-02) |"
    assert "| Answered | 25% | 100% |" in lines
    assert "| First word, median | 61.2 s | 2.0 s |" in lines
    assert "| First word, p95 | — | — |" in lines
    assert "| MRR@8 (page) | 0.512 | 0.512 |" in lines


def test_runs_on_different_question_sets_are_flagged(tmp_path, capsys):
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text(
        "\n".join(json.dumps(r) for r in (BASE, {**NEW, "set_sha256": "bbb"})) + "\n",
        encoding="utf-8",
    )
    assert main(["--ledger", str(ledger)]) == 0
    out = capsys.readouterr().out
    assert "different question sets" in out
    assert "| Answered | 25% | 100% |" in out


def test_selected_runs_only(tmp_path, capsys):
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text(json.dumps(BASE) + "\n" + json.dumps(NEW) + "\n", encoding="utf-8")
    main(["--ledger", str(ledger), "20261202-1500_m3c"])
    assert "baseline" not in capsys.readouterr().out
