"""
ProcessTransactionUseCase tests — verifying the AI pipeline's safety contracts.

Mocks GeminiClient so tests run without real API calls.
Verifies the guarantees that protect financial data integrity.
"""

import json
import pytest
from unittest.mock import AsyncMock

from app.application.use_cases.process_transaction import (
    ProcessTransactionUseCase,
    ProcessTransactionCommand,
    UserContext,
)
from app.application.event_bus import EventBus
from app.domain.events.transaction_events import (
    LowConfidenceDetected,
    TransactionClassified,
    UnknownTaxCodeReturned,
    HighRiskTransactionDetected,
)
from app.infrastructure.ai.gemini_client import GeminiClient
from app.infrastructure.persistence.json_jurisdiction_repository import JsonJurisdictionRepository


COMPLETE_EXTRACTION = {
    "status": "COMPLETE",
    "confidence": 0.95,
    "transaction": {
        "entry_type": "expense",
        "merchant": "Checkers",
        "title": "Office Supplies",
        "description": "Printer paper and pens",
        "amount": 450.0,
        "currency": "ZAR",
        "transaction_date": "2025-06-15",
        "payment_method": "card",
    },
    "metadata": {"date_is_inferred": False, "amount_is_estimated": False},
    "missing_fields": [],
    "clarification_question": None,
}

VALID_CLASSIFICATION = {
    "selected_code": {
        "type": "Office Supplies & General Expenses",
        "category": "Expense",
        "tax_code": "N/A",
    },
    "confidence": 0.92,
    "reasoning": "Printer paper and pens are general office consumables.",
    "compliance": {
        "requires_apportionment": False,
        "deductibility_status": "Fully Deductible",
        "risk_flags": [],
    },
    "consumption_tax_treatment": {
        "status": "Input VAT claimable with valid tax invoice",
        "can_claim_input": True,
    },
}

CLEAN_RISK = {
    "flags": [],
    "severity": "LOW",
    "audit_note": "No compliance issues detected.",
    "action_required": "None",
}


def _make_use_case(gemini_mock, repo, event_bus=None):
    return ProcessTransactionUseCase(
        jurisdiction_repository=repo,
        gemini_client=gemini_mock,
        event_bus=event_bus or EventBus(),
        extraction_min_confidence=0.75,
        classification_min_confidence=0.70,
    )


def _make_command(text: str = "Bought printer paper R450 at Checkers") -> ProcessTransactionCommand:
    return ProcessTransactionCommand(
        jurisdiction_code="ZA",
        text=text,
        user_context=UserContext(vat_registered=False),
    )


@pytest.mark.asyncio
async def test_happy_path_returns_complete_transaction(za_config, za_tax_codes, repo):
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.side_effect = [
        json.dumps(COMPLETE_EXTRACTION),
        json.dumps(VALID_CLASSIFICATION),
        json.dumps(CLEAN_RISK),
    ]

    result = await _make_use_case(mock, repo).execute(_make_command())

    assert result.status == "COMPLETE"
    assert result.transaction is not None
    assert result.transaction.amount == 450.0
    assert result.transaction.jurisdiction_code == "ZA"
    assert result.transaction.extraction_confidence == 0.95


@pytest.mark.asyncio
async def test_hallucinated_tax_code_nullified(za_config, za_tax_codes, repo):
    """AI returns a code not in the candidate list — must be set to None."""
    bad_classification = {
        **VALID_CLASSIFICATION,
        "selected_code": {
            "type": "HALLUCINATED_CODE_THAT_DOES_NOT_EXIST",
            "category": "Expense",
            "tax_code": "9999_FAKE",
        },
    }
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.side_effect = [
        json.dumps(COMPLETE_EXTRACTION),
        json.dumps(bad_classification),
        json.dumps(CLEAN_RISK),
    ]

    result = await _make_use_case(mock, repo).execute(_make_command())

    assert result.transaction.tax_code is None
    assert result.transaction.tax_type is None


@pytest.mark.asyncio
async def test_hallucinated_tax_code_emits_event(za_config, za_tax_codes, repo):
    """UnknownTaxCodeReturned event must be published when AI invents a code."""
    received_events = []
    bus = EventBus()
    bus.subscribe(UnknownTaxCodeReturned, received_events.append)

    bad_classification = {
        **VALID_CLASSIFICATION,
        "selected_code": {"type": "FAKE_CODE", "category": "Expense", "tax_code": "9999"},
    }
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.side_effect = [
        json.dumps(COMPLETE_EXTRACTION),
        json.dumps(bad_classification),
        json.dumps(CLEAN_RISK),
    ]

    await _make_use_case(mock, repo, bus).execute(_make_command())

    assert len(received_events) == 1
    assert received_events[0].returned_code == "FAKE_CODE"


@pytest.mark.asyncio
async def test_unknown_risk_flags_stripped(za_config, za_tax_codes, repo):
    """Invalid risk flags must be discarded — only whitelisted flags saved."""
    bad_risk = {
        **CLEAN_RISK,
        "flags": ["MIXED_USE_WARNING", "INVENTED_FLAG_XYZ"],
        "severity": "MEDIUM",
    }
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.side_effect = [
        json.dumps(COMPLETE_EXTRACTION),
        json.dumps(VALID_CLASSIFICATION),
        json.dumps(bad_risk),
    ]

    result = await _make_use_case(mock, repo).execute(_make_command())

    assert "MIXED_USE_WARNING" in result.transaction.risk_flags
    assert "INVENTED_FLAG_XYZ" not in result.transaction.risk_flags


@pytest.mark.asyncio
async def test_low_extraction_confidence_triggers_clarification(za_config, za_tax_codes, repo):
    """Confidence < 0.75 must return NEEDS_CLARIFICATION, never proceed to classifier."""
    low_conf = {**COMPLETE_EXTRACTION, "confidence": 0.50}
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.return_value = json.dumps(low_conf)

    result = await _make_use_case(mock, repo).execute(_make_command())

    assert result.status == "NEEDS_CLARIFICATION"
    assert result.transaction is None
    assert mock.generate.call_count == 1  # only extractor ran


@pytest.mark.asyncio
async def test_low_confidence_emits_event(za_config, za_tax_codes, repo):
    received_events = []
    bus = EventBus()
    bus.subscribe(LowConfidenceDetected, received_events.append)

    low_conf = {**COMPLETE_EXTRACTION, "confidence": 0.50}
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.return_value = json.dumps(low_conf)

    await _make_use_case(mock, repo, bus).execute(_make_command())

    assert len(received_events) == 1
    assert received_events[0].stage == "extraction"
    assert received_events[0].confidence == pytest.approx(0.50)


@pytest.mark.asyncio
async def test_needs_clarification_from_ai_passthrough(za_config, za_tax_codes, repo):
    """AI says NEEDS_CLARIFICATION — propagate immediately, no further AI calls."""
    clarification = {
        "status": "NEEDS_CLARIFICATION",
        "clarification_question": "How much did you spend?",
        "missing_fields": ["amount"],
        "transaction": None,
        "metadata": {},
    }
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.return_value = json.dumps(clarification)

    result = await _make_use_case(mock, repo).execute(_make_command("I bought something"))

    assert result.status == "NEEDS_CLARIFICATION"
    assert result.clarification_question == "How much did you spend?"
    assert mock.generate.call_count == 1


@pytest.mark.asyncio
async def test_transaction_classified_event_published(za_config, za_tax_codes, repo):
    received_events = []
    bus = EventBus()
    bus.subscribe(TransactionClassified, received_events.append)

    mock = AsyncMock(spec=GeminiClient)
    mock.generate.side_effect = [
        json.dumps(COMPLETE_EXTRACTION),
        json.dumps(VALID_CLASSIFICATION),
        json.dumps(CLEAN_RISK),
    ]

    await _make_use_case(mock, repo, bus).execute(_make_command())

    assert len(received_events) == 1
    assert received_events[0].jurisdiction_code == "ZA"
    assert received_events[0].amount == 450.0


@pytest.mark.asyncio
async def test_high_risk_event_published(za_config, za_tax_codes, repo):
    received_events = []
    bus = EventBus()
    bus.subscribe(HighRiskTransactionDetected, received_events.append)

    high_risk = {
        "flags": ["NON_DEDUCTIBLE_ITEM"],
        "severity": "HIGH",
        "audit_note": "Entertainment expenses are not deductible.",
        "action_required": "Warn about Depreciation",
    }
    mock = AsyncMock(spec=GeminiClient)
    mock.generate.side_effect = [
        json.dumps(COMPLETE_EXTRACTION),
        json.dumps(VALID_CLASSIFICATION),
        json.dumps(high_risk),
    ]

    await _make_use_case(mock, repo, bus).execute(_make_command())

    assert len(received_events) == 1
    assert "NON_DEDUCTIBLE_ITEM" in received_events[0].risk_flags
