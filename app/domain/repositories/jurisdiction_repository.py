"""
Abstract repository interface for jurisdiction data.

The domain declares what it needs; the infrastructure layer fulfils it.
This inversion means the domain never knows how data is stored —
file system today, Firestore Remote Config tomorrow, no domain changes needed.
"""

from __future__ import annotations
from abc import ABC, abstractmethod

from app.domain.entities.jurisdiction import TaxJurisdictionConfig, JurisdictionSummary


class JurisdictionRepository(ABC):

    @abstractmethod
    def get(self, code: str) -> TaxJurisdictionConfig:
        """
        Return the full config for a jurisdiction.
        Raises JurisdictionNotFoundError if the code is not supported.
        """

    @abstractmethod
    def get_tax_codes(self, code: str) -> list[dict]:
        """
        Return the raw tax code list for a jurisdiction.
        Raises JurisdictionNotFoundError if the code is not supported.
        """

    @abstractmethod
    def list_available(self) -> list[JurisdictionSummary]:
        """Return a summary of all available jurisdictions."""
