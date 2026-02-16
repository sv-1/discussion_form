"""
Notification microservice implementation components.
"""

from __future__ import annotations

from notifications_service.handlers.base import NotificationHandler
from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.repositories import UserLookupRepository
from notifications_service.utils.links import build_thread_link


class ThreadCommentNotificationHandler(NotificationHandler):
    """
    ThreadCommentNotificationHandler.

    This class encapsulates related behavior for its module layer.
    """

    event_name = "comment.created"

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

        targets: list[str] = []
        notify_user_ids = event.payload.get("notify_user_ids")
        if isinstance(notify_user_ids, list):
            for raw_user_id in notify_user_ids:
                candidate = str(raw_user_id).strip()
                if candidate:
                    targets.append(candidate)

        thread_owner_id = str(event.payload.get("thread_owner_id") or "").strip()
        if thread_owner_id:
            targets.append(thread_owner_id)

        unique_targets: list[str] = []
        seen: set[str] = set()
        for user_id in targets:
            if user_id in seen:
                continue
            seen.add(user_id)
            unique_targets.append(user_id)

        recipients = [
            user_id for user_id in unique_targets if user_id and user_id != event.actor_id
        ]
        if not recipients:
            return []

        thread_id = str(event.thread_id) if event.thread_id else None
        comment_id = str(event.payload.get("comment_id") or "").strip() or None
        link = str(event.payload.get("link", "")).strip() or build_thread_link(
            thread_id=thread_id,
            comment_id=comment_id,
        )
        content = str(
            event.payload.get(
                "notification_message", "Someone commented on your thread"
            )
        )

        return [
            NotificationCreate(
                user_id=user_id,
                type="comment_created",
                content=content,
                link=link,
            )
            for user_id in recipients
        ]
