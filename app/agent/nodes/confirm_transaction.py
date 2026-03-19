"""
Confirm transaction node — Interrupt Point 2.

After the full 3-stage pipeline (extract → classify → risk), the graph pauses
here and returns the complete transaction summary to the client. Nothing is
written to the database until the user explicitly confirms.

On resume:
  - Command(resume=True)  → confirmed=True  → save_transaction runs
  - Command(resume=False) → confirmed=False → graph ends
"""

from __future__ import annotations

from langgraph.types import interrupt

from app.agent.state import AgentState


async def confirm_transaction(state: AgentState) -> dict:
    draft = state.get("transaction_draft") or {}
    tax = state.get("tax_classification") or {}
    risk = state.get("risk_evaluation") or {}

    summary = {
        "type": "confirmation",
        "transaction": {
            "title": draft.get("title"),
            "entry_type": draft.get("entry_type"),
            "amount": draft.get("amount"),
            "currency": draft.get("currency", "ZAR"),
            "date": draft.get("transaction_date"),
            "payment_method": draft.get("payment_method"),
        },
        "tax": {
            "code": tax.get("tax_code"),
            "category": tax.get("tax_category"),
            "type": tax.get("tax_type"),
            "treatment": tax.get("tax_treatment"),
            "confidence": tax.get("confidence"),
        },
        "risk": {
            "severity": risk.get("severity"),
            "flags": risk.get("flags", []),
            "note": risk.get("note"),
        },
    }

    # interrupt() pauses the graph and surfaces `summary` to the client.
    # The client shows the user the transaction summary and asks to confirm.
    # On resume, `confirmed` receives the value passed to Command(resume=...).
    confirmed = interrupt(summary)

    return {"confirmed": bool(confirmed)}


def route_confirmation(state: AgentState) -> str:
    """Conditional edge after confirm_transaction."""
    return "save_transaction" if state.get("confirmed") else "__end__"
