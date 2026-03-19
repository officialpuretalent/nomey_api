"""
Transaction domain events.

Each event captures exactly what happened and what data is relevant.
Handlers (audit logger, monitoring, analytics) consume these without
coupling to the use case that produced them.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

from app.domain.events.base import DomainEvent


@dataclass(frozen=True)
class TransactionClassified(DomainEvent):
    """
    Emitted when the full AI pipeline completes and a transaction is
    ready to be saved by the client.
    """

    jurisdiction_code: str = ""
    entry_type: str = ""
    amount: float = 0.0
    tax_code: Optional[str] = None
    tax_category: Optional[str] = None
    risk_flags: tuple[str, ...] = field(default_factory=tuple)
    risk_severity: Optional[str] = None
    extraction_confidence: float = 1.0
    classification_confidence: float = 1.0


@dataclass(frozen=True)
class LowConfidenceDetected(DomainEvent):
    """
    Emitted when AI confidence falls below the configured threshold.
    Use this for monitoring prompt quality and model drift.
    """

    jurisdiction_code: str = ""
    stage: str = ""  # "extraction" | "classification"
    confidence: float = 0.0
    threshold: float = 0.0


@dataclass(frozen=True)
class UnknownTaxCodeReturned(DomainEvent):
    """
    Emitted when Gemini returns a tax code type not in the jurisdiction's
    candidate list. Indicates prompt drift or a jurisdiction config gap.
    Monitoring this over time signals when prompts need updating.
    """

    jurisdiction_code: str = ""
    returned_code: str = ""


@dataclass(frozen=True)
class HighRiskTransactionDetected(DomainEvent):
    """
    Emitted when one or more HIGH severity risk flags are raised.
    Useful for audit trail and for surfacing in a compliance dashboard.
    """

    jurisdiction_code: str = ""
    amount: float = 0.0
    risk_flags: tuple[str, ...] = field(default_factory=tuple)
    audit_note: Optional[str] = None


@dataclass(frozen=True)
class TaxCalculated(DomainEvent):
    """
    Emitted on every successful tax calculation request.
    Useful for analytics (e.g. distribution of effective tax rates).
    """

    jurisdiction_code: str = ""
    tax_year: str = ""
    total_income: float = 0.0
    net_tax: float = 0.0
    effective_tax_rate: float = 0.0
