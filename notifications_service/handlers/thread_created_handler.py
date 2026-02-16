"""
Notification microservice implementation components.
"""

from __future__ import annotations

from notifications_service.handlers.base import NotificationHandler
from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.repositories import UserLookupRepository
from notifications_service.utils.links import build_thread_link


class ThreadCreatedNotificationHandler(NotificationHandler):
    """
    ThreadCreatedNotificationHandler.

    This class encapsulates related behavior for its module layer.
    """

    event_name = "thread.created"

    def can_handle(self, event: NotificationEvent) -> bool:
        """
        Can handle.

        Args:
            event: Event.

        Returns:
            bool: Result of the operation.

        Example:
            >>> can_handle(...)
        """
        return event.name == self.event_name

    def build_notifications(
        self,
        event: NotificationEvent,
        *,
        user_lookup: UserLookupRepository,
    ) -> list[NotificationCreate]:
        """
        Build notifications.

        Args:
            event: Event.
            user_lookup: User lookup.

        Returns:
            list[NotificationCreate]: Result of the operation.

        Example:
            >>> build_notifications(...)
        """
        del user_lookup

        notify_user_ids = event.payload.get("notify_user_ids")
        if not isinstance(notify_user_ids, list):
            return []

        unique_targets: list[str] = []
        seen: set[str] = set()
        for raw_user_id in notify_user_ids:
            user_id = str(raw_user_id).strip()
            if not user_id or user_id == event.actor_id or user_id in seen:
                continue
            seen.add(user_id)
            unique_targets.append(user_id)

        if not unique_targets:
            return []

        thread_id = str(event.thread_id) if event.thread_id else None
        link = str(event.payload.get("link", "")).strip() or build_thread_link(
            thread_id=thread_id,
        )
        content = str(
            event.payload.get("notification_message", "A new thread was posted")
        )

        return [
            NotificationCreate(
                user_id=user_id,
                type="new_thread",
                content=content,
                link=link,
            )
            for user_id in unique_targets
        ]
