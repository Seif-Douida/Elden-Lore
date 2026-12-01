"""Real Postgres: the Alembic migrations and the daily question budget (F5).

Runs against TEST_DATABASE_URL (local: `docker compose up -d postgres`, port 5433;
CI: a postgres service). Each module run creates a throwaway database
`elden_test_<hex>` and drops it afterwards; `.env`'s DATABASE_URL is never used.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from datetime import date
from pathlib import Path

import asyncpg
import pytest
from alembic.config import Config
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from alembic import command
from api.db.budget import PostgresBudget

pytestmark = pytest.mark.integration

BACKEND = Path(__file__).resolve().parents[2] / "backend"
# 127.0.0.1, not localhost: on Windows `localhost` tries IPv6 first and each
# connection waits for that to fail (40 s vs 4 s for this module).
TEST_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://elden:elden@127.0.0.1:5433/postgres"
)
DAY = date(2026, 11, 30)


async def _admin(sql: str) -> None:
    conn = await asyncpg.connect(TEST_URL.replace("postgresql+asyncpg://", "postgresql://"))
    try:
        await conn.execute(sql)
    finally:
        await conn.close()


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.attributes["database_url"] = url  # wins over settings / .env
    cfg.attributes["configure_logger"] = False  # keep pytest's logging intact
    return cfg


@pytest.fixture(scope="module")
def db_url():
    name = f"elden_test_{uuid.uuid4().hex[:8]}"
    asyncio.run(_admin(f'CREATE DATABASE "{name}"'))
    url = TEST_URL.rsplit("/", 1)[0] + f"/{name}"
    try:
        command.upgrade(alembic_config(url), "head")
        yield url
    finally:
        asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


async def _tables(url: str) -> set[str]:
    conn = await asyncpg.connect(url.replace("postgresql+asyncpg://", "postgresql://"))
    try:
        rows = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        return {r["tablename"] for r in rows}
    finally:
        await conn.close()


def test_migrations_round_trip(db_url):
    cfg = alembic_config(db_url)
    assert {"conversations", "messages", "daily_usage"} <= asyncio.run(_tables(db_url))
    command.downgrade(cfg, "base")
    assert asyncio.run(_tables(db_url)) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    assert {"conversations", "messages", "daily_usage"} <= asyncio.run(_tables(db_url))


def test_models_match_the_migrations(db_url):
    command.check(alembic_config(db_url))  # raises if autogenerate would emit anything


async def _consume(url: str, day: date, limit: int, n: int, budget=None) -> list[bool]:
    """n consumes in parallel, each on its own connection."""
    engine = create_async_engine(url, pool_size=n, max_overflow=0)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    budget = budget or PostgresBudget()

    async def one() -> bool:
        async with sessions() as db:
            return await budget.consume(db, day, limit)

    try:
        return list(await asyncio.gather(*(one() for _ in range(n))))
    finally:
        await engine.dispose()


async def test_budget_counts_until_the_limit(db_url):
    day = date(2026, 1, 1)
    results = [(await _consume(db_url, day, 3, 1))[0] for _ in range(5)]
    assert results == [True, True, True, False, False]


async def test_budget_days_are_independent(db_url):
    assert await _consume(db_url, date(2026, 2, 1), 1, 1) == [True]
    assert await _consume(db_url, date(2026, 2, 1), 1, 1) == [False]
    assert await _consume(db_url, date(2026, 2, 2), 1, 1) == [True]


async def test_budget_never_exceeds_the_limit_under_concurrency(db_url):
    results = await _consume(db_url, date(2026, 3, 1), 10, 25)
    assert results.count(True) == 10


async def test_budget_limit_zero_refuses_everything(db_url):
    assert await _consume(db_url, date(2026, 4, 1), 0, 3) == [False, False, False]
