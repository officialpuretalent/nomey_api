"""
Evaluate risk node — Stage 3 of the transaction pipeline.

Flags potentially non-deductible, audit-risky, or ambiguous transactions.
"""

from __future__ import annotations

import json
import pathlib

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm import get_structured_llm
from app.agent.schemas import RiskEvaluationResult
from app.agent.state import AgentState
from app.core.config import get_settings


def _build_system_prompt(jurisdiction: str, vat_registered: bool) -> str:
    root = pathlib.Path(__file__).parent.parent.parent
    template = (root / "prompts" / "risk_evaluator.txt").read_text()
    return template.format(
        jurisdiction_code=jurisdiction,
        vat_registered=str(vat_registered).lower(),
    )


async def evaluate_risk(state: AgentState) -> dict:
    settings = get_settings()
    jurisdiction = state.get("jurisdiction_code", settings.default_jurisdiction)

    draft = state.get("transaction_draft") or {}
    tax = state.get("tax_classification") or {}
    vat_registered = draft.get("vat_registered", False)

    system_prompt = _build_system_prompt(jurisdiction, vat_registered)
    llm = get_structured_llm(RiskEvaluationResult, temperature=0.1)

    payload = json.dumps({
        "transaction": draft,
        "tax_classification": tax,
    }, indent=2)

    result: RiskEvaluationResult = await llm.ainvoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=payload),
    ])

    return {"risk_evaluation": result.model_dump()}
