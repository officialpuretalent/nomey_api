"""
Save transaction node — writes the confirmed transaction to PostgreSQL.

Only reached after confirm_transaction resolves with confirmed=True.
"""

from __future__ import annotations

from datetime import date

from langchain_core.messages import AIMessage

from app.agent.state import AgentState
from app.infrastructure.db.repositories.transaction_repo import TransactionRepository
from app.infrastructure.db.session import get_session


async def save_transaction(state: AgentState) -> dict:
    draft = state.get("transaction_draft") or {}
    tax = state.get("tax_classification") or {}
    risk = state.get("risk_evaluation") or {}

    # Parse date string → date object
    raw_date = draft.get("transaction_date", date.today().isoformat())
    try:
        tx_date = date.fromisoformat(raw_date)
    except ValueError:
        tx_date = date.today()

    async with get_session() as session:
        repo = TransactionRepository(session)
        tx = await repo.create(
            user_id=state["user_id"],
            session_id=state.get("session_id"),
            entry_type=draft.get("entry_type", "expense"),
            title=draft.get("title", "Untitled"),
            description=draft.get("description", ""),
            amount=float(draft.get("amount", 0)),
            currency=draft.get("currency", "ZAR"),
            payment_method=draft.get("payment_method", "other"),
            transaction_date=tx_date,
            jurisdiction_code=state.get("jurisdiction_code", "ZA"),
            tax_code=tax.get("tax_code"),
            tax_category=tax.get("tax_category"),
            tax_type=tax.get("tax_type"),
            tax_treatment=tax.get("tax_treatment"),
            vat_registered=draft.get("vat_registered", False),
            price_inclusive_of_vat=draft.get("price_inclusive_of_vat", False),
            risk_flags=risk.get("flags", []),
            risk_severity=risk.get("severity"),
            audit_note=risk.get("note"),
            extraction_confidence=None,
            classification_confidence=tax.get("confidence"),
        )
        tx_id = tx.id

    response = (
        f"Done! I've logged **{draft.get('title')}** — "
        f"{draft.get('currency', 'ZAR')} {draft.get('amount'):,.2f} "
        f"({draft.get('entry_type')}) under {tax.get('tax_type', 'Uncategorised')}."
    )
    if risk.get("severity") in ("MEDIUM", "HIGH"):
        response += f"\n\n⚠️ Risk note: {risk.get('note')}"

    return {
        "saved_transaction_id": tx_id,
        "response_text": response,
        "messages": [AIMessage(content=response)],
    }
