"""
PromptBuilderService — compiles market-agnostic prompt templates with
jurisdiction-specific context injected at runtime.

Moved to infrastructure because it reads from the filesystem (prompt templates).
The domain layer never touches the filesystem directly.
"""

from __future__ import annotations
import json
from pathlib import Path
from datetime import date
from functools import lru_cache

from app.domain.entities.jurisdiction import TaxJurisdictionConfig

_PROMPTS_DIR = Path(__file__).parent.parent.parent / "prompts"


@lru_cache(maxsize=8)
def _load_template(name: str) -> str:
    path = _PROMPTS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {name}")
    return path.read_text(encoding="utf-8")


class PromptBuilderService:
    def __init__(self, config: TaxJurisdictionConfig, tax_codes: list[dict]) -> None:
        self._config = config
        self._tax_codes = tax_codes

    def build_extractor_prompt(self) -> str:
        template = _load_template("extractor.txt")
        return (
            template
            .replace("{{jurisdiction_name}}", self._config.name)
            .replace("{{currency_code}}", self._config.currency_code)
            .replace("{{currency_symbol}}", self._config.currency_symbol)
            .replace("{{current_date}}", date.today().isoformat())
        )

    def build_classifier_prompt(self, entry_type: str) -> str:
        template = _load_template("classifier.txt")
        relevant_codes = _filter_codes(self._tax_codes, entry_type)
        return (
            template
            .replace("{{jurisdiction_name}}", self._config.name)
            .replace("{{tax_year}}", self._config.tax_year)
            .replace("{{current_date}}", date.today().isoformat())
            .replace("{{deductibility_rules}}", _format_deductibility_rules(self._config))
            .replace("{{tax_code_candidates}}", json.dumps(relevant_codes, indent=2))
        )

    def build_risk_evaluator_prompt(self) -> str:
        template = _load_template("risk_evaluator.txt")
        return (
            template
            .replace("{{jurisdiction_name}}", self._config.name)
            .replace("{{current_date}}", date.today().isoformat())
            .replace("{{risk_rules_list}}", _format_risk_rules_list(self._config))
            .replace("{{risk_flagging_rules}}", _format_risk_flagging_rules(self._config))
        )


def _filter_codes(tax_codes: list[dict], entry_type: str) -> list[dict]:
    target = {"Income", "Credit"} if entry_type == "income" else {"Expense", "Deduction", "Credit"}
    filtered = [c for c in tax_codes if c.get("category") in target]
    return filtered if filtered else tax_codes


def _format_deductibility_rules(config: TaxJurisdictionConfig) -> str:
    lines = []
    for i, rule in enumerate(config.deductibility_rules, 1):
        ref = f" ({rule.section_reference})" if rule.section_reference else ""
        threshold = (
            f" Threshold: {config.currency_symbol}{rule.threshold:,.0f}."
            if rule.threshold
            else ""
        )
        lines.append(f"{i}. [{rule.code}]{ref}: {rule.description}{threshold}")
    return "\n".join(lines)


def _format_risk_rules_list(config: TaxJurisdictionConfig) -> str:
    return "\n".join(
        f"- {r.flag} (severity: {r.severity}): {r.description}"
        for r in config.risk_rules
    )


def _format_risk_flagging_rules(config: TaxJurisdictionConfig) -> str:
    return "\n\n".join(
        f"{i}. {r.flag}\n   Trigger: {r.trigger_condition}\n   Severity: {r.severity}"
        for i, r in enumerate(config.risk_rules, 1)
    )
