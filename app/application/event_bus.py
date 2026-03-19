"""
EventBus — simple synchronous in-process event dispatcher.

Handlers are registered per event type and called synchronously.
This is intentionally simple: for the current scale, async messaging
infrastructure (Pub/Sub, Kafka) would be over-engineering. The interface
is identical to what those systems would expose, so migration is a
swap of this class, not a rewrite of the handlers or use cases.
"""

from __future__ import annotations
import logging
from collections import defaultdict
from typing import Callable

from app.domain.events.base import DomainEvent

logger = logging.getLogger(__name__)

EventHandler = Callable[[DomainEvent], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type[DomainEvent], list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: type[DomainEvent], handler: EventHandler) -> None:
        """Register a handler for a specific event type."""
        self._handlers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> None:
        """
        Dispatch an event to all registered handlers.
        Handler exceptions are logged but do not interrupt other handlers
        or the calling use case — events are fire-and-observe, not commands.
        """
        handlers = self._handlers.get(type(event), [])
        for handler in handlers:
            try:
                handler(event)
            except Exception:
                logger.exception(
                    "Event handler %s failed for event %s",
                    handler.__qualname__,
                    type(event).__name__,
                )

    def publish_all(self, events: list[DomainEvent]) -> None:
        for event in events:
            self.publish(event)
