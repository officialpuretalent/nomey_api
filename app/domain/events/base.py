from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


@dataclass(frozen=True)
class DomainEvent:
    """
    Base class for all domain events.

    Events are immutable value objects. They record something that happened
    in the domain — past tense, never commands.

    Consumers (audit logger, monitoring, analytics) subscribe to specific
    event types via the EventBus without the domain knowing who is listening.
    """

    event_id: str = field(default_factory=lambda: str(uuid4()))
    occurred_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
