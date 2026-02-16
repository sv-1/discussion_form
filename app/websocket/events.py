"""
WebSocket event and connection management components.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from time import monotonic
from typing import Any, Callable, Literal
from uuid import UUID

from pydantic import BaseModel, Field, ValidationError, field_validator

from app.core.logging import get_logger
from app.utils.helpers import sanitize_text
from app.websocket.manager import (
    ManagedConnection,
    WebSocketConnectionManager,
    WebSocketProtocolError,
    get_websocket_manager,
)


def event_handler(
    event_name: str,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Event handler.

    Args:
        event_name: Event name.

    Returns:
        Callable[[Callable[..., Any]], Callable[..., Any]]: Result of the operation.

    Example:
        >>> event_handler(...)
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        setattr(func, "_ws_event_name", event_name)
        return func

    return decorator


@dataclass
class ThreadEventContext:
    """
    ThreadEventContext.

    This class encapsulates related behavior for its module layer.
    """

    connection_id: str
    user_id: str
    thread_id: UUID
    thread_room: str


class ThreadEventPayloadBase(BaseModel):
    """
    ThreadEventPayloadBase.

    This class encapsulates related behavior for its module layer.
    """

    thread_id: UUID


class NewCommentPayload(ThreadEventPayloadBase):
    """
    NewCommentPayload.

    This class encapsulates related behavior for its module layer.
    """

    comment_id: UUID
    content: str = Field(min_length=1, max_length=5000)
    parent_comment_id: UUID | None = None
    depth: int = Field(ge=0, le=5)

    @field_validator("content")
    @classmethod
    def sanitize_content(cls, value: str) -> str:
        """
        Sanitize content.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> sanitize_content(...)
        """
        cleaned = sanitize_text(value)
        if not cleaned:
            raise ValueError("Comment content cannot be blank")
        return cleaned


class EditCommentPayload(ThreadEventPayloadBase):
    """
    EditCommentPayload.

    This class encapsulates related behavior for its module layer.
    """

    comment_id: UUID
    content: str = Field(min_length=1, max_length=5000)

    @field_validator("content")
    @classmethod
    def sanitize_content(cls, value: str) -> str:
        """
        Sanitize content.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> sanitize_content(...)
        """
        cleaned = sanitize_text(value)
        if not cleaned:
            raise ValueError("Comment content cannot be blank")
        return cleaned


class DeleteCommentPayload(ThreadEventPayloadBase):
    """
    DeleteCommentPayload.

    This class encapsulates related behavior for its module layer.
    """

    comment_id: UUID
    is_deleted: bool = True


class LikePayload(ThreadEventPayloadBase):
    """
    LikePayload.

    This class encapsulates related behavior for its module layer.
    """

    target_type: Literal["thread", "comment"]
    target_id: UUID
    like_count: int = Field(ge=0)


EVENT_PAYLOAD_MODELS: dict[str, type[ThreadEventPayloadBase]] = {
    "new_comment": NewCommentPayload,
    "edit_comment": EditCommentPayload,
    "delete_comment": DeleteCommentPayload,
    "new_like": LikePayload,
    "unlike": LikePayload,
}

CONTROL_TYPES = {"ping", "pong", "subscribe", "unsubscribe", "message", "broadcast"}


class ConnectionRateLimiter:
    """
    ConnectionRateLimiter.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, *, max_events: int = 30, window_seconds: float = 10.0) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = {}

    def check(self, connection_id: str) -> None:
        """
        Check.

        Args:
            connection_id: Connection id.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> check(...)
        """
        now = monotonic()
        window_start = now - self.window_seconds
        bucket = self._events.setdefault(connection_id, deque())

        while bucket and bucket[0] < window_start:
            bucket.popleft()

        if len(bucket) >= self.max_events:
            raise WebSocketProtocolError("Rate limit exceeded for this connection")

        bucket.append(now)

    def clear(self, connection_id: str) -> None:
        """
        Clear.

        Args:
            connection_id: Connection id.

        Returns:
            None.

        Example:
            >>> clear(...)
        """
        self._events.pop(connection_id, None)


class ThreadEventDispatcher:
    """
    ThreadEventDispatcher.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, manager: WebSocketConnectionManager) -> None:
        self.manager = manager
        self.logger = get_logger(__name__)
        self.rate_limiter = ConnectionRateLimiter()
        self._handlers: dict[
            str, Callable[[ThreadEventContext, ThreadEventPayloadBase], Any]
        ] = {}
        self._register_decorated_handlers()

    async def handle_message(
        self,
        *,
        connection: ManagedConnection,
        thread_id: UUID,
        message: dict[str, Any],
    ) -> None:
        """
        Handle message.

        Args:
            connection: Connection.
            thread_id: Thread id.
            message: Message.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await handle_message(...)
        """
        event_name = self._extract_event_name(message)
        if event_name is None:
            raise WebSocketProtocolError("Unsupported websocket event type")

        self.rate_limiter.check(connection.connection_id)

        payload_model = EVENT_PAYLOAD_MODELS.get(event_name)
        if payload_model is None:
            raise WebSocketProtocolError(f"Unsupported event `{event_name}`")

        payload_data = message.get("payload")
        if not isinstance(payload_data, dict):
            raise WebSocketProtocolError("Event payload must be a JSON object")

        try:
            payload = payload_model.model_validate(payload_data)
        except ValidationError as exc:
            self.logger.warning(
                "WebSocket event validation failed",
                extra={
                    "event": "websocket.event.validation_failed",
                    "event_type": event_name,
                    "connection_id": connection.connection_id,
                    "user_id": connection.user_id,
                    "errors": exc.errors(),
                },
            )
            raise WebSocketProtocolError("Invalid event payload") from exc

        if payload.thread_id != thread_id:
            raise WebSocketProtocolError(
                "Event thread_id does not match websocket room"
            )

        context = ThreadEventContext(
            connection_id=connection.connection_id,
            user_id=connection.user_id,
            thread_id=thread_id,
            thread_room=self.manager.thread_room(str(thread_id)),
        )

        self.logger.info(
            "WebSocket event received",
            extra={
                "event": "websocket.event.received",
                "event_type": event_name,
                "connection_id": connection.connection_id,
                "thread_id": str(thread_id),
                "user_id": connection.user_id,
            },
        )

        handler = self._handlers.get(event_name)
        if handler is None:
            raise WebSocketProtocolError(
                f"No handler registered for event `{event_name}`"
            )
        await handler(context, payload)

    def release_connection(self, connection_id: str) -> None:
        """
        Release connection.

        Args:
            connection_id: Connection id.

        Returns:
            None.

        Example:
            >>> release_connection(...)
        """
        self.rate_limiter.clear(connection_id)

    def _extract_event_name(self, message: dict[str, Any]) -> str | None:
        message_type = str(message.get("type", "")).strip().lower()
        if message_type == "event":
            raw_event_name = message.get("event")
            if not isinstance(raw_event_name, str):
                raise WebSocketProtocolError("Event name is required when type=event")
            return raw_event_name.strip().lower()
        if message_type in EVENT_PAYLOAD_MODELS:
            return message_type
        return None

    def _register_decorated_handlers(self) -> None:
        for attr_name in dir(self):
            attr = getattr(self, attr_name)
            event_name = getattr(attr, "_ws_event_name", None)
            if isinstance(event_name, str):
                self._handlers[event_name] = attr

    async def _broadcast_event(
        self,
        *,
        context: ThreadEventContext,
        event_name: str,
        payload: ThreadEventPayloadBase,
    ) -> None:
        message = {
            "type": "event",
            "event": event_name,
            "payload": payload.model_dump(mode="json"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor": {
                "user_id": context.user_id,
            },
        }
        await self.manager.broadcast(room=context.thread_room, payload=message)
        self.logger.info(
            "WebSocket event broadcasted",
            extra={
                "event": "websocket.event.broadcasted",
                "event_type": event_name,
                "thread_id": str(context.thread_id),
                "actor_user_id": context.user_id,
                "connection_id": context.connection_id,
            },
        )

    @event_handler("new_comment")
    async def handle_new_comment(
        self, context: ThreadEventContext, payload: ThreadEventPayloadBase
    ) -> None:
        """
        Handle new comment.

        Args:
            context: Context.
            payload: Payload.

        Returns:
            None.

        Example:
            >>> await handle_new_comment(...)
        """
        await self._broadcast_event(
            context=context, event_name="new_comment", payload=payload
        )

    @event_handler("edit_comment")
    async def handle_edit_comment(
        self, context: ThreadEventContext, payload: ThreadEventPayloadBase
    ) -> None:
        """
        Handle edit comment.

        Args:
            context: Context.
            payload: Payload.

        Returns:
            None.

        Example:
            >>> await handle_edit_comment(...)
        """
        await self._broadcast_event(
            context=context, event_name="edit_comment", payload=payload
        )

    @event_handler("delete_comment")
    async def handle_delete_comment(
        self, context: ThreadEventContext, payload: ThreadEventPayloadBase
    ) -> None:
        """
        Handle delete comment.

        Args:
            context: Context.
            payload: Payload.

        Returns:
            None.

        Example:
            >>> await handle_delete_comment(...)
        """
        await self._broadcast_event(
            context=context, event_name="delete_comment", payload=payload
        )

    @event_handler("new_like")
    async def handle_new_like(
        self, context: ThreadEventContext, payload: ThreadEventPayloadBase
    ) -> None:
        """
        Handle new like.

        Args:
            context: Context.
            payload: Payload.

        Returns:
            None.

        Example:
            >>> await handle_new_like(...)
        """
        await self._broadcast_event(
            context=context, event_name="new_like", payload=payload
        )

    @event_handler("unlike")
    async def handle_unlike(
        self, context: ThreadEventContext, payload: ThreadEventPayloadBase
    ) -> None:
        """
        Handle unlike.

        Args:
            context: Context.
            payload: Payload.

        Returns:
            None.

        Example:
            >>> await handle_unlike(...)
        """
        await self._broadcast_event(
            context=context, event_name="unlike", payload=payload
        )


_dispatcher_singleton: ThreadEventDispatcher | None = None


def get_thread_event_dispatcher() -> ThreadEventDispatcher:
    """
    Get thread event dispatcher.

    Returns:
        ThreadEventDispatcher: Result of the operation.

    Example:
        >>> get_thread_event_dispatcher(...)
    """
    global _dispatcher_singleton
    if _dispatcher_singleton is None:
        _dispatcher_singleton = ThreadEventDispatcher(manager=get_websocket_manager())
    return _dispatcher_singleton
