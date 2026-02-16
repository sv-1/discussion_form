"""
Domain event infrastructure and orchestration utilities.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Protocol

from app.core.logging import get_logger
from app.events.models import DomainEvent
from app.websocket.manager import get_websocket_manager


class DomainEventObserver(Protocol):
    """
    DomainEventObserver.

    This class encapsulates related behavior for its module layer.
    """

    async def __call__(self, event: DomainEvent) -> bool: ...


class WebSocketBroadcastObserver:
    """
    WebSocketBroadcastObserver.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self) -> None:
        self.logger = get_logger(__name__)
        self.manager = get_websocket_manager()

    async def __call__(self, event: DomainEvent) -> bool:
        thread_id = event.thread_id
        if not thread_id:
            return False

        if event.name == "comment.created":
            ws_event = "new_comment"
        elif event.name == "comment.updated":
            ws_event = "edit_comment"
        elif event.name == "comment.deleted":
            ws_event = "delete_comment"
        elif event.name == "like.toggled":
            ws_event = "new_like" if bool(event.payload.get("liked")) else "unlike"
        else:
            return False

        message = {
            "type": "event",
            "event": ws_event,
            "payload": event.payload,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor": {"user_id": event.actor_id},
        }

        await self.manager.broadcast(
            room=self.manager.thread_room(thread_id), payload=message
        )
        self.logger.info(
            "Domain event broadcasted to websocket room",
            extra={
                "event": "domain_event.websocket.broadcasted",
                "domain_event_name": event.name,
                "ws_event": ws_event,
                "thread_id": thread_id,
                "actor_id": event.actor_id,
                "domain_event_id": event.id,
            },
        )
        return True
