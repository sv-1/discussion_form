"""
WebSocket event and connection management components.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import re
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Callable
from uuid import uuid4

from fastapi import WebSocket, status
from redis.asyncio import ConnectionPool, Redis
from redis.asyncio.client import PubSub
from starlette.websockets import WebSocketDisconnect, WebSocketState

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import ACCESS_TOKEN_TYPE, validate_token

ROOM_PATTERN = re.compile(r"^[A-Za-z0-9:_\-]{1,128}$")
REDIS_CHANNEL = "ws:broadcast"


class WebSocketProtocolError(Exception):
    """
    WebSocketProtocolError.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self, message: str, close_code: int = status.WS_1003_UNSUPPORTED_DATA
    ) -> None:
        super().__init__(message)
        self.message = message
        self.close_code = close_code


@dataclass
class ManagedConnection:
    """
    ManagedConnection.

    This class encapsulates related behavior for its module layer.
    """

    connection_id: str
    user_id: str
    websocket: WebSocket
    rooms: set[str] = field(default_factory=set)
    connected_at: float = field(default_factory=monotonic)
    last_seen_at: float = field(default_factory=monotonic)
    heartbeat_task: asyncio.Task[None] | None = None


class WebSocketConnectionManager:
    """
    WebSocketConnectionManager.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self.logger = get_logger(__name__)
        self.instance_id = str(uuid4())
        self.redis_url = settings.redis_url

        self.heartbeat_interval_seconds = 20.0
        self.heartbeat_timeout_seconds = 60.0

        self._connections: dict[str, ManagedConnection] = {}
        self._rooms: dict[str, set[str]] = {}
        self._lock = asyncio.Lock()

        self._redis_pool: ConnectionPool | None = None
        self._redis_client: Redis | None = None
        self._pubsub: PubSub | None = None
        self._redis_listener_task: asyncio.Task[None] | None = None
        self._running = False

    async def startup(self) -> None:
        """
        Startup.

        Returns:
            None.

        Example:
            >>> await startup(...)
        """
        if self._running:
            return
        self._running = True
        self._redis_listener_task = asyncio.create_task(
            self._redis_listener_loop(), name="ws-redis-listener"
        )
        self.logger.info(
            "WebSocket manager started",
            extra={
                "event": "websocket.manager.started",
                "instance_id": self.instance_id,
            },
        )

    async def shutdown(self) -> None:
        """
        Shutdown.

        Returns:
            None.

        Example:
            >>> await shutdown(...)
        """
        self._running = False
        if self._redis_listener_task is not None:
            self._redis_listener_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._redis_listener_task
            self._redis_listener_task = None

        await self._close_pubsub()
        await self._close_redis_client()
        await self._disconnect_all(
            code=status.WS_1001_GOING_AWAY, reason="server_shutdown"
        )
        self.logger.info(
            "WebSocket manager stopped",
            extra={
                "event": "websocket.manager.stopped",
                "instance_id": self.instance_id,
            },
        )

    async def authenticate_websocket(self, websocket: WebSocket) -> dict[str, Any]:
        """
        Authenticate websocket.

        Args:
            websocket: Websocket.

        Returns:
            dict[str, Any]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await authenticate_websocket(...)
        """
        token = websocket.query_params.get("token")
        if not token:
            auth_header = websocket.headers.get("authorization", "")
            if auth_header.lower().startswith("bearer "):
                token = auth_header.split(" ", 1)[1].strip()

        if not token:
            raise WebSocketProtocolError(
                "Missing access token", close_code=status.WS_1008_POLICY_VIOLATION
            )

        try:
            payload = validate_token(token, expected_type=ACCESS_TOKEN_TYPE)
        except Exception as exc:
            self.logger.warning(
                "WebSocket authentication failed",
                extra={"event": "websocket.auth.failed", "reason": str(exc)},
            )
            raise WebSocketProtocolError(
                "Invalid or expired token", close_code=status.WS_1008_POLICY_VIOLATION
            ) from exc

        subject = payload.get("sub")
        if not subject:
            raise WebSocketProtocolError(
                "Token subject is missing", close_code=status.WS_1008_POLICY_VIOLATION
            )

        self.logger.info(
            "WebSocket authentication passed",
            extra={"event": "websocket.auth.success", "user_id": str(subject)},
        )
        return payload

    def thread_room(self, thread_id: str) -> str:
        """
        Thread room.

        Args:
            thread_id: Thread id.

        Returns:
            str: Result of the operation.

        Example:
            >>> thread_room(...)
        """
        return self.normalize_room(f"thread:{thread_id}")

    def normalize_room(self, room: str | None) -> str:
        """
        Normalize room.

        Args:
            room: Room.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> normalize_room(...)
        """
        room_value = (room or "").strip()
        if not ROOM_PATTERN.fullmatch(room_value):
            raise WebSocketProtocolError("Invalid room name")
        return room_value

    @asynccontextmanager
    async def connection_context(
        self,
        *,
        websocket: WebSocket,
        user_id: str,
        initial_rooms: list[str] | None = None,
    ):
        """
        Connection context.

        Args:
            websocket: Websocket.
            user_id: User id.
            initial_rooms: Initial rooms.

        Returns:
            None.

        Example:
            >>> await connection_context(...)
        """
        connection = await self.connect(
            websocket=websocket, user_id=user_id, initial_rooms=initial_rooms
        )
        try:
            yield connection
        finally:
            await self.disconnect(
                connection.connection_id,
                code=status.WS_1000_NORMAL_CLOSURE,
                reason="context_exit",
                close_socket=True,
            )

    async def connect(
        self,
        *,
        websocket: WebSocket,
        user_id: str,
        initial_rooms: list[str] | None = None,
    ) -> ManagedConnection:
        """
        Connect.

        Args:
            websocket: Websocket.
            user_id: User id.
            initial_rooms: Initial rooms.

        Returns:
            ManagedConnection: Result of the operation.

        Example:
            >>> await connect(...)
        """
        await websocket.accept()
        connection_id = str(uuid4())
        connection = ManagedConnection(
            connection_id=connection_id, user_id=str(user_id), websocket=websocket
        )

        async with self._lock:
            self._connections[connection_id] = connection

        for room in initial_rooms or []:
            await self.subscribe(connection_id, room)

        connection.heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(connection_id),
            name=f"ws-heartbeat-{connection_id}",
        )

        self.logger.info(
            "WebSocket connected",
            extra={
                "event": "websocket.connection.opened",
                "connection_id": connection_id,
                "user_id": connection.user_id,
                "rooms": sorted(list(connection.rooms)),
            },
        )
        return connection

    async def disconnect(
        self,
        connection_id: str,
        *,
        code: int = status.WS_1000_NORMAL_CLOSURE,
        reason: str = "disconnect",
        close_socket: bool = True,
    ) -> None:
        """
        Disconnect.

        Args:
            connection_id: Connection id.
            code: Code.
            reason: Reason.
            close_socket: Close socket.

        Returns:
            None.

        Example:
            >>> await disconnect(...)
        """
        connection: ManagedConnection | None = None
        async with self._lock:
            connection = self._connections.pop(connection_id, None)
            if connection is None:
                return

            for room in list(connection.rooms):
                members = self._rooms.get(room)
                if members is None:
                    continue
                members.discard(connection_id)
                if not members:
                    self._rooms.pop(room, None)
            connection.rooms.clear()

        if connection.heartbeat_task is not None:
            connection.heartbeat_task.cancel()
            with suppress(asyncio.CancelledError):
                await connection.heartbeat_task

        if close_socket:
            with suppress(Exception):
                if connection.websocket.client_state != WebSocketState.DISCONNECTED:
                    await connection.websocket.close(code=code, reason=reason)

        self.logger.info(
            "WebSocket disconnected",
            extra={
                "event": "websocket.connection.closed",
                "connection_id": connection_id,
                "user_id": connection.user_id,
                "code": code,
                "reason": reason,
            },
        )

    async def subscribe(self, connection_id: str, room: str) -> None:
        """
        Subscribe.

        Args:
            connection_id: Connection id.
            room: Room.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await subscribe(...)
        """
        normalized_room = self.normalize_room(room)
        async with self._lock:
            connection = self._connections.get(connection_id)
            if connection is None:
                raise WebSocketProtocolError("Connection not found")
            members = self._rooms.setdefault(normalized_room, set())
            members.add(connection_id)
            connection.rooms.add(normalized_room)
        self.logger.info(
            "WebSocket subscribed to room",
            extra={
                "event": "websocket.room.subscribed",
                "connection_id": connection_id,
                "room": normalized_room,
            },
        )

    async def unsubscribe(self, connection_id: str, room: str) -> None:
        """
        Unsubscribe.

        Args:
            connection_id: Connection id.
            room: Room.

        Returns:
            None.

        Example:
            >>> await unsubscribe(...)
        """
        normalized_room = self.normalize_room(room)
        async with self._lock:
            connection = self._connections.get(connection_id)
            if connection is None:
                return
            connection.rooms.discard(normalized_room)
            members = self._rooms.get(normalized_room)
            if members is not None:
                members.discard(connection_id)
                if not members:
                    self._rooms.pop(normalized_room, None)
        self.logger.info(
            "WebSocket unsubscribed from room",
            extra={
                "event": "websocket.room.unsubscribed",
                "connection_id": connection_id,
                "room": normalized_room,
            },
        )

    async def touch(self, connection_id: str) -> None:
        """
        Touch.

        Args:
            connection_id: Connection id.

        Returns:
            None.

        Example:
            >>> await touch(...)
        """
        async with self._lock:
            connection = self._connections.get(connection_id)
            if connection is not None:
                connection.last_seen_at = monotonic()

    def serialize_message(self, payload: dict[str, Any]) -> str:
        """
        Serialize message.

        Args:
            payload: Payload.

        Returns:
            str: Result of the operation.

        Example:
            >>> serialize_message(...)
        """
        return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))

    def deserialize_message(self, raw_message: str) -> dict[str, Any]:
        """
        Deserialize message.

        Args:
            raw_message: Raw message.

        Returns:
            dict[str, Any]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> deserialize_message(...)
        """
        try:
            payload = json.loads(raw_message)
        except json.JSONDecodeError as exc:
            raise WebSocketProtocolError("Message must be valid JSON") from exc
        if not isinstance(payload, dict):
            raise WebSocketProtocolError("Message must be a JSON object")
        message_type = payload.get("type")
        if not isinstance(message_type, str) or not message_type.strip():
            raise WebSocketProtocolError("Message type is required")
        return payload

    async def send_personal(self, connection_id: str, payload: dict[str, Any]) -> None:
        """
        Send personal.

        Args:
            connection_id: Connection id.
            payload: Payload.

        Returns:
            None.

        Example:
            >>> await send_personal(...)
        """
        async with self._lock:
            connection = self._connections.get(connection_id)
        if connection is None:
            return
        await self._safe_send(connection, payload)

    async def broadcast(
        self,
        *,
        room: str,
        payload: dict[str, Any],
        sender_connection_id: str | None = None,
    ) -> None:
        """
        Broadcast.

        Args:
            room: Room.
            payload: Payload.
            sender_connection_id: Sender connection id.

        Returns:
            None.

        Example:
            >>> await broadcast(...)
        """
        normalized_room = self.normalize_room(room)

        envelope = {
            "instance_id": self.instance_id,
            "room": normalized_room,
            "sender_connection_id": sender_connection_id,
            "payload": payload,
        }

        await self._broadcast_local(
            room=normalized_room,
            payload=payload,
            skip_connection_id=sender_connection_id,
        )

        publish_success = await self._publish_redis_envelope(envelope)
        if not publish_success:
            self.logger.warning(
                "WebSocket redis broadcast skipped; local-only broadcast applied",
                extra={
                    "event": "websocket.broadcast.local_only",
                    "room": normalized_room,
                    "sender_connection_id": sender_connection_id,
                },
            )

    async def handle_client_message(
        self, connection_id: str, payload: dict[str, Any]
    ) -> None:
        """
        Handle client message.

        Args:
            connection_id: Connection id.
            payload: Payload.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await handle_client_message(...)
        """
        await self.touch(connection_id)
        message_type = str(payload.get("type", "")).strip().lower()

        if message_type == "pong":
            return

        if message_type == "ping":
            await self.send_personal(connection_id, {"type": "pong"})
            return

        if message_type == "subscribe":
            room = self.normalize_room(str(payload.get("room", "")))
            await self.subscribe(connection_id, room)
            await self.send_personal(
                connection_id, {"type": "subscribed", "room": room}
            )
            return

        if message_type == "unsubscribe":
            room = self.normalize_room(str(payload.get("room", "")))
            await self.unsubscribe(connection_id, room)
            await self.send_personal(
                connection_id, {"type": "unsubscribed", "room": room}
            )
            return

        if message_type in {"message", "broadcast"}:
            room = self.normalize_room(str(payload.get("room", "")))
            body = payload.get("payload")
            if body is None:
                raise WebSocketProtocolError("Message payload is required")
            if not await self._is_subscribed(connection_id, room):
                raise WebSocketProtocolError(
                    "Subscribe to the room before broadcasting",
                    status.WS_1008_POLICY_VIOLATION,
                )
            await self.broadcast(
                room=room,
                payload={
                    "type": "message",
                    "room": room,
                    "payload": body,
                    "sender_connection_id": connection_id,
                },
                sender_connection_id=None,
            )
            return

        raise WebSocketProtocolError(f"Unsupported message type: {message_type}")

    async def _is_subscribed(self, connection_id: str, room: str) -> bool:
        async with self._lock:
            connection = self._connections.get(connection_id)
            if connection is None:
                return False
            return room in connection.rooms

    async def _safe_send(
        self, connection: ManagedConnection, payload: dict[str, Any]
    ) -> None:
        try:
            await connection.websocket.send_text(self.serialize_message(payload))
        except RuntimeError:
            await self.disconnect(
                connection.connection_id,
                code=status.WS_1011_INTERNAL_ERROR,
                reason="send_runtime_error",
                close_socket=False,
            )
        except WebSocketDisconnect:
            await self.disconnect(
                connection.connection_id,
                code=status.WS_1001_GOING_AWAY,
                reason="client_disconnected",
                close_socket=False,
            )
        except Exception:
            self.logger.exception(
                "WebSocket send failed",
                extra={
                    "event": "websocket.send.failed",
                    "connection_id": connection.connection_id,
                },
            )
            await self.disconnect(
                connection.connection_id,
                code=status.WS_1011_INTERNAL_ERROR,
                reason="send_failed",
                close_socket=False,
            )

    async def _broadcast_local(
        self,
        *,
        room: str,
        payload: dict[str, Any],
        skip_connection_id: str | None = None,
    ) -> None:
        async with self._lock:
            member_ids = list(self._rooms.get(room, set()))
            connections = [self._connections.get(member_id) for member_id in member_ids]

        send_tasks = []
        for connection in connections:
            if connection is None:
                continue
            if skip_connection_id and connection.connection_id == skip_connection_id:
                continue
            send_tasks.append(self._safe_send(connection, payload))

        if send_tasks:
            await asyncio.gather(*send_tasks, return_exceptions=False)

        self.logger.info(
            "WebSocket room broadcast completed",
            extra={
                "event": "websocket.broadcast.local",
                "room": room,
                "recipients": len(send_tasks),
            },
        )

    async def _heartbeat_loop(self, connection_id: str) -> None:
        try:
            while True:
                await asyncio.sleep(self.heartbeat_interval_seconds)
                async with self._lock:
                    connection = self._connections.get(connection_id)
                if connection is None:
                    return

                idle_for = monotonic() - connection.last_seen_at
                if idle_for > self.heartbeat_timeout_seconds:
                    self.logger.warning(
                        "WebSocket heartbeat timeout",
                        extra={
                            "event": "websocket.heartbeat.timeout",
                            "connection_id": connection_id,
                            "idle_seconds": round(idle_for, 3),
                        },
                    )
                    await self.disconnect(
                        connection_id,
                        code=status.WS_1001_GOING_AWAY,
                        reason="heartbeat_timeout",
                        close_socket=True,
                    )
                    return

                await self._safe_send(connection, {"type": "ping"})
        except asyncio.CancelledError:
            return

    async def _publish_redis_envelope(self, envelope: dict[str, Any]) -> bool:
        try:
            client = await self._get_or_create_redis_client()
            if client is None:
                return False
            await client.publish(REDIS_CHANNEL, self.serialize_message(envelope))
            self.logger.info(
                "WebSocket message published to redis",
                extra={
                    "event": "websocket.redis.published",
                    "room": envelope.get("room"),
                    "instance_id": self.instance_id,
                },
            )
            return True
        except Exception:
            self.logger.exception(
                "WebSocket redis publish failed",
                extra={
                    "event": "websocket.redis.publish_failed",
                    "room": envelope.get("room"),
                },
            )
            await self._close_redis_client()
            return False

    async def _redis_listener_loop(self) -> None:
        backoff_seconds = 1.0
        while self._running:
            try:
                pubsub = await self._get_or_create_pubsub()
                if pubsub is None:
                    await asyncio.sleep(backoff_seconds)
                    backoff_seconds = min(backoff_seconds * 2, 30.0)
                    continue

                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if not message:
                    backoff_seconds = 1.0
                    await asyncio.sleep(0.05)
                    continue

                raw_data = message.get("data")
                if not isinstance(raw_data, str):
                    continue
                try:
                    envelope = json.loads(raw_data)
                except json.JSONDecodeError:
                    self.logger.warning(
                        "WebSocket redis payload is not valid JSON",
                        extra={"event": "websocket.redis.invalid_payload"},
                    )
                    continue
                if not isinstance(envelope, dict):
                    continue
                if envelope.get("instance_id") == self.instance_id:
                    continue

                room = envelope.get("room")
                payload = envelope.get("payload")
                if not isinstance(room, str) or not isinstance(payload, dict):
                    continue

                await self._broadcast_local(
                    room=room,
                    payload=payload,
                    skip_connection_id=envelope.get("sender_connection_id"),
                )
                backoff_seconds = 1.0
            except asyncio.CancelledError:
                return
            except Exception:
                self.logger.exception(
                    "WebSocket redis listener failed; retrying",
                    extra={"event": "websocket.redis.listener_failed"},
                )
                await self._close_pubsub()
                await self._close_redis_client()
                await asyncio.sleep(backoff_seconds)
                backoff_seconds = min(backoff_seconds * 2, 30.0)

    async def _get_or_create_redis_client(self) -> Redis | None:
        if self._redis_client is not None:
            return self._redis_client
        try:
            self._redis_pool = ConnectionPool.from_url(
                self.redis_url,
                decode_responses=True,
                max_connections=100,
            )
            self._redis_client = Redis(connection_pool=self._redis_pool)
            await self._redis_client.ping()
            self.logger.info(
                "WebSocket redis connection established",
                extra={"event": "websocket.redis.connected"},
            )
            return self._redis_client
        except Exception:
            self.logger.exception(
                "WebSocket redis connection unavailable",
                extra={"event": "websocket.redis.connect_failed"},
            )
            await self._close_redis_client()
            return None

    async def _get_or_create_pubsub(self) -> PubSub | None:
        if self._pubsub is not None:
            return self._pubsub
        client = await self._get_or_create_redis_client()
        if client is None:
            return None
        try:
            self._pubsub = client.pubsub()
            await self._pubsub.subscribe(REDIS_CHANNEL)
            self.logger.info(
                "WebSocket redis listener subscribed",
                extra={"event": "websocket.redis.subscribed", "channel": REDIS_CHANNEL},
            )
            return self._pubsub
        except Exception:
            self.logger.exception(
                "WebSocket redis subscribe failed",
                extra={
                    "event": "websocket.redis.subscribe_failed",
                    "channel": REDIS_CHANNEL,
                },
            )
            await self._close_pubsub()
            return None

    async def _close_pubsub(self) -> None:
        if self._pubsub is not None:
            with suppress(Exception):
                await self._pubsub.close()
            self._pubsub = None

    async def _close_redis_client(self) -> None:
        if self._redis_client is not None:
            with suppress(Exception):
                await self._redis_client.aclose()
            self._redis_client = None
        if self._redis_pool is not None:
            with suppress(Exception):
                await self._redis_pool.aclose()
            self._redis_pool = None

    async def _disconnect_all(self, *, code: int, reason: str) -> None:
        async with self._lock:
            connection_ids = list(self._connections.keys())
        if not connection_ids:
            return
        await asyncio.gather(
            *[
                self.disconnect(
                    connection_id, code=code, reason=reason, close_socket=True
                )
                for connection_id in connection_ids
            ],
            return_exceptions=True,
        )


def broadcast_to_room(
    manager: WebSocketConnectionManager,
    *,
    room_arg: str | Callable[..., str],
    payload_builder: Callable[[Any], dict[str, Any]] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Broadcast to room.

    Args:
        manager: Manager.
        room_arg: Room arg.
        payload_builder: Payload builder.

    Returns:
        Callable[[Callable[..., Any]], Callable[..., Any]]: Result of the operation.

    Example:
        >>> broadcast_to_room(...)
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        async def _broadcast_from_result(*args: Any, **kwargs: Any) -> Any:
            result = await func(*args, **kwargs)

            if callable(room_arg):
                room = room_arg(*args, **kwargs)
            else:
                room = kwargs.get(room_arg)
                if room is None:
                    sig = inspect.signature(func)
                    bound = sig.bind_partial(*args, **kwargs)
                    room = bound.arguments.get(room_arg)

            normalized_room = manager.normalize_room(str(room))
            payload = (
                payload_builder(result)
                if payload_builder
                else {"type": "message", "payload": result}
            )
            await manager.broadcast(room=normalized_room, payload=payload)
            return result

        return _broadcast_from_result

    return decorator


_manager_singleton: WebSocketConnectionManager | None = None


def get_websocket_manager() -> WebSocketConnectionManager:
    """
    Get websocket manager.

    Returns:
        WebSocketConnectionManager: Result of the operation.

    Example:
        >>> get_websocket_manager(...)
    """
    global _manager_singleton
    if _manager_singleton is None:
        _manager_singleton = WebSocketConnectionManager()
    return _manager_singleton
