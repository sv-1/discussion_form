"""
Notification microservice implementation components.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import Any

from redis.asyncio import Redis

from notifications_service.consumers.base import EventConsumer
from notifications_service.utils.logging import get_logger


class RedisEventConsumer(EventConsumer):
    """
    RedisEventConsumer.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        *,
        redis_url: str,
        queue_key: str,
        processing_key: str,
        dead_letter_key: str,
        processed_key_prefix: str,
        processed_ttl_seconds: int,
        max_attempts: int,
    ) -> None:
        self.redis_url = redis_url
        self.queue_key = queue_key
        self.processing_key = processing_key
        self.dead_letter_key = dead_letter_key
        self.processed_key_prefix = processed_key_prefix
        self.processed_ttl_seconds = processed_ttl_seconds
        self.max_attempts = max_attempts
        self._logger = get_logger(__name__)
        self._redis: Redis | None = None
        self._worker_task: asyncio.Task[None] | None = None
        self._running = False
        self._handler: Callable[[str], Awaitable[None]] | None = None

    async def start(self, event_handler: Callable[[str], Awaitable[None]]) -> None:
        """
        Start.

        Args:
            event_handler: Event handler.

        Returns:
            None.

        Example:
            >>> await start(...)
        """
        if self._running:
            return
        self._handler = event_handler
        redis = Redis.from_url(self.redis_url, decode_responses=True)
        await redis.ping()
        self._redis = redis
        self._running = True
        self._worker_task = asyncio.create_task(
            self._worker_loop(), name="notifications-redis-consumer"
        )
        self._logger.info(
            "Redis notification consumer started",
            extra={
                "event": "notification.consumer.redis.started",
                "queue": self.queue_key,
            },
        )

    async def stop(self) -> None:
        """
        Stop.

        Returns:
            None.

        Example:
            >>> await stop(...)
        """
        self._running = False
        if self._worker_task is not None:
            self._worker_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._worker_task
            self._worker_task = None
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None
        self._logger.info(
            "Redis notification consumer stopped",
            extra={"event": "notification.consumer.redis.stopped"},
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

    async def _worker_loop(self) -> None:
        redis = self._require_redis()
        handler = self._require_handler()

        while self._running:
            raw_message: str | None = None
            try:
                raw_message = await redis.brpoplpush(
                    self.queue_key, self.processing_key, timeout=1
                )
                if raw_message is None:
                    continue

                event_id = self._extract_event_id(raw_message)
                if event_id is not None and await self._is_duplicate(event_id):
                    await self._ack(raw_message)
                    self._logger.info(
                        "Skipping duplicate notification event",
                        extra={
                            "event": "notification.consumer.redis.duplicate",
                            "domain_event_id": event_id,
                        },
                    )
                    continue

                await handler(raw_message)
                if event_id is not None:
                    await self._mark_processed(event_id)
                await self._ack(raw_message)
            except asyncio.CancelledError:
                return
            except Exception:
                if raw_message is not None:
                    await self._retry_or_dead_letter(raw_message)
                else:
                    self._logger.exception(
                        "Redis consumer loop error",
                        extra={"event": "notification.consumer.redis.loop_failed"},
                    )
                    await asyncio.sleep(1)

    async def _retry_or_dead_letter(self, raw_message: str) -> None:
        redis = self._require_redis()

        attempts = 0
        retry_payload = raw_message
        event_id: str | None = None
        try:
            payload = json.loads(raw_message)
            if isinstance(payload, dict):
                value = payload.get("id")
                if value is not None:
                    event_id = str(value)
                attempts = int(payload.get("attempts", 0)) + 1
                payload["attempts"] = attempts
                retry_payload = json.dumps(
                    payload, ensure_ascii=True, separators=(",", ":")
                )
        except Exception:
            attempts = self.max_attempts

        if attempts < self.max_attempts:
            with suppress(Exception):
                await redis.rpush(self.queue_key, retry_payload)
                await self._ack(raw_message)
            self._logger.warning(
                "Redis notification event retried",
                extra={
                    "event": "notification.consumer.redis.retried",
                    "domain_event_id": event_id,
                    "attempts": attempts,
                    "max_attempts": self.max_attempts,
                },
            )
            return

        with suppress(Exception):
            await redis.rpush(self.dead_letter_key, retry_payload)
            await self._ack(raw_message)
        self._logger.exception(
            "Redis notification event processing failed; moved to dead-letter",
            extra={
                "event": "notification.consumer.redis.process_failed",
                "domain_event_id": event_id,
                "attempts": attempts,
                "max_attempts": self.max_attempts,
            },
        )

    async def _ack(self, raw_message: str) -> None:
        redis = self._require_redis()
        with suppress(Exception):
            await redis.lrem(self.processing_key, 1, raw_message)

    async def _is_duplicate(self, event_id: str) -> bool:
        redis = self._require_redis()
        key = f"{self.processed_key_prefix}{event_id}"
        return bool(await redis.exists(key))

    async def _mark_processed(self, event_id: str) -> None:
        redis = self._require_redis()
        key = f"{self.processed_key_prefix}{event_id}"
        await redis.set(key, "1", ex=max(1, self.processed_ttl_seconds))

    def _extract_event_id(self, raw_message: str) -> str | None:
        try:
            payload = json.loads(raw_message)
        except Exception:
            return None
        if not isinstance(payload, dict):
            return None
        value = payload.get("id")
        if value is None:
            return None
        parsed = str(value).strip()
        return parsed or None

    def _require_redis(self) -> Any:
        if self._redis is None:
            raise RuntimeError("Redis consumer is not connected")
        return self._redis

    def _require_handler(self) -> Callable[[str], Awaitable[None]]:
        if self._handler is None:
            raise RuntimeError("Redis consumer started without an event handler")
        return self._handler
