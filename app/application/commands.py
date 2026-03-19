"""
Application-layer command and result objects.

Defined once here so the use cases and the interface schemas both import
from the same source. Eliminates the duplicate UserContext / UserContextSchema
and ConversationMessage / ConversationMessageSchema classes.

Using Pydantic BaseModel (not dataclasses) so these objects can be used
directly as FastAPI request/response schemas without an intermediate mapping step.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional

from app.domain.entities.transaction import ClassifiedTransaction


class UserContext(BaseModel):
    vat_registered: bool = False
    annual_income_estimate: Optional[float] = None
    has_dedicated_home_office: bool = False


class ConversationMessage(BaseModel):
    role: str
    content: str


class ProcessTransactionCommand(BaseModel):
    jurisdiction_code: str = "ZA"
    text: str
    user_context: UserContext = Field(default_factory=UserContext)
    image_base64: Optional[str] = None
    image_mime_type: Optional[str] = None
    conversation_history: list[ConversationMessage] = Field(default_factory=list)


class ProcessTransactionResult(BaseModel):
    status: str  # "COMPLETE" | "NEEDS_CLARIFICATION"
    transaction: Optional[ClassifiedTransaction] = None
    clarification_question: Optional[str] = None
    missing_fields: list[str] = Field(default_factory=list)


class CalculateTaxCommand(BaseModel):
    jurisdiction_code: str = "ZA"
    total_income: float = Field(ge=0.0)
    total_expenses: float = Field(ge=0.0)
    deductible_expenses: float = Field(ge=0.0)
    tax_year: Optional[str] = None
