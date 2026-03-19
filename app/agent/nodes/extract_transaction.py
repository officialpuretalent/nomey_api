"""
Extract transaction node — Stage 1 of the transaction pipeline.

Uses Gemini Vision (if image provided) to extract structured transaction data.
If the extraction is incomplete, interrupt() pauses the graph and returns a
clarification question to the user. On resume, extraction re-runs with the
user's answer appended to context.
"""

from __future__ import annotations

import pathlib

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import interrupt

from app.agent.llm import get_structured_llm
from app.agent.schemas import ExtractionResult
from app.agent.state import AgentState
from app.core.config import get_settings


def _build_system_prompt(jurisdiction: str) -> str:
    root = pathlib.Path(__file__).parent.parent.parent
    template = (root / "prompts" / "extractor.txt").read_text()
    from datetime import date
    return template.format(
        jurisdiction_code=jurisdiction,
        current_date=date.today().isoformat(),
    )


def _build_user_message(state: AgentState) -> HumanMessage:
    content: list = []

    if state.get("image_base64"):
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:{state.get('image_mime_type', 'image/jpeg')};base64,{state['image_base64']}"
            },
        })

    content.append({"type": "text", "text": state["raw_text"]})
    return HumanMessage(content=content)


async def extract_transaction(state: AgentState) -> dict:
    settings = get_settings()
    jurisdiction = state.get("jurisdiction_code", settings.default_jurisdiction)

    system_prompt = _build_system_prompt(jurisdiction)
    llm = get_structured_llm(ExtractionResult, temperature=0.0)

    messages = [
        SystemMessage(content=system_prompt),
        *list(state.get("messages", [])),
        _build_user_message(state),
    ]

    result: ExtractionResult = await llm.ainvoke(messages)

    if result.status == "NEEDS_CLARIFICATION" or result.confidence < settings.extraction_min_confidence:
        question = result.clarification_question or "Could you provide more details about this transaction?"
        # interrupt() pauses the graph here and surfaces the question to the client.
        # On resume, `clarification` receives whatever the user replied with.
        # The node re-executes from the top, but now state["raw_text"] contains
        # the clarification answer (set by the endpoint before resuming).
        interrupt({
            "type": "clarification",
            "question": question,
        })

    draft = result.transaction
    return {
        "transaction_draft": draft.model_dump() if draft else None,
        "extraction_status": "COMPLETE",
    }
