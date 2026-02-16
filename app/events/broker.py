"""
Domain event infrastructure and orchestration utilities.
"""

from __future__ import annotations

import asyncio
import time
from contextlib import suppress

from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.logging import get_logger
from app.events.models import DomainEvent
from app.events.observers import (
    DomainEventObserver,
    WebSocketBroadcastObserver,
)


class DomainEventBroker:
    """
    DomainEventBroker.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self.logger = get_logger(__name__)
        self.redis_url = settings.redis_queue_url
        self.queue_key = "domain_events:queue"
        self.notification_queue_key = "notifications:events"
        self.processing_key = "domain_events:processing"
        self.dead_letter_key = "domain_events:dead_letter"
        self.max_attempts = 5

        self._observers: list[DomainEventObserver] = []
        self._redis: Redis | None = None
        self._worker_task: asyncio.Task[None] | None = None
        self._running = False
        self._redis_failed_at: float | None = None
        self._redis_retry_cooldown: float = 30.0

    def register(self, observer: DomainEventObserver) -> None:
        """
        Register.

        Args:
            observer: Observer.

        Returns:
            None.

        Example:
            >>> register(...)
        """
        self._observers.append(observer)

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
        self._worker_task = asyncio.create_task(
            self._worker_loop(), name="domain-event-worker"
        )
        self.logger.info(
            "Domain event broker started",
            extra={"event": "domain_event.broker.started"},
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
        if self._worker_task is not None:
            self._worker_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._worker_task
            self._worker_task = None
        await self._close_redis()
        self.logger.info(
            "Domain event broker stopped",
            extra={"event": "domain_event.broker.stopped"},
        )

    async def publish(self, event: DomainEvent) -> None:
        """
        Publish.

        Args:
            event: Event.

        Returns:
            None.

        Example:
            >>> await publish(...)
        """
        serialized = event.model_dump_json()
        redis = await self._get_redis()
        if redis is None:
            await self._dispatch(event)
            return

        try:
            await redis.rpush(self.queue_key, serialized)
            try:
                await redis.rpush(self.notification_queue_key, serialized)
            except Exception:
                self.logger.exception(
                    "Notification queue publish failed",
                    extra={
                        "event": "domain_event.notification_queue_publish_failed",
                        "domain_event_id": event.id,
                        "domain_event_name": event.name,
                    },
                )
            self.logger.info(
                "Domain event queued",
                extra={
                    "event": "domain_event.queued",
                    "domain_event_id": event.id,
                    "domain_event_name": event.name,
                },
            )
        except Exception:
            self.logger.exception(
                "Domain event queue publish failed, dispatching directly",
                extra={
                    "event": "domain_event.queue_publish_failed",
                    "domain_event_id": event.id,
                    "domain_event_name": event.name,
                },
            )
            await self._dispatch(event)

    async def _worker_loop(self) -> None:
        backoff_seconds = 1.0
        while self._running:
            redis = await self._get_redis()
            if redis is None:
                await asyncio.sleep(backoff_seconds)
                backoff_seconds = min(backoff_seconds * 2, 30.0)
                continue

            try:
                raw = await redis.brpoplpush(self.queue_key, self.processing_key, 1)
                if raw is None:
                    backoff_seconds = 1.0
                    continue

                event = DomainEvent.model_validate_json(raw)
                processed = await self._dispatch(event)

                await redis.lrem(self.processing_key, 1, raw)
                if not processed:
                    await self._requeue_or_dead_letter(redis, event)
                backoff_seconds = 1.0
            except asyncio.CancelledError:
                return
            except Exception:
                self.logger.exception(
                    "Domain event worker loop failed, retrying",
                    extra={"event": "domain_event.worker.failed"},
                )
                await self._close_redis()
                await asyncio.sleep(backoff_seconds)
                backoff_seconds = min(backoff_seconds * 2, 30.0)

    async def _requeue_or_dead_letter(self, redis: Redis, event: DomainEvent) -> None:
        event.attempts += 1
        payload = event.model_dump_json()

        if event.attempts >= self.max_attempts:
            await redis.rpush(self.dead_letter_key, payload)
            self.logger.error(
                "Domain event moved to dead-letter queue",
                extra={
                    "event": "domain_event.dead_letter",
                    "domain_event_id": event.id,
                    "domain_event_name": event.name,
                    "attempts": event.attempts,
                },
            )
            return

        await redis.rpush(self.queue_key, payload)
        self.logger.warning(
            "Domain event re-queued",
            extra={
                "event": "domain_event.requeued",
                "domain_event_id": event.id,
                "domain_event_name": event.name,
                "attempts": event.attempts,
            },
        )

    async def _dispatch(self, event: DomainEvent) -> bool:
        if not self._observers:
            return False

        any_success = False
        websocket_success = False
        websocket_required_events = {"comment.created", "like.toggled"}
        for observer in self._observers:
            try:
                handled = await observer(event)
                any_success = any_success or bool(handled)
                if isinstance(observer, WebSocketBroadcastObserver):
                    websocket_success = websocket_success or bool(handled)
            except Exception:
                observer_name = getattr(observer, "__class__", type(observer)).__name__
                self.logger.exception(
                    "Domain event observer failed",
                    extra={
                        "event": "domain_event.observer.failed",
                        "observer": observer_name,
                        "domain_event_id": event.id,
                        "domain_event_name": event.name,
                    },
                )

        if event.name in websocket_required_events and not websocket_success:
            return False
        if any_success:
            return True
        # Events only meant for other services are treated as successfully dispatched
        # to avoid local requeue/dead-letter churn in this worker.
        return event.name not in websocket_required_events

    async def _get_redis(self) -> Redis | None:
        if self._redis is not None:
            return self._redis
        # Skip reconnection attempts during the cooldown window after a failure.
        if self._redis_failed_at is not None:
            if time.monotonic() - self._redis_failed_at < self._redis_retry_cooldown:
                return None
        try:
            self._redis = Redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )
            await self._redis.ping()
            self._redis_failed_at = None
            return self._redis
        except Exception:
            self._redis_failed_at = time.monotonic()
            await self._close_redis()
            return None

    async def _close_redis(self) -> None:
        if self._redis is not None:
            with suppress(Exception):
                await self._redis.aclose()
            self._redis = None


_event_broker_singleton: DomainEventBroker | None = None


def get_event_broker() -> DomainEventBroker:
    """
    Get event broker.

    Returns:
        DomainEventBroker: Result of the operation.

    Example:
        >>> get_event_broker(...)
    """
    global _event_broker_singleton
    if _event_broker_singleton is None:
        broker = DomainEventBroker()
        broker.register(WebSocketBroadcastObserver())
        # Notifications are handled by the notifications_service microservice,
        # which consumes events from the "notifications:events" Redis queue.
        _event_broker_singleton = broker
    return _event_broker_singleton
