from __future__ import annotations
from pydantic import BaseModel, Field
from datetime import datetime, timezone


class TaxCalculationResult(BaseModel):
    """
    Output of the pure tax calculator.
    All monetary values are in the jurisdiction's native currency.
    """

    jurisdiction_code: str
    tax_year: str
    currency_code: str
    currency_symbol: str

    # Inputs (echoed back for audit trail)
    total_income: float
    total_expenses: float
    deductible_expenses: float

    # Computed
    taxable_income: float
    gross_tax: float
    primary_rebate: float
    net_tax: float
    effective_tax_rate: float = Field(ge=0.0, le=1.0)
    tax_bracket_label: str

    # Consumption tax indicator
    consumption_tax_registration_applicable: bool

    calculated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
