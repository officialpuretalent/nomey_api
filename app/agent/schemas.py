"""
Pydantic schemas for structured AI output.
Each schema is passed to llm.with_structured_output() in the relevant node.
"""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class IntentResult(BaseModel):
    intent: Literal[
        "LOG_TRANSACTION",
        "SHOW_TRANSACTIONS",
        "TAX_QUESTION",
        "SMALL_TALK",
        "QUESTION",
    ]
    reason: str
    amount: Optional[float] = None
    currency: Optional[str] = None
    date: Optional[str] = None  # YYYY-MM-DD


class TransactionDraftSchema(BaseModel):
    entry_type: Literal["income", "expense", "transfer"]
    title: str = Field(description="Short descriptive title, max 50 chars")
    description: str = Field(description="Full context of the transaction")
    amount: float = Field(gt=0)
    currency: str = Field(default="ZAR")
    payment_method: Literal["cash", "card", "bank_transfer", "other"]
    transaction_date: str = Field(description="ISO 8601 date YYYY-MM-DD")
    price_inclusive_of_vat: bool = Field(default=False)
    inferred_fields: list[str] = Field(
        default_factory=list,
        description="Field names the AI inferred rather than extracted explicitly",
    )


class ExtractionResult(BaseModel):
    status: Literal["COMPLETE", "NEEDS_CLARIFICATION"]
    transaction: Optional[TransactionDraftSchema] = None
    clarification_question: Optional[str] = Field(
        default=None,
        description="Question to ask user if status is NEEDS_CLARIFICATION",
    )
    confidence: float = Field(ge=0.0, le=1.0)


class TaxClassificationResult(BaseModel):
    tax_code: Optional[str] = None
    tax_category: Literal["Income", "Expense", "Deduction", "Credit"]
    tax_type: str = Field(description="Human-readable label e.g. 'Entertainment Expenses'")
    tax_treatment: str = Field(description="Deductibility and VAT treatment description")
    confidence: float = Field(ge=0.0, le=1.0)
    note: str = Field(description="Brief reasoning for the classification")


class RiskEvaluationResult(BaseModel):
    flags: list[
        Literal[
            "PERSONAL_EXPENSE",
            "UNCERTAIN_PAYMENT_METHOD",
            "UNCERTAIN_DATE",
            "UNCERTAIN_TAX_CODE",
            "MISSING_DOCUMENTATION",
            "UNUSUAL_AMOUNT",
            "HIGH_RISK",
        ]
    ] = Field(default_factory=list)
    severity: Literal["LOW", "MEDIUM", "HIGH"]
    note: str = Field(description="Explanation of the risk assessment")
