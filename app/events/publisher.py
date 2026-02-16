"""
Domain event infrastructure and orchestration utilities.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any, TypeVar

from app.core.logging import get_correlation_id, get_logger
from app.events.models import DomainEvent

logger = get_logger(__name__)

ServiceT = TypeVar("ServiceT")


def publish_event(
    *,
    event_name: str,
    actor_id_getter: Callable[..., str],
    payload_getter: Callable[..., dict[str, Any] | None],
    thread_id_getter: Callable[..., str | None] | None = None,
) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
    """
    Publish event.

    Args:
        event_name: Event name.
        actor_id_getter: Actor id getter.
        payload_getter: Payload getter.
        thread_id_getter: Thread id getter.

    Returns:
        Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
            Result of the operation.

    Example:
        >>> publish_event(...)
    """

    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @wraps(func)
        async def wrapper(self: ServiceT, *args: Any, **kwargs: Any) -> Any:
            result = await func(self, *args, **kwargs)

            payload = payload_getter(self, result, *args, **kwargs)
            if payload is None:
                return result
            thread_id = (
                thread_id_getter(self, result, *args, **kwargs)
                if thread_id_getter is not None
                else None
            )

            event = DomainEvent(
                name=event_name,
                actor_id=str(actor_id_getter(self, result, *args, **kwargs)),
                thread_id=str(thread_id) if thread_id else None,
                payload=payload,
                causation_id=get_correlation_id(),
            )

            try:
                service: Any = self
                await service.event_broker.publish(event)
            except Exception:
                logger.exception(
                    "Event publish failed",
                    extra={
                        "event": "domain_event.publish_failed",
                        "domain_event_name": event.name,
                        "domain_event_id": event.id,
                        "causation_id": event.causation_id,
                    },
                )
            return result

        return wrapper

    return decorator
