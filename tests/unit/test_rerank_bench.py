"""deploy/bench/rerank_bench.py: the VM latency bench for the M7a rerankers.

The bench itself runs on the VM inside the API image (the maintainer runs it); these
tests pin its pure helpers: the synthetic pools it times, the percentiles it reports,
and the laptop-vs-VM score parity rule (same order, max |diff| <= 0.01; design §3).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "deploy" / "bench" / "rerank_bench.py"
_spec = importlib.util.spec_from_file_location("rerank_bench", _PATH)
bench = importlib.util.module_from_spec(_spec)
sys.modules["rerank_bench"] = bench
_spec.loader.exec_module(bench)


def test_synthetic_passages_are_deterministic_for_a_seed():
    profile = [5, 40, 120]
    a = bench.synthetic_passages(20, profile, seed=7)
    assert a == bench.synthetic_passages(20, profile, seed=7)
    assert a != bench.synthetic_passages(20, profile, seed=8)
    assert len(a) == 20


def test_synthetic_passage_lengths_follow_the_profile():
    profile = [5, 40, 120]
    lengths = [len(p.split()) for p in bench.synthetic_passages(300, profile, seed=1)]
    assert set(lengths) == set(profile)


def test_percentiles_on_a_known_list():
    ms = [float(i) for i in range(1, 101)]  # 1..100
    p = bench.percentiles(ms)
    assert p == {"n": 100, "p50": 50.5, "p95": 95.05, "max": 100.0}


def test_parity_passes_within_a_hundredth_in_the_same_order():
    ref = {"m": [3.0, 2.0, 1.0]}
    assert bench.parity(ref, {"m": [3.009, 2.0, 0.991]})["m"]["pass"] is True


def test_parity_fails_on_a_diff_of_two_hundredths():
    ref = {"m": [3.0, 2.0, 1.0]}
    got = bench.parity(ref, {"m": [3.02, 2.0, 1.0]})["m"]
    assert got["pass"] is False and abs(got["max_abs_diff"] - 0.02) < 1e-9


def test_parity_fails_on_a_swapped_order():
    ref = {"m": [3.0, 2.0, 1.0]}
    got = bench.parity(ref, {"m": [3.0, 1.0, 2.0]})["m"]
    assert got["pass"] is False and got["same_order"] is False


def test_parity_reports_a_key_without_reference():
    assert bench.parity({}, {"m": [1.0]})["m"] == {"pass": False, "reason": "no reference"}
