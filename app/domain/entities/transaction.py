"""
Transaction models — jurisdiction-agnostic.

Key difference from the Flutter entity: the field is `tax_code` (generic),
not `sars_source_code` (SA-specific). `jurisdiction_code` records which tax
system classified it, so records remain interpretable across markets.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class EntryType(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"
    TRANSFER = "transfer"


class PaymentMethod(str, Enum):
    CASH = "cash"
    CARD = "card"
    BANK_TRANSFER = "bank_transfer"
    OTHER = "other"


class RiskSeverity(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class TransactionMetadata(BaseModel):
    date_is_inferred: bool = False
    amount_is_estimated: bool = False


class ClassifiedTransaction(BaseModel):
    """
    A fully classified transaction returned by the /process endpoint.
    This is what gets persisted in Firestore.
    """

    # Core fields
    entry_type: EntryType
    title: str
    description: str
    amount: float = Field(gt=0)
    currency: str
    payment_method: PaymentMethod
    transaction_date: str  # ISO 8601: YYYY-MM-DD
    merchant: Optional[str] = None

    # Tax classification — jurisdiction-agnostic naming
    jurisdiction_code: str  # "ZA", "GB", "AU"
    tax_code: Optional[str] = None  # The actual code value, e.g. "3616"
    tax_category: Optional[str] = None  # "Income", "Expense", "Deduction", "Credit"
    tax_type: Optional[str] = None  # Human label, e.g. "Independent Contractor Income"
    tax_treatment: Optional[str] = None
    is_deductible: bool = False
    requires_apportionment: bool = False

    # VAT / consumption tax
    vat_registered: bool = False
    price_inclusive_of_vat: bool = False
    can_claim_input_vat: bool = False
    vat_treatment: Optional[str] = None

    # Risk
    risk_flags: list[str] = []
    risk_severity: Optional[RiskSeverity] = None
    audit_note: Optional[str] = None
    action_required: Optional[str] = None

    # Confidence — stored so the UI can surface low-confidence records
    extraction_confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    classification_confidence: float = Field(ge=0.0, le=1.0, default=1.0)

    # Data quality
    metadata: TransactionMetadata = TransactionMetadata()
