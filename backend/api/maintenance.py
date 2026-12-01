"""
backend/api/maintenance.py

Scheduled maintenance, run outside the request path (deploy/host/systemd timer):

    python -m api.maintenance prune [--days N]

prune: delete anonymous conversations idle for more than N days (default
RETENTION_DAYS, 90). Logs the count only, never content.
"""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta

from api.config import Settings
from api.logging_config import configure_logging, get_logger

log = get_logger("api.maintenance")


def _positive(value: str) -> int:
    days = int(value)
    if days <= 0:
        raise argparse.ArgumentTypeError("must be a positive number of days")
    return days


async def _prune_db(days: int) -> int:
    from api.db import repository
    from api.db import session as db_session

    db_session.build_engine()
    try:
        assert db_session._sessionmaker is not None
        async with db_session._sessionmaker() as db:
            return await repository.prune_conversations(db, timedelta(days=days))
    finally:
        await db_session.dispose_engine()


def main(
    argv: list[str] | None = None,
    prune: Callable[[int], Awaitable[int]] | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="python -m api.maintenance")
    sub = parser.add_subparsers(dest="command", required=True)
    p_prune = sub.add_parser("prune", help="delete conversations idle for more than N days")
    p_prune.add_argument("--days", type=_positive, default=None)
    args = parser.parse_args(argv)

    days = args.days or Settings().retention_days
    deleted = asyncio.run((prune or _prune_db)(days))
    log.info("prune.done", extra={"fields": {"days": days, "deleted": deleted}})
    return 0


if __name__ == "__main__":
    configure_logging(Settings().log_level)  # JSON lines → journald
    raise SystemExit(main())
