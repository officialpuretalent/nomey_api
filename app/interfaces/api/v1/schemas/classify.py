"""
Classify endpoint schemas.

ProcessTransactionCommand and ProcessTransactionResult are defined once in
app.application.commands and re-exported here as the API request/response types.
No duplication of UserContext or ConversationMessage.
"""

from app.application.commands import (
    UserContext,
    ConversationMessage,
    ProcessTransactionCommand as ProcessTransactionRequest,
    ProcessTransactionResult as ProcessTransactionResponse,
)

__all__ = [
    "UserContext",
    "ConversationMessage",
    "ProcessTransactionRequest",
    "ProcessTransactionResponse",
]
