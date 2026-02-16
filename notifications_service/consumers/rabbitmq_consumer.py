"""
Notification microservice implementation components.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import Any

from notifications_service.consumers.base import EventConsumer
from notifications_service.utils.logging import get_logger


class RabbitMQEventConsumer(EventConsumer):
    """
    RabbitMQEventConsumer.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, *, rabbitmq_url: str, queue_name: str) -> None:
        self.rabbitmq_url = rabbitmq_url
        self.queue_name = queue_name
        self._logger = get_logger(__name__)

        self._running = False
        self._handler: Callable[[str], Awaitable[None]] | None = None
        self._worker_task: asyncio.Task[None] | None = None

        self._connection: Any = None
        self._channel: Any = None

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
        self._running = True
        self._worker_task = asyncio.create_task(
            self._worker_loop(), name="notifications-rabbitmq-consumer"
        )
        self._logger.info(
            "RabbitMQ notification consumer started",
            extra={
                "event": "notification.consumer.rabbitmq.started",
                "queue": self.queue_name,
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
        await self._close()
        self._logger.info(
            "RabbitMQ notification consumer stopped",
            extra={"event": "notification.consumer.rabbitmq.stopped"},
        )

    async def is_healthy(self) -> bool:
        """
        Is healthy.

        Returns:
            bool: Result of the operation.

        Example:
            >>> await is_healthy(...)
        """
        return self._connection is not None and not self._connection.is_closed

    async def _worker_loop(self) -> None:
        handler = self._handler
        if handler is None:
            raise RuntimeError("RabbitMQ consumer started without an event handler")
        try:
            import aio_pika
        except ImportError as exc:  # pragma: no cover - dependency is optional
            raise RuntimeError(
                "aio-pika is required for RabbitMQ queue backend. "
                "Install it and restart the service."
            ) from exc

        backoff_seconds = 1.0
        while self._running:
            try:
                self._connection = await aio_pika.connect_robust(self.rabbitmq_url)
                self._channel = await self._connection.channel()
                queue = await self._channel.declare_queue(self.queue_name, durable=True)
                async with queue.iterator() as iterator:
                    async for message in iterator:
                        if not self._running:
                            return
                        async with message.process(requeue=False):
                            await handler(message.body.decode("utf-8"))
                backoff_seconds = 1.0
            except asyncio.CancelledError:
                return
            except Exception:
                self._logger.exception(
                    "RabbitMQ consumer loop failed; retrying",
                    extra={"event": "notification.consumer.rabbitmq.failed"},
                )
                await self._close()
                await asyncio.sleep(backoff_seconds)
                backoff_seconds = min(backoff_seconds * 2, 30.0)

    async def _close(self) -> None:
        if self._channel is not None:
            with suppress(Exception):
                await self._channel.close()
            self._channel = None

        if self._connection is not None:
            with suppress(Exception):
                await self._connection.close()
            self._connection = None
