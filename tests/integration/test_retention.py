"""Retention: anonymous conversations idle longer than RETENTION_DAYS are deleted,
messages included (ON DELETE CASCADE). "Idle" = updated_at, which every new
message touches (repository.add_message)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from api.db import repository as repo
from api.db.models import Conversation, Message

pytestmark = pytest.mark.integration


async def test_prune_deletes_idle_conversations_with_their_messages(db_url):
    engine = create_async_engine(db_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    now = datetime.now(UTC)
    old_id, recent_id = uuid.uuid4(), uuid.uuid4()
    try:
        async with sessions() as db:
            db.add_all(
                [
                    Conversation(
                        id=old_id,
                        user_id=uuid.uuid4(),
                        title="old",
                        updated_at=now - timedelta(days=100),
                    ),
                    Conversation(
                        id=recent_id,
                        user_id=uuid.uuid4(),
                        title="recent",
                        updated_at=now - timedelta(days=10),
                    ),
                ]
            )
            await db.flush()
            db.add_all(
                [
                    Message(conversation_id=old_id, role="user", content="q"),
                    Message(conversation_id=old_id, role="assistant", content="a"),
                    Message(conversation_id=recent_id, role="user", content="q"),
                ]
            )
            await db.commit()

        async with sessions() as db:
            assert await repo.prune_conversations(db, timedelta(days=90)) == 1

        async with sessions() as db:
            ids = set((await db.execute(select(Conversation.id))).scalars())
            per_conv = dict(
                (
                    await db.execute(
                        select(Message.conversation_id, func.count()).group_by(
                            Message.conversation_id
                        )
                    )
                ).all()
            )
        assert recent_id in ids and old_id not in ids
        assert old_id not in per_conv and per_conv[recent_id] == 1
    finally:
        await engine.dispose()
