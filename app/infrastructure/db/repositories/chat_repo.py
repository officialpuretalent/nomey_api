"""
ChatRepository — async CRUD for chat_sessions and chat_messages tables.
"""

from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import ChatMessage, ChatSession


class ChatRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Sessions ──────────────────────────────────────────────────────────────

    async def get_or_create_session(self, session_id: str, user_id: str) -> ChatSession:
        result = await self._session.execute(
            select(ChatSession).where(ChatSession.id == session_id)
        )
        chat_session = result.scalar_one_or_none()
        if not chat_session:
            chat_session = ChatSession(id=session_id, user_id=user_id)
            self._session.add(chat_session)
            await self._session.flush()
        return chat_session

    async def list_sessions(self, user_id: str, limit: int = 20) -> list[ChatSession]:
        result = await self._session.execute(
            select(ChatSession)
            .where(ChatSession.user_id == user_id)
            .order_by(ChatSession.updated_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def update_session_title(self, session_id: str, title: str) -> None:
        result = await self._session.execute(
            select(ChatSession).where(ChatSession.id == session_id)
        )
        chat_session = result.scalar_one_or_none()
        if chat_session:
            chat_session.title = title

    # ── Messages ──────────────────────────────────────────────────────────────

    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> ChatMessage:
        msg = ChatMessage(
            id=str(uuid.uuid4()),
            session_id=session_id,
            role=role,
            content=content,
            metadata_=metadata,
        )
        self._session.add(msg)
        await self._session.flush()
        return msg

    async def get_messages(self, session_id: str, limit: int = 50) -> list[ChatMessage]:
        result = await self._session.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())
