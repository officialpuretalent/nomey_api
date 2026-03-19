"""
Domain exceptions — raised by domain and application layers.
Never depend on HTTP status codes or framework constructs.
The interface layer maps these to appropriate HTTP responses.
"""


class DomainError(Exception):
    """Base for all domain exceptions."""


class JurisdictionNotFoundError(DomainError):
    def __init__(self, code: str) -> None:
        super().__init__(f"Tax jurisdiction '{code}' is not supported.")
        self.code = code


class InvalidTaxInputError(DomainError):
    """Raised when calculation inputs violate domain invariants."""


class LowConfidenceError(DomainError):
    """
    Raised when AI extraction or classification confidence falls below the
    configured threshold. The caller should surface a clarification request
    to the user rather than proceeding with uncertain data.
    """

    def __init__(self, stage: str, confidence: float, threshold: float) -> None:
        super().__init__(
            f"AI {stage} confidence {confidence:.2f} is below threshold {threshold:.2f}."
        )
        self.stage = stage
        self.confidence = confidence
        self.threshold = threshold
