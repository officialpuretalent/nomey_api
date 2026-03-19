from fastapi import APIRouter, Depends, HTTPException
from dependency_injector.wiring import inject, Provide

from app.application.commands import ProcessTransactionCommand, ProcessTransactionResult
from app.application.use_cases.process_transaction import ProcessTransactionUseCase
from app.domain.exceptions import JurisdictionNotFoundError
from app.infrastructure.ai.gemini_client import (
    GeminiAuthError,
    GeminiRateLimitError,
    GeminiInvalidResponseError,
)
from app.container import ApplicationContainer

router = APIRouter()


@router.post("/transactions/process", response_model=ProcessTransactionResult)
@inject
async def process_transaction(
    request: ProcessTransactionCommand,
    use_case: ProcessTransactionUseCase = Depends(Provide[ApplicationContainer.process_transaction_use_case]),
) -> ProcessTransactionResult:
    """
    Run the 3-stage AI pipeline: extract → classify → risk evaluate.
    Returns a fully classified transaction or a clarification prompt.
    API keys never leave this service.
    """
    try:
        return await use_case.execute(request)
    except JurisdictionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except GeminiAuthError as exc:
        raise HTTPException(status_code=500, detail=f"AI service authentication error: {exc}")
    except GeminiRateLimitError as exc:
        raise HTTPException(status_code=429, detail=f"AI service rate limit: {exc}")
    except GeminiInvalidResponseError as exc:
        raise HTTPException(status_code=502, detail=f"AI returned unusable response: {exc}")
