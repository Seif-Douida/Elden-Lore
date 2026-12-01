"""`python -m api.maintenance prune`: the nightly retention job's entry point."""

from __future__ import annotations

import logging

import pytest

from api import maintenance


class FakePrune:
    def __init__(self, deleted: int = 3):
        self.days: list[int] = []
        self.deleted = deleted

    async def __call__(self, days: int) -> int:
        self.days.append(days)
        return self.deleted


def test_prune_uses_retention_days_from_settings_by_default(monkeypatch, caplog):
    monkeypatch.setenv("RETENTION_DAYS", "90")
    prune = FakePrune()
    with caplog.at_level(logging.INFO, logger="api.maintenance"):
        assert maintenance.main(["prune"], prune=prune) == 0
    assert prune.days == [90]
    done = next(r for r in caplog.records if r.getMessage() == "prune.done")
    assert done.fields == {"days": 90, "deleted": 3}


def test_prune_days_flag_wins():
    prune = FakePrune(deleted=0)
    assert maintenance.main(["prune", "--days", "30"], prune=prune) == 0
    assert prune.days == [30]


@pytest.mark.parametrize("days", ["0", "-5"])
def test_prune_rejects_non_positive_days(days):
    with pytest.raises(SystemExit):
        maintenance.main(["prune", "--days", days], prune=FakePrune())
