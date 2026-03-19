from fastapi import APIRouter, Depends, HTTPException
from dependency_injector.wiring import inject, Provide

from app.domain.entities.jurisdiction import TaxJurisdictionConfig, JurisdictionSummary
from app.domain.repositories.jurisdiction_repository import JurisdictionRepository
from app.domain.exceptions import JurisdictionNotFoundError
from app.container import ApplicationContainer

router = APIRouter()


@router.get("/jurisdictions", response_model=list[JurisdictionSummary])
@inject
async def list_jurisdictions(
    repo: JurisdictionRepository = Depends(Provide[ApplicationContainer.jurisdiction_repository]),
) -> list[JurisdictionSummary]:
    """List all available tax jurisdictions."""
    return repo.list_available()


@router.get("/jurisdictions/{code}", response_model=TaxJurisdictionConfig)
@inject
async def get_jurisdiction(
    code: str,
    repo: JurisdictionRepository = Depends(Provide[ApplicationContainer.jurisdiction_repository]),
) -> TaxJurisdictionConfig:
    """Return the full config for a jurisdiction including brackets, rates, and rules."""
    try:
        return repo.get(code.upper())
    except JurisdictionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/jurisdictions/{code}/tax-codes")
@inject
async def get_tax_codes(
    code: str,
    repo: JurisdictionRepository = Depends(Provide[ApplicationContainer.jurisdiction_repository]),
) -> list[dict]:
    """Return all tax classification codes for a jurisdiction."""
    try:
        return repo.get_tax_codes(code.upper())
    except JurisdictionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
