"""
Pydantic models for a TaxJurisdiction.

Every market is expressed as a single TaxJurisdictionConfig document.
The tax engine never hardcodes country-specific values — it always reads from
the active jurisdiction. Adding a new market means writing a new config file.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional


class TaxBracket(BaseModel):
    min: float
    max: Optional[float] = None  # None = no upper limit (top bracket)
    rate: float = Field(ge=0.0, le=1.0)
    base_tax: float = Field(ge=0.0)
    label: str


class TaxRebate(BaseModel):
    name: str  # "primary", "secondary", "tertiary"
    amount: float = Field(ge=0.0)
    age_threshold: Optional[int] = None  # None = applies to everyone


class IncomeTaxConfig(BaseModel):
    filing_threshold: float  # Income below this — no tax obligation
    brackets: list[TaxBracket]
    rebates: list[TaxRebate]


class ConsumptionTaxConfig(BaseModel):
    name: str  # "VAT", "GST", "HST" — varies by market
    rate: float = Field(ge=0.0, le=1.0)
    registration_threshold: float  # Annual turnover above which registration is mandatory
    invoice_required_above: float  # Minimum amount requiring a formal tax invoice
    is_inclusive_by_default: bool = False


class DeductibilityRule(BaseModel):
    code: str  # Machine-readable identifier, e.g. "CAPITAL_ASSET_THRESHOLD"
    description: str  # Human-readable explanation
    threshold: Optional[float] = None  # Monetary trigger if applicable
    section_reference: Optional[str] = None  # e.g. "Section 11(e)"


class RiskRule(BaseModel):
    """
    Defines the ONLY valid risk flags for this jurisdiction.
    The AI must pick from this whitelist — unknown flags are rejected.
    """

    flag: str  # e.g. "MIXED_USE_WARNING" — this is what the AI returns
    description: str
    severity: str = Field(pattern="^(HIGH|MEDIUM|LOW)$")
    trigger_condition: str  # Prose description of when to trigger (for the prompt)


class TaxJurisdictionConfig(BaseModel):
    code: str  # ISO country code — "ZA", "GB", "AU", "KE"
    name: str
    tax_year: str
    currency_code: str
    currency_symbol: str
    locale: str
    income_tax: IncomeTaxConfig
    consumption_tax: ConsumptionTaxConfig
    deductibility_rules: list[DeductibilityRule]
    risk_rules: list[RiskRule]

    @property
    def valid_risk_flags(self) -> set[str]:
        return {r.flag for r in self.risk_rules}

    @property
    def primary_rebate(self) -> float:
        """Rebate with no age threshold — applied to all taxpayers."""
        for rebate in self.income_tax.rebates:
            if rebate.age_threshold is None:
                return rebate.amount
        return 0.0


class JurisdictionSummary(BaseModel):
    """Lightweight summary returned by GET /jurisdictions."""

    code: str
    name: str
    tax_year: str
    currency_code: str
    currency_symbol: str
