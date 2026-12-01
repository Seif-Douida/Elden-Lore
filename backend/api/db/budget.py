"""
backend/api/db/budget.py

The global daily question budget, stored in Postgres so it survives restarts
and deploys (a kill switch that forgets on restart is a weak one).

One atomic statement per question: insert the day's row, or increment it only
while it is under the limit. No row back means the budget is spent. Concurrent
requests serialise on the row lock, so the limit is never exceeded.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from api.db.models import DailyUsage


class PostgresBudget:
    async def consume(self, db: AsyncSession, day: date, limit: int) -> bool:
        if limit <= 0:
            return False
        stmt = (
            insert(DailyUsage)
            .values(day=day, questions=1)
            .on_conflict_do_update(
                index_elements=[DailyUsage.day],
                set_={"questions": DailyUsage.questions + 1, "updated_at": func.now()},
                where=DailyUsage.questions < limit,
            )
            .returning(DailyUsage.questions)
        )
        admitted = (await db.execute(stmt)).scalar_one_or_none()
        await db.commit()
        return admitted is not None
