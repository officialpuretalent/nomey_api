"""
Chat node — handles SMALL_TALK, QUESTION, and TAX_QUESTION intents.
Streams a conversational response using the full message history as context.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage, SystemMessage

from app.agent.llm import get_llm
from app.agent.state import AgentState
from app.core.config import get_settings


_SYSTEM_PROMPT = """You are Nomey, a friendly and knowledgeable financial assistant
specialising in {jurisdiction} tax and personal finance. You help users track
transactions, understand tax implications, and manage their finances.

Be concise, accurate, and conversational. When answering tax questions, always
clarify that your answers are informational and not formal tax advice.

Today's date: {today}."""


async def chat(state: AgentState) -> dict:
    from datetime import date

    settings = get_settings()
    jurisdiction = state.get("jurisdiction_code", settings.default_jurisdiction)

    system = _SYSTEM_PROMPT.format(
        jurisdiction=jurisdiction,
        today=date.today().isoformat(),
    )

    llm = get_llm(temperature=0.7)
    messages = [SystemMessage(content=system)] + list(state.get("messages", []))

    response = await llm.ainvoke(messages)
    text = response.content if hasattr(response, "content") else str(response)

    return {
        "messages": [AIMessage(content=text)],
        "response_text": text,
    }
