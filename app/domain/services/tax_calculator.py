"""
TaxCalculatorService — pure domain service, no external dependencies.

This is a class rather than a module-level function so it can be:
  - Injected via the DI container
  - Subclassed for jurisdiction-specific overrides (e.g. corporate tax)
  - Mocked cleanly in tests without patching module globals
"""

from __future__ import annotations

from app.domain.entities.jurisdiction import TaxJurisdictionConfig
from app.domain.value_objects.tax_calculation import TaxCalculationResult
from app.domain.exceptions import InvalidTaxInputError


class TaxCalculatorService:
    """
    Calculates income tax liability for any jurisdiction whose config is
    expressed as a TaxJurisdictionConfig.

    Rules encoded here are universal:
      - taxable_income = max(0, total_income - deductible_expenses)
      - bracket lookup (ordered, lower-inclusive)
      - primary rebate applied (age-threshold-free rebate)
      - effective_rate measured against total income (real burden, not marginal)
    """

    def calculate(
        self,
        total_income: float,
        total_expenses: float,
        deductible_expenses: float,
        config: TaxJurisdictionConfig,
    ) -> TaxCalculationResult:
        self._validate(total_income, total_expenses, deductible_expenses)

        taxable_income = max(0.0, total_income - deductible_expenses)
        bracket = self._find_bracket(taxable_income, config)

        gross_tax = bracket.base_tax + (taxable_income - bracket.min) * bracket.rate
        primary_rebate = config.primary_rebate
        net_tax = max(0.0, gross_tax - primary_rebate)
        effective_rate = net_tax / total_income if total_income > 0 else 0.0

        ct = config.consumption_tax
        consumption_tax_applicable = total_income >= ct.registration_threshold * 0.8

        return TaxCalculationResult(
            jurisdiction_code=config.code,
            tax_year=config.tax_year,
            currency_code=config.currency_code,
            currency_symbol=config.currency_symbol,
            total_income=round(total_income, 2),
            total_expenses=round(total_expenses, 2),
            deductible_expenses=round(deductible_expenses, 2),
            taxable_income=round(taxable_income, 2),
            gross_tax=round(gross_tax, 2),
            primary_rebate=round(primary_rebate, 2),
            net_tax=round(net_tax, 2),
            effective_tax_rate=round(effective_rate, 6),
            tax_bracket_label=bracket.label,
            consumption_tax_registration_applicable=consumption_tax_applicable,
        )

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _validate(
        self,
        total_income: float,
        total_expenses: float,
        deductible_expenses: float,
    ) -> None:
        if total_income < 0 or total_expenses < 0 or deductible_expenses < 0:
            raise InvalidTaxInputError("Income and expense values must be non-negative.")
        if deductible_expenses > total_expenses:
            raise InvalidTaxInputError(
                "deductible_expenses cannot exceed total_expenses."
            )

    def _find_bracket(self, taxable_income: float, config: TaxJurisdictionConfig):
        for bracket in config.income_tax.brackets:
            if bracket.max is None or taxable_income <= bracket.max:
                return bracket
        return config.income_tax.brackets[-1]
