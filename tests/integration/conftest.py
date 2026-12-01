from __future__ import annotations

import asyncio
import uuid

import pytest

from alembic import command
from tests.integration.pg import TEST_URL, admin, alembic_config


@pytest.fixture(scope="module")
def db_url():
    """A fresh database `elden_test_<hex>` migrated to head; dropped afterwards."""
    name = f"elden_test_{uuid.uuid4().hex[:8]}"
    asyncio.run(admin(f'CREATE DATABASE "{name}"'))
    url = TEST_URL.rsplit("/", 1)[0] + f"/{name}"
    try:
        command.upgrade(alembic_config(url), "head")
        yield url
    finally:
        asyncio.run(admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
