"""
TransactionRepository — async CRUD for the transactions table.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import Transaction


class TransactionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, **kwargs) -> Transaction:
        tx = Transaction(**kwargs)
        self._session.add(tx)
        await self._session.flush()   # get the auto-generated id without committing
        await self._session.refresh(tx)
        return tx

    async def get(self, transaction_id: int, user_id: str) -> Optional[Transaction]:
        result = await self._session.execute(
            select(Transaction).where(
                Transaction.id == transaction_id,
                Transaction.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        user_id: str,
        *,
        entry_type: Optional[str] = None,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Transaction]:
        query = select(Transaction).where(Transaction.user_id == user_id)

        if entry_type:
            query = query.where(Transaction.entry_type == entry_type)
        if from_date:
            query = query.where(Transaction.transaction_date >= from_date)
        if to_date:
            query = query.where(Transaction.transaction_date <= to_date)

        query = query.order_by(Transaction.transaction_date.desc()).limit(limit).offset(offset)
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def delete(self, transaction_id: int, user_id: str) -> bool:
        tx = await self.get(transaction_id, user_id)
        if not tx:
            return False
        await self._session.delete(tx)
        return True
