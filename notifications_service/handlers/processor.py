"""
Notification microservice implementation components.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from typing import TYPE_CHECKING

from notifications_service.handlers.base import NotificationHandler
from notifications_service.handlers.factory import NotificationHandlerFactory
from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.models.notification import Notification
from notifications_service.repositories import (
    NotificationRepository,
    UserLookupRepository,
)
from notifications_service.utils.db import session_scope
from notifications_service.utils.logging import get_logger
from notifications_service.utils.retry import with_retry
from notifications_service.utils.websocket import WebSocketNotificationPublisher

if TYPE_CHECKING:
    from notifications_service.utils.email_sender import EmailSender


class NotificationEventProcessor:
    """
    NotificationEventProcessor.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        *,
        session_factory: Callable[[], Session],
        repository_type: type[NotificationRepository],
        handler_factory: NotificationHandlerFactory,
        websocket_publisher: WebSocketNotificationPublisher,
        retry_attempts: int,
        retry_base_delay_seconds: float,
        subscribed_topics: list[str] | None = None,
        email_sender: EmailSender | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._repository_type = repository_type
        self._handler_factory = handler_factory
        self._websocket_publisher = websocket_publisher
        self._retry_attempts = retry_attempts
        self._retry_base_delay_seconds = retry_base_delay_seconds
        self._subscribed_topics = set(subscribed_topics or [])
        self._email_sender = email_sender
        self._logger = get_logger(__name__)

    async def process_event(self, raw_event: str) -> None:
        """
        Process event.

        Args:
            raw_event: Raw event.

        Returns:
            None.

        Example:
            >>> await process_event(...)
        """
        event = NotificationEvent.model_validate_json(raw_event)
        correlation_id = event.causation_id or event.id
        if self._subscribed_topics and event.name not in self._subscribed_topics:
            self._logger.debug(
                "Skipping event outside configured subscriptions",
                extra={
                    "event": "notification.event.unsubscribed",
                    "domain_event_name": event.name,
                    "domain_event_id": event.id,
                    "correlation_id": correlation_id,
                },
            )
            return

        handlers = self._handler_factory.resolve_all(event)
        if not handlers:
            self._logger.debug(
                "Skipping unsupported notification event",
                extra={
                    "event": "notification.event.unsupported",
                    "domain_event_name": event.name,
                    "domain_event_id": event.id,
                    "correlation_id": correlation_id,
                },
            )
            return

        rows = self._build_notification_rows(event=event, handlers=handlers)
        if not rows:
            self._logger.debug(
                "No notifications generated from event",
                extra={
                    "event": "notification.event.noop",
                    "domain_event_name": event.name,
                    "domain_event_id": event.id,
                    "correlation_id": correlation_id,
                },
            )
            return

        notifications = await with_retry(
            lambda: self._persist_notifications(rows),
            max_attempts=self._retry_attempts,
            base_delay_seconds=self._retry_base_delay_seconds,
        )

        for notification in notifications:

            async def publish_current_notification() -> None:
                await self._websocket_publisher.publish_user_notification(
                    notification=notification,
                    actor_id=event.actor_id,
                    source_event_name=event.name,
                )

            await with_retry(
                publish_current_notification,
                max_attempts=self._retry_attempts,
                base_delay_seconds=self._retry_base_delay_seconds,
            )

            if self._email_sender is not None:
                try:
                    await self._email_sender.send_for_notification(
                        notification=notification,
                        event=event,
                    )
                except Exception:
                    self._logger.exception(
                        "Email send failed for notification",
                        extra={
                            "event": "email.send_exception",
                            "notification_id": str(notification.id),
                        },
                    )

        self._logger.info(
            "Notification event processed",
            extra={
                "event": "notification.event.processed",
                "domain_event_name": event.name,
                "domain_event_id": event.id,
                "created_count": len(notifications),
                "correlation_id": correlation_id,
            },
        )

    def _build_notification_rows(
        self,
        *,
        event: NotificationEvent,
        handlers: list[NotificationHandler],
    ) -> list[NotificationCreate]:
        dedupe_keys: set[tuple[str, str, str | None]] = set()
        rows: list[NotificationCreate] = []
        with session_scope(self._session_factory) as db_session:
            user_lookup = UserLookupRepository(db_session)
            for handler in handlers:
                handler_rows = handler.build_notifications(
                    event, user_lookup=user_lookup
                )
                for row in handler_rows:
                    dedupe_key = (row.user_id, row.type, row.link)
                    if dedupe_key in dedupe_keys:
                        continue
                    dedupe_keys.add(dedupe_key)
                    rows.append(row)
        return rows

    async def _persist_notifications(
        self, rows: list[NotificationCreate]
    ) -> list[Notification]:
        with session_scope(self._session_factory) as db_session:
            repository = self._repository_type(db_session)
            return repository.create_many(rows)
