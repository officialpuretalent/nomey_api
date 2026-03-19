"""
SQLAlchemy ORM models — mirrors the Supabase schema defined in NOMEY_API_PLAN.md.

All tables use snake_case column names. Alembic reads this file to generate migrations.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True)  # Firebase UID
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    jurisdiction_code: Mapped[str] = mapped_column(String, default="ZA")
    vat_registered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    transactions: Mapped[list[Transaction]] = relationship(back_populates="user")
    chat_sessions: Mapped[list[ChatSession]] = relationship(back_populates="user")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True)  # UUID string
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[Optional[str]] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="chat_sessions")
    messages: Mapped[list[ChatMessage]] = relationship(back_populates="session")
    transactions: Mapped[list[Transaction]] = relationship(back_populates="session")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True)  # UUID string
    session_id: Mapped[str] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE")
    )
    role: Mapped[str] = mapped_column(String, nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[ChatSession] = relationship(back_populates="messages")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    session_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("chat_sessions.id"), nullable=True
    )

    # Core fields
    entry_type: Mapped[str] = mapped_column(String, nullable=False)  # income | expense | transfer
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String, default="ZAR")
    payment_method: Mapped[Optional[str]] = mapped_column(String)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)

    # Tax classification
    jurisdiction_code: Mapped[str] = mapped_column(String, default="ZA")
    tax_code: Mapped[Optional[str]] = mapped_column(String)
    tax_category: Mapped[Optional[str]] = mapped_column(String)
    tax_type: Mapped[Optional[str]] = mapped_column(String)
    tax_treatment: Mapped[Optional[str]] = mapped_column(Text)

    # VAT
    vat_registered: Mapped[bool] = mapped_column(Boolean, default=False)
    price_inclusive_of_vat: Mapped[bool] = mapped_column(Boolean, default=False)
    can_claim_input_vat: Mapped[bool] = mapped_column(Boolean, default=False)

    # Risk
    risk_flags: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    risk_severity: Mapped[Optional[str]] = mapped_column(String)  # LOW | MEDIUM | HIGH
    audit_note: Mapped[Optional[str]] = mapped_column(Text)

    # Confidence scores
    extraction_confidence: Mapped[Optional[float]] = mapped_column(Numeric(4, 3))
    classification_confidence: Mapped[Optional[float]] = mapped_column(Numeric(4, 3))

    # Attachments (Supabase Storage URLs)
    attachments: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="transactions")
    session: Mapped[Optional[ChatSession]] = relationship(back_populates="transactions")
