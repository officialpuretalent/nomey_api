"""
Query transactions node — handles SHOW_TRANSACTIONS intent.

Fetches transactions from the DB and formats a natural language summary.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agent.llm import get_llm
from app.agent.state import AgentState
from app.infrastructure.db.repositories.transaction_repo import TransactionRepository
from app.infrastructure.db.session import get_session


_SUMMARISE_PROMPT = """You are a financial assistant. Summarise the following
transactions for the user in a clear, concise way. Include totals by type,
notable amounts, and any patterns you notice. Be conversational."""


async def query_transactions(state: AgentState) -> dict:
    async with get_session() as session:
        repo = TransactionRepository(session)
        transactions = await repo.list(state["user_id"], limit=50)

    if not transactions:
        text = "You don't have any transactions logged yet. Send me a message like *'I spent R500 on lunch'* to get started."
        return {
            "query_results": [],
            "response_text": text,
            "messages": [AIMessage(content=text)],
        }

    tx_list = [
        {
            "id": t.id,
            "title": t.title,
            "entry_type": t.entry_type,
            "amount": float(t.amount),
            "currency": t.currency,
            "date": t.transaction_date.isoformat(),
            "tax_code": t.tax_code,
            "risk_severity": t.risk_severity,
        }
        for t in transactions
    ]

    import json
    llm = get_llm(temperature=0.3)
    response = await llm.ainvoke([
        SystemMessage(content=_SUMMARISE_PROMPT),
        *list(state.get("messages", [])),
        HumanMessage(content=f"User query: {state['raw_text']}\n\nTransactions:\n{json.dumps(tx_list, indent=2)}"),
    ])
    text = response.content if hasattr(response, "content") else str(response)

    return {
        "query_results": tx_list,
        "response_text": text,
        "messages": [AIMessage(content=text)],
    }
