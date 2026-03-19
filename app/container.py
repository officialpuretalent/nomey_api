"""
ApplicationContainer — the single source of truth for dependency wiring.

How to read this file:
  - Singletons are created once and reused for the lifetime of the process.
  - Factories create a new instance on every request/injection point.
  - The container is initialised in main.py and wired to the interface modules.

Adding a new dependency:
  1. Define the provider here.
  2. Inject it where needed via Provide[ApplicationContainer.your_provider].
  No manual wiring, no service locators, no global state.

Adding a new market:
  Nothing changes here. The JsonJurisdictionRepository picks it up automatically
  when a new jurisdictions/{CODE}/ directory is added.
"""

from dependency_injector import containers, providers
from app.infrastructure.ai.gemini_client import GeminiClient
from app.infrastructure.persistence.json_jurisdiction_repository import JsonJurisdictionRepository
from app.domain.services.tax_calculator import TaxCalculatorService
from app.application.event_bus import EventBus
from app.application.use_cases.process_transaction import ProcessTransactionUseCase
from app.application.use_cases.calculate_tax import CalculateTaxUseCase


class ApplicationContainer(containers.DeclarativeContainer):

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------
    config = providers.Configuration()

    # ------------------------------------------------------------------
    # Infrastructure — Singletons (one instance for the process lifetime)
    # ------------------------------------------------------------------

    jurisdiction_repository = providers.Singleton(JsonJurisdictionRepository)

    gemini_client = providers.Singleton(
        GeminiClient,
    )

    event_bus = providers.Singleton(EventBus)

    # ------------------------------------------------------------------
    # Domain services — Singletons (stateless, safe to share)
    # ------------------------------------------------------------------

    tax_calculator = providers.Singleton(TaxCalculatorService)

    # ------------------------------------------------------------------
    # Application use cases — Factories (new instance per injection point)
    # Use Factory so that each request gets its own use case instance,
    # preventing any accidental state leakage between concurrent requests.
    # ------------------------------------------------------------------

    process_transaction_use_case = providers.Factory(
        ProcessTransactionUseCase,
        jurisdiction_repository=jurisdiction_repository,
        gemini_client=gemini_client,
        event_bus=event_bus,
        extraction_min_confidence=config.extraction_min_confidence,
        classification_min_confidence=config.classification_min_confidence,
    )

    calculate_tax_use_case = providers.Factory(
        CalculateTaxUseCase,
        jurisdiction_repository=jurisdiction_repository,
        tax_calculator=tax_calculator,
        event_bus=event_bus,
    )
