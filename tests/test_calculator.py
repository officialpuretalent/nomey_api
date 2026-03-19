"""
TaxCalculatorService tests — the most critical suite in this codebase.

Wrong calculations = wrong tax filings = legal exposure.
All expected values are manually computed from the SARS 2025/2026 schedule
(brackets frozen from 2024/2025 — no inflation adjustment per 2025 Budget Speech).
"""

import pytest
from app.domain.services.tax_calculator import TaxCalculatorService
from app.domain.entities.jurisdiction import TaxJurisdictionConfig
from app.domain.exceptions import InvalidTaxInputError


@pytest.fixture(scope="module")
def calculator() -> TaxCalculatorService:
    return TaxCalculatorService()


def test_zero_income(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(0, 0, 0, za_config)
    assert result.taxable_income == 0.0
    assert result.gross_tax == 0.0
    assert result.net_tax == 0.0
    assert result.effective_tax_rate == 0.0


def test_income_below_filing_threshold(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    """Income below R95,750 — gross tax < primary rebate → net tax = 0."""
    result = calculator.calculate(90_000, 0, 0, za_config)
    assert result.net_tax == 0.0


def test_bracket_1_no_deductions(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    """
    R200,000 — bracket 1 (18%).
    gross_tax = 200_000 * 0.18 = 36_000
    net_tax   = max(0, 36_000 - 17_235) = 18_765
    """
    result = calculator.calculate(200_000, 0, 0, za_config)
    assert result.taxable_income == 200_000.0
    assert result.gross_tax == pytest.approx(36_000.0, abs=1)
    assert result.net_tax == pytest.approx(18_765.0, abs=1)
    assert result.tax_bracket_label == "R0 - R237,100"


def test_bracket_2_boundary(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    """
    R300,000 — bracket 2 (26%, base R42,678).
    gross_tax = 42_678 + (300_000 - 237_100) * 0.26 = 42_678 + 16_354 = 59_032
    net_tax   = 59_032 - 17_235 = 41_797
    """
    result = calculator.calculate(300_000, 0, 0, za_config)
    assert result.tax_bracket_label == "R237,101 - R370,500"
    assert result.gross_tax == pytest.approx(59_032.0, abs=1)
    assert result.net_tax == pytest.approx(41_797.0, abs=1)


def test_bracket_7_top_rate(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    """Top bracket (45%) — R2,000,000 income."""
    result = calculator.calculate(2_000_000, 0, 0, za_config)
    assert result.tax_bracket_label == "R1,817,001+"
    # gross_tax = 644_258 + (2_000_000 - 1_817_000) * 0.45 = 644_258 + 82_350 = 726_608
    assert result.gross_tax == pytest.approx(726_608.0, abs=1)


def test_deductions_reduce_taxable_income(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(300_000, 150_000, 100_000, za_config)
    assert result.taxable_income == 200_000.0


def test_deductions_floor_at_zero(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(50_000, 80_000, 80_000, za_config)
    assert result.taxable_income == 0.0
    assert result.net_tax == 0.0


def test_effective_rate_against_total_income(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(300_000, 0, 0, za_config)
    expected = result.net_tax / 300_000
    assert result.effective_tax_rate == pytest.approx(expected, rel=1e-4)


def test_consumption_tax_warning_at_80_pct(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(800_000, 0, 0, za_config)
    assert result.consumption_tax_registration_applicable is True


def test_no_consumption_tax_warning_below_threshold(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(500_000, 0, 0, za_config)
    assert result.consumption_tax_registration_applicable is False


def test_negative_income_raises(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    with pytest.raises(InvalidTaxInputError):
        calculator.calculate(-1, 0, 0, za_config)


def test_deductible_exceeds_total_raises(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    with pytest.raises(InvalidTaxInputError):
        calculator.calculate(100_000, 50_000, 60_000, za_config)


def test_tax_year_is_2025_2026(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(200_000, 0, 0, za_config)
    assert result.tax_year == "2025/2026"


def test_jurisdiction_metadata_in_result(calculator: TaxCalculatorService, za_config: TaxJurisdictionConfig):
    result = calculator.calculate(200_000, 0, 0, za_config)
    assert result.jurisdiction_code == "ZA"
    assert result.currency_code == "ZAR"
    assert result.currency_symbol == "R"
