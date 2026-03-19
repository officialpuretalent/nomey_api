from fastapi import APIRouter, Depends, HTTPException
from dependency_injector.wiring import inject, Provide

from app.application.commands import CalculateTaxCommand
from app.domain.value_objects.tax_calculation import TaxCalculationResult
from app.application.use_cases.calculate_tax import CalculateTaxUseCase
from app.domain.exceptions import JurisdictionNotFoundError, InvalidTaxInputError
from app.container import ApplicationContainer

router = APIRouter()


@router.post("/tax/calculate", response_model=TaxCalculationResult)
@inject
async def calculate_tax(
    request: CalculateTaxCommand,
    use_case: CalculateTaxUseCase = Depends(Provide[ApplicationContainer.calculate_tax_use_case]),
) -> TaxCalculationResult:
    """Deterministic income tax calculation. No AI — pure arithmetic against the jurisdiction config."""
    try:
        return use_case.execute(request)
    except JurisdictionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except InvalidTaxInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
