"""
backend/eval/ir_metrics.py

Retrieval metrics for the v2 evaluation, as defined in eval/preregistration-v2.md.

A ranked list is the unit id of each retrieved chunk, best first (a unit = all sections
with identical text; None = a chunk that maps to no unit). `grades` maps unit id → 0/1/2;
a unit without a label counts as grade 0. Functions return None when a metric is
undefined for the question (no grade-2 unit for Recall/MRR, no grade ≥ 1 unit for nDCG);
callers exclude those questions and list them.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

SEED = 20261203
N_RESAMPLES = 10_000

RankedUnits = Sequence[str | None]


def first_ranks(units: RankedUnits, k: int) -> list[str]:
    """Distinct units in the top k chunks, in order of first appearance."""
    seen: list[str] = []
    for u in units[:k]:
        if u is not None and u not in seen:
            seen.append(u)
    return seen


def recall_at_k(units: RankedUnits, grades: dict[str, int], k: int) -> float | None:
    relevant = {u for u, g in grades.items() if g == 2}
    if not relevant:
        return None
    return len(relevant.intersection(first_ranks(units, k))) / len(relevant)


def precision_at_k(units: RankedUnits, grades: dict[str, int], k: int) -> float:
    top = units[:k]
    if not top:
        return 0.0
    return sum(1 for u in top if u is not None and grades.get(u, 0) >= 1) / len(top)


def _dcg(gains: Sequence[float]) -> float:
    return sum(g / math.log2(rank + 1) for rank, g in enumerate(gains, start=1))


def ndcg_at_k(units: RankedUnits, grades: dict[str, int], k: int) -> float | None:
    ideal = _dcg(sorted((g for g in grades.values() if g > 0), reverse=True)[:k])
    if ideal == 0:
        return None
    seen: set[str] = set()
    gains: list[float] = []
    for u in units[:k]:
        if u is None or u in seen:
            gains.append(0.0)  # an unmapped chunk or a repeat of a unit adds nothing
        else:
            seen.add(u)
            gains.append(float(grades.get(u, 0)))
    return _dcg(gains) / ideal


def mrr_at_k(units: RankedUnits, grades: dict[str, int], k: int) -> float | None:
    if not any(g == 2 for g in grades.values()):
        return None
    for rank, u in enumerate(units[:k], start=1):
        if u is not None and grades.get(u) == 2:
            return 1.0 / rank
    return 0.0


def judged_at_k(units: RankedUnits, grades: dict[str, int], k: int) -> float | None:
    """Share of the distinct units in the top k (an unmapped chunk counts as its own
    unjudged item) that carry a label."""
    distinct = first_ranks(units, k)
    unmapped = sum(1 for u in units[:k] if u is None)
    total = len(distinct) + unmapped
    if total == 0:
        return None
    return sum(1 for u in distinct if u in grades) / total


# ── confidence intervals ─────────────────────────────────────────────────────


def bootstrap_ci(
    values: Sequence[float], n: int = N_RESAMPLES, seed: int = SEED
) -> tuple[float, float, float]:
    """(mean, 2.5th, 97.5th percentile) of the mean over `n` resamples of `values`."""
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        raise ValueError("bootstrap_ci needs at least one value")
    rng = np.random.default_rng(seed)
    means = arr[rng.integers(0, arr.size, size=(n, arr.size))].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(arr.mean()), float(lo), float(hi)


def paired_bootstrap(
    a: dict[str, float | None],
    b: dict[str, float | None],
    n: int = N_RESAMPLES,
    seed: int = SEED,
) -> tuple[float, float, float]:
    """Mean of a − b over the questions both define, with a bootstrap CI that resamples
    questions (so both sides always use the same questions)."""
    keys = sorted(q for q in a.keys() & b.keys() if a[q] is not None and b[q] is not None)
    return bootstrap_ci([a[q] - b[q] for q in keys], n=n, seed=seed)


# ── agreement ────────────────────────────────────────────────────────────────


def quadratic_kappa(a: Sequence[int], b: Sequence[int], labels: Sequence[int] = (0, 1, 2)) -> float:
    """Cohen's kappa with quadratic weights between two raters' grades."""
    if len(a) != len(b) or not a:
        raise ValueError("quadratic_kappa needs two equal, non-empty sequences")
    index = {lab: i for i, lab in enumerate(labels)}
    m = len(labels)
    observed = np.zeros((m, m))
    for x, y in zip(a, b, strict=True):
        observed[index[x], index[y]] += 1
    observed /= observed.sum()
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0))
    i, j = np.indices((m, m))
    weights = (i - j) ** 2 / (m - 1) ** 2
    disagreement_expected = float((weights * expected).sum())
    if disagreement_expected == 0:
        return 1.0  # both raters used one and the same label throughout
    return 1.0 - float((weights * observed).sum()) / disagreement_expected


def kappa_ci(
    pairs: Sequence[tuple[int, int]], n: int = N_RESAMPLES, seed: int = SEED
) -> tuple[float, float, float]:
    """(kappa, 2.5th, 97.5th percentile) over `n` resamples of the rated pairs."""
    a = [x for x, _ in pairs]
    b = [y for _, y in pairs]
    point = quadratic_kappa(a, b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(pairs), size=(n, len(pairs)))
    stats = [quadratic_kappa([a[i] for i in row], [b[i] for i in row]) for row in idx]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return point, float(lo), float(hi)
