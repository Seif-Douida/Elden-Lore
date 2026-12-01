"""Throwaway Postgres databases for integration tests.

TEST_DATABASE_URL points at a server we may create databases on (local: the
compose Postgres on 127.0.0.1:5433; CI: a postgres service). `.env`'s
DATABASE_URL is never used.
"""

from __future__ import annotations

import os
from pathlib import Path

import asyncpg
from alembic.config import Config

BACKEND = Path(__file__).resolve().parents[2] / "backend"
# 127.0.0.1, not localhost: on Windows `localhost` tries IPv6 first and each
# connection waits for that to fail (40 s vs 4 s for the budget module).
TEST_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://elden:elden@127.0.0.1:5433/postgres"
)


def plain(url: str) -> str:
    """SQLAlchemy URL → asyncpg DSN."""
    return url.replace("postgresql+asyncpg://", "postgresql://")


async def admin(sql: str) -> None:
    conn = await asyncpg.connect(plain(TEST_URL))
    try:
        await conn.execute(sql)
    finally:
        await conn.close()


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.attributes["database_url"] = url  # wins over settings / .env
    cfg.attributes["configure_logger"] = False  # keep pytest's logging intact
    return cfg
