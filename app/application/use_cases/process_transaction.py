"""
ProcessTransactionUseCase — orchestrates the 3-stage AI pipeline.

This is the application layer's primary use case. It:
  1. Delegates extraction, classification, and risk evaluation to the AI
  2. Enforces all domain invariants (confidence thresholds, whitelists)
  3. Emits domain events for every significant outcome
  4. Never knows about HTTP, FastAPI, or database schemas

The domain events it emits allow audit logging, monitoring, and analytics
to run without coupling to this class.
"""

from __future__ import annotations
import json
import logging
from typing import Optional

from app.domain.entities.transaction import (
    ClassifiedTransaction,
    EntryType,
    PaymentMethod,
    RiskSeverity,
    TransactionMetadata,
)
from app.domain.repositories.jurisdiction_repository import JurisdictionRepository
from app.domain.events.base import DomainEvent
from app.domain.events.transaction_events import (
    HighRiskTransactionDetected,
    LowConfidenceDetected,
    TransactionClassified,
    UnknownTaxCodeReturned,
)
from app.application.commands import (
    UserContext,
    ConversationMessage,
    ProcessTransactionCommand,
    ProcessTransactionResult,
)
from app.application.event_bus import EventBus
from app.infrastructure.ai.gemini_client import GeminiClient, GeminiInvalidResponseError
from app.infrastructure.ai.prompt_builder import PromptBuilderService

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Use case
# ---------------------------------------------------------------------------


class ProcessTransactionUseCase:
    def __init__(
        self,
        jurisdiction_repository: JurisdictionRepository,
        gemini_client: GeminiClient,
        event_bus: EventBus,
        extraction_min_confidence: float = 0.75,
        classification_min_confidence: float = 0.70,
    ) -> None:
        self._repo = jurisdiction_repository
        self._gemini = gemini_client
        self._event_bus = event_bus
        self._extraction_threshold = extraction_min_confidence
        self._classification_threshold = classification_min_confidence

    async def execute(self, command: ProcessTransactionCommand) -> ProcessTransactionResult:
        config = self._repo.get(command.jurisdiction_code)
        tax_codes = self._repo.get_tax_codes(command.jurisdiction_code)
        prompt_builder = PromptBuilderService(config, tax_codes)

        valid_code_types: set[str] = {c["type"] for c in tax_codes}
        valid_risk_flags: set[str] = config.valid_risk_flags

        history = [
            {"role": m.role, "content": m.content}
            for m in command.conversation_history
        ]
        pending_events: list[DomainEvent] = []

        # ---- Stage 1: Extract ----
        extraction = await self._extract(command, history, prompt_builder)

        if extraction.get("status") == "NEEDS_CLARIFICATION":
            return ProcessTransactionResult(
                status="NEEDS_CLARIFICATION",
                clarification_question=extraction.get("clarification_question"),
                missing_fields=extraction.get("missing_fields", []),
            )

        extraction_confidence = float(extraction.get("confidence", 1.0))
        if extraction_confidence < self._extraction_threshold:
            pending_events.append(
                LowConfidenceDetected(
                    jurisdiction_code=command.jurisdiction_code,
                    stage="extraction",
                    confidence=extraction_confidence,
                    threshold=self._extraction_threshold,
                )
            )
            self._event_bus.publish_all(pending_events)
            return ProcessTransactionResult(
                status="NEEDS_CLARIFICATION",
                clarification_question=(
                    "I wasn't confident about some details. "
                    "Could you confirm the amount, date, and type of this transaction?"
                ),
                missing_fields=["amount", "transaction_date"],
            )

        draft = extraction.get("transaction", {})
        metadata_raw = extraction.get("metadata", {})
        entry_type = draft.get("entry_type", "expense")

        # ---- Stage 2: Classify ----
        classification = await self._classify(draft, entry_type, history, prompt_builder)
        classification_confidence = float(classification.get("confidence", 0.0))

        selected = classification.get("selected_code", {})
        tax_code_type = selected.get("type")

        if tax_code_type and tax_code_type not in valid_code_types:
            logger.error(
                "AI returned unknown tax code type '%s' for jurisdiction %s — nullifying",
                tax_code_type,
                command.jurisdiction_code,
            )
            pending_events.append(
                UnknownTaxCodeReturned(
                    jurisdiction_code=command.jurisdiction_code,
                    returned_code=tax_code_type,
                )
            )
            tax_code_type = None

        if classification_confidence < self._classification_threshold:
            pending_events.append(
                LowConfidenceDetected(
                    jurisdiction_code=command.jurisdiction_code,
                    stage="classification",
                    confidence=classification_confidence,
                    threshold=self._classification_threshold,
                )
            )

        # ---- Stage 3: Risk evaluate ----
        risk = await self._evaluate_risk(draft, classification, command.user_context, prompt_builder)

        raw_flags: list[str] = risk.get("flags", [])
        clean_flags: list[str] = []
        for flag in raw_flags:
            if flag in valid_risk_flags:
                clean_flags.append(flag)
            else:
                logger.warning(
                    "AI returned unknown risk flag '%s' for jurisdiction %s — discarded",
                    flag,
                    command.jurisdiction_code,
                )

        severity_raw = risk.get("severity", "LOW")
        if clean_flags and severity_raw == "HIGH":
            pending_events.append(
                HighRiskTransactionDetected(
                    jurisdiction_code=command.jurisdiction_code,
                    amount=float(draft.get("amount", 0)),
                    risk_flags=tuple(clean_flags),
                    audit_note=risk.get("audit_note"),
                )
            )

        # ---- Assemble result ----
        compliance = classification.get("compliance", {})
        ct = classification.get("consumption_tax_treatment", {})

        transaction = ClassifiedTransaction(
            entry_type=EntryType(entry_type),
            title=draft.get("title", "Untitled"),
            description=draft.get("description", ""),
            amount=float(draft.get("amount", 0)),
            currency=draft.get("currency", config.currency_code),
            payment_method=PaymentMethod(draft.get("payment_method", "other")),
            transaction_date=draft.get("transaction_date", ""),
            merchant=draft.get("merchant"),
            jurisdiction_code=config.code,
            tax_code=selected.get("tax_code") if tax_code_type else None,
            tax_category=selected.get("category"),
            tax_type=tax_code_type,
            tax_treatment=_find_tax_treatment(tax_codes, tax_code_type),
            is_deductible=compliance.get("deductibility_status") == "Fully Deductible",
            requires_apportionment=compliance.get("requires_apportionment", False),
            vat_registered=command.user_context.vat_registered,
            price_inclusive_of_vat=False,
            can_claim_input_vat=ct.get("can_claim_input", False),
            vat_treatment=ct.get("status"),
            risk_flags=clean_flags,
            risk_severity=RiskSeverity(severity_raw) if clean_flags else None,
            audit_note=risk.get("audit_note"),
            action_required=risk.get("action_required"),
            extraction_confidence=extraction_confidence,
            classification_confidence=classification_confidence,
            metadata=TransactionMetadata(
                date_is_inferred=metadata_raw.get("date_is_inferred", False),
                amount_is_estimated=metadata_raw.get("amount_is_estimated", False),
            ),
        )

        pending_events.append(
            TransactionClassified(
                jurisdiction_code=config.code,
                entry_type=entry_type,
                amount=transaction.amount,
                tax_code=transaction.tax_code,
                tax_category=transaction.tax_category,
                risk_flags=tuple(clean_flags),
                risk_severity=severity_raw if clean_flags else None,
                extraction_confidence=extraction_confidence,
                classification_confidence=classification_confidence,
            )
        )

        self._event_bus.publish_all(pending_events)
        return ProcessTransactionResult(status="COMPLETE", transaction=transaction)

    # ------------------------------------------------------------------
    # Pipeline stages
    # ------------------------------------------------------------------

    async def _extract(
        self,
        command: ProcessTransactionCommand,
        history: list[dict],
        prompt_builder: PromptBuilderService,
    ) -> dict:
        system_prompt = prompt_builder.build_extractor_prompt()
        messages = [*history, {"role": "user", "content": command.text}]
        raw = await self._gemini.generate(
            system_prompt=system_prompt,
            messages=messages,
            temperature=0.0,
            image_base64=command.image_base64,
            image_mime_type=command.image_mime_type,
        )
        return _parse_json(raw, stage="extraction")

    async def _classify(
        self,
        draft: dict,
        entry_type: str,
        history: list[dict],
        prompt_builder: PromptBuilderService,
    ) -> dict:
        system_prompt = prompt_builder.build_classifier_prompt(entry_type)
        messages = [*history, {"role": "user", "content": json.dumps(draft, indent=2)}]
        raw = await self._gemini.generate(
            system_prompt=system_prompt,
            messages=messages,
            temperature=0.0,
        )
        return _parse_json(raw, stage="classification")

    async def _evaluate_risk(
        self,
        draft: dict,
        classification: dict,
        user_context: UserContext,
        prompt_builder: PromptBuilderService,
    ) -> dict:
        system_prompt = prompt_builder.build_risk_evaluator_prompt()
        payload = json.dumps(
            {
                "transaction": draft,
                "classification": classification,
                "user_profile": {
                    "vat_registered": user_context.vat_registered,
                    "has_dedicated_home_office": user_context.has_dedicated_home_office,
                    "annual_income_estimate": user_context.annual_income_estimate,
                },
            },
            indent=2,
        )
        raw = await self._gemini.generate(
            system_prompt=system_prompt,
            messages=[{"role": "user", "content": payload}],
            temperature=0.1,
        )
        return _parse_json(raw, stage="risk_evaluation")


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------


def _parse_json(raw: str, stage: str) -> dict:
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        raise GeminiInvalidResponseError(
            f"AI returned non-JSON at {stage} stage: {exc}\nRaw: {raw[:500]}"
        ) from exc


def _find_tax_treatment(tax_codes: list[dict], tax_type: Optional[str]) -> Optional[str]:
    if not tax_type:
        return None
    for code in tax_codes:
        if code.get("type") == tax_type:
            return code.get("tax_treatment")
    return None
