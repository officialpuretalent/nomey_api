"""
CalculateTaxUseCase — wraps TaxCalculatorService with repository access and events.
"""

from __future__ import annotations

from app.domain.repositories.jurisdiction_repository import JurisdictionRepository
from app.domain.services.tax_calculator import TaxCalculatorService
from app.domain.value_objects.tax_calculation import TaxCalculationResult
from app.domain.events.transaction_events import TaxCalculated
from app.application.commands import CalculateTaxCommand
from app.application.event_bus import EventBus


class CalculateTaxUseCase:
    def __init__(
        self,
        jurisdiction_repository: JurisdictionRepository,
        tax_calculator: TaxCalculatorService,
        event_bus: EventBus,
    ) -> None:
        self._repo = jurisdiction_repository
        self._calculator = tax_calculator
        self._event_bus = event_bus

    def execute(self, command: CalculateTaxCommand) -> TaxCalculationResult:
        config = self._repo.get(command.jurisdiction_code)

        result = self._calculator.calculate(
            total_income=command.total_income,
            total_expenses=command.total_expenses,
            deductible_expenses=command.deductible_expenses,
            config=config,
        )

        self._event_bus.publish(
            TaxCalculated(
                jurisdiction_code=result.jurisdiction_code,
                tax_year=result.tax_year,
                total_income=result.total_income,
                net_tax=result.net_tax,
                effective_tax_rate=result.effective_tax_rate,
            )
        )

        return result
