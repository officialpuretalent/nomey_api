"""
GET  /v1/transactions        — list transactions for the authenticated user
GET  /v1/transactions/{id}   — single transaction detail
DELETE /v1/transactions/{id} — delete a transaction
"""

from __future__ import annotations

from typing import Optional
from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.infrastructure.db.repositories.transaction_repo import TransactionRepository
from app.infrastructure.db.session import get_session

router = APIRouter()


@router.get("/transactions")
async def list_transactions(
    user_id: str = Query(...),
    entry_type: Optional[str] = Query(default=None),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
):
    async with get_session() as session:
        repo = TransactionRepository(session)
        txs = await repo.list(
            user_id,
            entry_type=entry_type,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
            offset=offset,
        )
    return [
        {
            "id": t.id,
            "entry_type": t.entry_type,
            "title": t.title,
            "description": t.description,
            "amount": float(t.amount),
            "currency": t.currency,
            "payment_method": t.payment_method,
            "transaction_date": t.transaction_date.isoformat(),
            "tax_code": t.tax_code,
            "tax_category": t.tax_category,
            "tax_type": t.tax_type,
            "risk_flags": t.risk_flags,
            "risk_severity": t.risk_severity,
            "created_at": t.created_at.isoformat(),
        }
        for t in txs
    ]


@router.get("/transactions/{transaction_id}")
async def get_transaction(transaction_id: int, user_id: str = Query(...)):
    async with get_session() as session:
        repo = TransactionRepository(session)
        tx = await repo.get(transaction_id, user_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {
        "id": tx.id,
        "entry_type": tx.entry_type,
        "title": tx.title,
        "description": tx.description,
        "amount": float(tx.amount),
        "currency": tx.currency,
        "payment_method": tx.payment_method,
        "transaction_date": tx.transaction_date.isoformat(),
        "jurisdiction_code": tx.jurisdiction_code,
        "tax_code": tx.tax_code,
        "tax_category": tx.tax_category,
        "tax_type": tx.tax_type,
        "tax_treatment": tx.tax_treatment,
        "vat_registered": tx.vat_registered,
        "price_inclusive_of_vat": tx.price_inclusive_of_vat,
        "can_claim_input_vat": tx.can_claim_input_vat,
        "risk_flags": tx.risk_flags,
        "risk_severity": tx.risk_severity,
        "audit_note": tx.audit_note,
        "extraction_confidence": float(tx.extraction_confidence) if tx.extraction_confidence else None,
        "classification_confidence": float(tx.classification_confidence) if tx.classification_confidence else None,
        "attachments": tx.attachments,
        "created_at": tx.created_at.isoformat(),
    }


@router.delete("/transactions/{transaction_id}", status_code=204)
async def delete_transaction(transaction_id: int, user_id: str = Query(...)):
    async with get_session() as session:
        repo = TransactionRepository(session)
        deleted = await repo.delete(transaction_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Transaction not found")
