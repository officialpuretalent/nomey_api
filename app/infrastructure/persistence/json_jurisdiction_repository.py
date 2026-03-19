"""
JsonJurisdictionRepository — filesystem implementation of JurisdictionRepository.

Reads jurisdiction configs and tax codes from
    app/jurisdictions/{CODE}/config.json
    app/jurisdictions/{CODE}/tax_codes.json

Results are cached after first load. New market = new directory + JSON files.
No code changes needed.
"""

from __future__ import annotations
import json
from pathlib import Path
from functools import lru_cache

from app.domain.entities.jurisdiction import TaxJurisdictionConfig, JurisdictionSummary
from app.domain.repositories.jurisdiction_repository import JurisdictionRepository
from app.domain.exceptions import JurisdictionNotFoundError

_DATA_DIR = Path(__file__).parent.parent.parent / "jurisdictions"


class JsonJurisdictionRepository(JurisdictionRepository):

    def get(self, code: str) -> TaxJurisdictionConfig:
        return _load_config(code.upper())

    def get_tax_codes(self, code: str) -> list[dict]:
        return _load_tax_codes(code.upper())

    def list_available(self) -> list[JurisdictionSummary]:
        summaries: list[JurisdictionSummary] = []
        for directory in sorted(_DATA_DIR.iterdir()):
            if directory.is_dir() and (directory / "config.json").exists():
                try:
                    config = _load_config(directory.name)
                    summaries.append(
                        JurisdictionSummary(
                            code=config.code,
                            name=config.name,
                            tax_year=config.tax_year,
                            currency_code=config.currency_code,
                            currency_symbol=config.currency_symbol,
                        )
                    )
                except Exception:
                    continue
        return summaries


# ---------------------------------------------------------------------------
# Cached loaders — safe to call on every request
# ---------------------------------------------------------------------------


@lru_cache(maxsize=32)
def _load_config(code: str) -> TaxJurisdictionConfig:
    config_path = _DATA_DIR / code / "config.json"
    if not config_path.exists():
        raise JurisdictionNotFoundError(code)
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    return TaxJurisdictionConfig.model_validate(raw)


@lru_cache(maxsize=32)
def _load_tax_codes(code: str) -> list[dict]:
    codes_path = _DATA_DIR / code / "tax_codes.json"
    if not codes_path.exists():
        raise JurisdictionNotFoundError(code)
    return json.loads(codes_path.read_text(encoding="utf-8"))
