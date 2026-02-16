"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from redis.asyncio import Redis

from notifications_service.models.notification import Notification
from notifications_service.utils.logging import get_logger


class WebSocketNotificationPublisher:
    """
    WebSocketNotificationPublisher.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, *, redis_url: str, channel: str) -> None:
        self.redis_url = redis_url
        self.channel = channel
        self._redis: Redis | None = None
        self._logger = get_logger(__name__)

    async def startup(self) -> None:
        """
        Startup.

        Returns:
            None.

        Example:
            >>> await startup(...)
        """
        redis = Redis.from_url(self.redis_url, decode_responses=True)
        await redis.ping()
        self._redis = redis
        self._logger.info(
            "WebSocket notification publisher ready",
            extra={"event": "notification.websocket.publisher.started"},
        )

    async def shutdown(self) -> None:
        """
        Shutdown.

        Returns:
            None.

        Example:
            >>> await shutdown(...)
        """
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None
        self._logger.info(
            "WebSocket notification publisher stopped",
            extra={"event": "notification.websocket.publisher.stopped"},
        )

    async def is_healthy(self) -> bool:
        """
        Is healthy.

        Returns:
            bool: Result of the operation.

        Example:
            >>> await is_healthy(...)
        """
        if self._redis is None:
            return False
        try:
            return bool(await self._redis.ping())
        except Exception:
            return False

    async def publish_user_notification(
        self,
        *,
        notification: Notification,
        actor_id: str,
        source_event_name: str,
    ) -> None:
        """
        Publish user notification.

        Args:
            notification: Notification.
            actor_id: Actor id.
            source_event_name: Source event name.

        Returns:
            None.

        Example:
            >>> await publish_user_notification(...)
        """
        if self._redis is None:
            return
        redis = self._redis

        room = f"user:{notification.user_id}"
        payload: dict[str, Any] = {
            "type": "notification",
            "event": "notification.created",
            "payload": {
                "id": notification.id,
                "user_id": notification.user_id,
                "type": notification.type,
                "content": notification.content,
                "link": notification.link,
                "is_read": notification.is_read,
                "created_at": notification.created_at.isoformat(),
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor": {"user_id": actor_id},
            "source_event": source_event_name,
        }

        envelope = {
            "instance_id": "notifications-service",
            "room": room,
            "sender_connection_id": None,
            "payload": payload,
        }
        await redis.publish(
            self.channel, json.dumps(envelope, ensure_ascii=True, separators=(",", ":"))
        )
        self._logger.info(
            "WebSocket user notification published",
            extra={
                "event": "notification.websocket.published",
                "user_id": notification.user_id,
                "notification_id": notification.id,
            },
        )
