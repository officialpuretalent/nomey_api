"""
Classify tax node — Stage 2 of the transaction pipeline.

Assigns a jurisdiction-specific tax code to the extracted transaction draft.
"""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm import get_structured_llm
from app.agent.schemas import TaxClassificationResult
from app.agent.state import AgentState
from app.core.config import get_settings
from app.infrastructure.ai.prompt_builder import PromptBuilderService
from app.infrastructure.persistence.json_jurisdiction_repository import JsonJurisdictionRepository


_repo = JsonJurisdictionRepository()


async def classify_tax(state: AgentState) -> dict:
    settings = get_settings()
    jurisdiction = state.get("jurisdiction_code", settings.default_jurisdiction)
    draft = state.get("transaction_draft") or {}
    entry_type = draft.get("entry_type", "expense")

    config = _repo.get(jurisdiction.upper())
    tax_codes = _repo.get_tax_codes(jurisdiction.upper())
    prompt_builder = PromptBuilderService(config, tax_codes)
    system_prompt = prompt_builder.build_classifier_prompt(entry_type)

    llm = get_structured_llm(TaxClassificationResult, temperature=0.0)

    result: TaxClassificationResult = await llm.ainvoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=json.dumps(draft, indent=2)),
    ])

    return {"tax_classification": result.model_dump()}
