"""
Agent graph — the LangGraph StateGraph that powers the Nomey AI backend.

Flow:
  START
    → classify_intent
        → chat               (SMALL_TALK / QUESTION / TAX_QUESTION)
        → extract_transaction (LOG_TRANSACTION)
            ⏸ interrupt if NEEDS_CLARIFICATION
            → classify_tax
            → evaluate_risk
            → confirm_transaction
                ⏸ interrupt — show summary, await user confirmation
                → save_transaction  (confirmed=True)
                → END               (confirmed=False)
        → query_transactions  (SHOW_TRANSACTIONS)
    → END
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.agent.nodes.chat import chat
from app.agent.nodes.classify_tax import classify_tax
from app.agent.nodes.confirm_transaction import confirm_transaction, route_confirmation
from app.agent.nodes.evaluate_risk import evaluate_risk
from app.agent.nodes.extract_transaction import extract_transaction
from app.agent.nodes.intent_router import classify_intent, route_intent
from app.agent.nodes.query_transactions import query_transactions
from app.agent.nodes.save_transaction import save_transaction
from app.agent.state import AgentState


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    # ── Nodes ─────────────────────────────────────────────────────────────────
    builder.add_node("classify_intent", classify_intent)
    builder.add_node("chat", chat)
    builder.add_node("extract_transaction", extract_transaction)
    builder.add_node("classify_tax", classify_tax)
    builder.add_node("evaluate_risk", evaluate_risk)
    builder.add_node("confirm_transaction", confirm_transaction)
    builder.add_node("save_transaction", save_transaction)
    builder.add_node("query_transactions", query_transactions)

    # ── Edges ─────────────────────────────────────────────────────────────────
    builder.add_edge(START, "classify_intent")

    # Intent routes
    builder.add_conditional_edges(
        "classify_intent",
        route_intent,
        {
            "chat": "chat",
            "extract_transaction": "extract_transaction",
            "query_transactions": "query_transactions",
        },
    )

    # Chat path → done
    builder.add_edge("chat", END)

    # Transaction pipeline: extract → classify → risk → confirm
    builder.add_edge("extract_transaction", "classify_tax")
    builder.add_edge("classify_tax", "evaluate_risk")
    builder.add_edge("evaluate_risk", "confirm_transaction")

    # After confirmation: save or cancel
    builder.add_conditional_edges(
        "confirm_transaction",
        route_confirmation,
        {
            "save_transaction": "save_transaction",
            "__end__": END,
        },
    )

    builder.add_edge("save_transaction", END)

    # Query path → done
    builder.add_edge("query_transactions", END)

    return builder


# Compiled graph is created in main.py lifespan with the Postgres checkpointer.
# This module only exports the builder so it can be compiled with any checkpointer
# (including MemorySaver for tests).
graph_builder = build_graph()
