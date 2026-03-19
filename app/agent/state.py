"""
AgentState — the single object that flows through every node in the LangGraph graph.

Uses add_messages reducer so messages are appended, never overwritten.
All other fields are plain values; nodes return a partial dict with only the
keys they touch — LangGraph merges it into the current state.
"""

from __future__ import annotations

from typing import Annotated, Any, Optional
from typing_extensions import TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    # ── Identity ──────────────────────────────────────────────────────────────
    session_id: str
    user_id: str
    jurisdiction_code: str        # e.g. "ZA" — loaded from user profile

    # ── Conversation ──────────────────────────────────────────────────────────
    # add_messages reducer: new messages are appended, never replace the list
    messages: Annotated[list[BaseMessage], add_messages]

    # ── Raw input (set by the endpoint before invoking the graph) ─────────────
    raw_text: str
    image_base64: Optional[str]
    image_mime_type: Optional[str]    # e.g. "image/jpeg"

    # ── Routing ───────────────────────────────────────────────────────────────
    intent: Optional[str]             # LOG_TRANSACTION | SHOW_TRANSACTIONS | QUESTION | ...

    # ── Transaction pipeline ──────────────────────────────────────────────────
    transaction_draft: Optional[dict]
    extraction_status: Optional[str]  # COMPLETE | NEEDS_CLARIFICATION

    # ── Classification ────────────────────────────────────────────────────────
    tax_classification: Optional[dict]
    risk_evaluation: Optional[dict]

    # ── Flow control ──────────────────────────────────────────────────────────
    # Both are set by confirm_transaction node after interrupt() resolves.
    # confirmed=True → save_transaction runs; confirmed=False → graph ends.
    confirmed: bool

    # ── Output ────────────────────────────────────────────────────────────────
    response_text: Optional[str]
    saved_transaction_id: Optional[int]
    query_results: Optional[list[dict[str, Any]]]
