"""
Shared test fixtures — uses real jurisdiction configs so config mistakes
are caught in tests, not in production.
"""

import pytest
from app.domain.entities.jurisdiction import TaxJurisdictionConfig
from app.infrastructure.persistence.json_jurisdiction_repository import JsonJurisdictionRepository


@pytest.fixture(scope="session")
def repo() -> JsonJurisdictionRepository:
    return JsonJurisdictionRepository()


@pytest.fixture(scope="session")
def za_config(repo: JsonJurisdictionRepository) -> TaxJurisdictionConfig:
    return repo.get("ZA")


@pytest.fixture(scope="session")
def za_tax_codes(repo: JsonJurisdictionRepository) -> list[dict]:
    return repo.get_tax_codes("ZA")
