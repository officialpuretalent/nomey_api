"""
UserRepository — upsert users on first authenticated request.
The user's Firebase UID is the primary key; email comes from the verified token.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(self, user_id: str, email: str) -> User:
        """Insert user if not exists, otherwise return existing. Never overwrites email."""
        stmt = (
            insert(User)
            .values(id=user_id, email=email)
            .on_conflict_do_nothing(index_elements=["id"])
        )
        await self._session.execute(stmt)
        result = await self._session.execute(select(User).where(User.id == user_id))
        return result.scalar_one()

    async def get(self, user_id: str) -> Optional[User]:
        result = await self._session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def update_profile(
        self,
        user_id: str,
        *,
        vat_registered: Optional[bool] = None,
        jurisdiction_code: Optional[str] = None,
    ) -> None:
        user = await self.get(user_id)
        if not user:
            return
        if vat_registered is not None:
            user.vat_registered = vat_registered
        if jurisdiction_code is not None:
            user.jurisdiction_code = jurisdiction_code
