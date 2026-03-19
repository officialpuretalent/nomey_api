"""
Nomey API — application entry point.

Responsibilities:
  1. Lifespan: open Postgres connection pool → setup LangGraph checkpointer →
     compile agent graph → tear down on shutdown
  2. Register domain event handlers (audit logging)
  3. Mount the API router
  4. Handle unhandled exceptions gracefully
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.agent.graph import graph_builder
from app.container import ApplicationContainer
from app.core.config import get_settings
from app.interfaces.api.v1.router import router as v1_router
from app.domain.events.transaction_events import (
    HighRiskTransactionDetected,
    LowConfidenceDetected,
    TaxCalculated,
    TransactionClassified,
    UnknownTaxCodeReturned,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Domain event handlers — decoupled from use cases
# ---------------------------------------------------------------------------

def _on_transaction_classified(event: TransactionClassified) -> None:
    logger.info(
        "TransactionClassified jurisdiction=%s entry_type=%s amount=%.2f "
        "tax_code=%s extraction_conf=%.2f classification_conf=%.2f",
        event.jurisdiction_code, event.entry_type, event.amount,
        event.tax_code or "unknown",
        event.extraction_confidence, event.classification_confidence,
    )

def _on_low_confidence(event: LowConfidenceDetected) -> None:
    logger.warning(
        "LowConfidenceDetected stage=%s jurisdiction=%s confidence=%.2f threshold=%.2f",
        event.stage, event.jurisdiction_code, event.confidence, event.threshold,
    )

def _on_unknown_tax_code(event: UnknownTaxCodeReturned) -> None:
    logger.error(
        "UnknownTaxCodeReturned jurisdiction=%s code='%s'",
        event.jurisdiction_code, event.returned_code,
    )

def _on_high_risk(event: HighRiskTransactionDetected) -> None:
    logger.warning(
        "HighRiskTransactionDetected jurisdiction=%s amount=%.2f flags=%s",
        event.jurisdiction_code, event.amount, event.risk_flags,
    )

def _on_tax_calculated(event: TaxCalculated) -> None:
    logger.info(
        "TaxCalculated jurisdiction=%s tax_year=%s income=%.2f net_tax=%.2f rate=%.2f%%",
        event.jurisdiction_code, event.tax_year, event.total_income,
        event.net_tax, event.effective_tax_rate * 100,
    )


# ---------------------------------------------------------------------------
# Lifespan — runs once at startup and once at shutdown
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    # Open a psycopg connection pool for LangGraph checkpointing.
    # autocommit=True and row_factory=dict_row are both required by
    # AsyncPostgresSaver — missing either causes runtime errors.
    async with AsyncConnectionPool(
        settings.async_database_url.replace("+asyncpg", ""),  # psycopg uses plain postgres:// DSN
        max_size=10,
        kwargs={"autocommit": True, "row_factory": dict_row},
    ) as pool:
        checkpointer = AsyncPostgresSaver(pool)
        # Creates the langgraph_checkpoints / langgraph_writes tables on first run.
        await checkpointer.setup()

        # Compile the agent graph with persistent checkpointing.
        app.state.agent = graph_builder.compile(checkpointer=checkpointer)
        logger.info("Agent graph compiled with Postgres checkpointer")
        yield
    # Pool closed automatically on exit

    logger.info("Nomey API shutdown complete")


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:
    settings = get_settings()

    # Wire the legacy DI container (used by existing classify/calculate endpoints)
    container = ApplicationContainer()
    container.config.from_dict({
        "extraction_min_confidence": settings.extraction_min_confidence,
        "classification_min_confidence": settings.classification_min_confidence,
    })
    container.wire()

    bus = container.event_bus()
    bus.subscribe(TransactionClassified, _on_transaction_classified)
    bus.subscribe(LowConfidenceDetected, _on_low_confidence)
    bus.subscribe(UnknownTaxCodeReturned, _on_unknown_tax_code)
    bus.subscribe(HighRiskTransactionDetected, _on_high_risk)
    bus.subscribe(TaxCalculated, _on_tax_calculated)

    app = FastAPI(
        title="Nomey API",
        description=(
            "AI backend for Nomey — agent orchestration, tax classification, "
            "transaction storage, and chat. All AI logic lives here; the Flutter "
            "app is a pure UI layer."
        ),
        version="2.0.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        lifespan=lifespan,
    )

    app.state.container = container
    app.include_router(v1_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": "2.0.0"}

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception for %s %s", request.method, request.url)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}},
        )

    return app


app = create_app()
