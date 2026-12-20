"""Suite-wide defaults."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _rerank_off_unless_a_test_asks(monkeypatch):
    """Serving reranks by default (RERANK_ENABLED unset = on, M7a Task 10). A Pipeline built
    without a SearchConfig would then call the decision model with the real key from .env:
    tests run with the kill switch on, and a test of the default clears it."""
    monkeypatch.setenv("RERANK_ENABLED", "0")
