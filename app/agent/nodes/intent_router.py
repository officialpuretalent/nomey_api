"""
Intent router node — classifies what the user wants to do.
Returns the intent field so the graph's conditional edge can route accordingly.
"""

from __future__ import annotations

import json
from datetime import date

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm import get_structured_llm
from app.agent.schemas import IntentResult
from app.agent.state import AgentState
from app.core.config import get_settings


async def classify_intent(state: AgentState) -> dict:
    settings = get_settings()
    jurisdiction = state.get("jurisdiction_code", settings.default_jurisdiction)

    prompt_path = (
        __file__
        .replace("nodes/intent_router.py", "")
        .replace("agent/", "")
        + "prompts/intent.txt"
    )
    # resolve relative to project root
    import pathlib
    root = pathlib.Path(__file__).parent.parent.parent  # app/
    template = (root / "prompts" / "intent.txt").read_text()
    system_prompt = template.format(
        current_date=date.today().isoformat(),
        jurisdiction_code=jurisdiction,
    )

    llm = get_structured_llm(IntentResult, temperature=0.1)
    result: IntentResult = await llm.ainvoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=state["raw_text"]),
    ])

    return {"intent": result.intent}


def route_intent(state: AgentState) -> str:
    """Conditional edge — maps intent to the next node name."""
    intent = state.get("intent", "SMALL_TALK")
    mapping = {
        "LOG_TRANSACTION": "extract_transaction",
        "SHOW_TRANSACTIONS": "query_transactions",
        "TAX_QUESTION": "chat",
        "SMALL_TALK": "chat",
        "QUESTION": "chat",
    }
    return mapping.get(intent, "chat")
