"""
Notification microservice implementation components.
"""

from __future__ import annotations

from notifications_service.handlers.base import NotificationHandler
from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.repositories import UserLookupRepository
from notifications_service.utils.links import build_thread_link


class ReplyNotificationHandler(NotificationHandler):
    """
    ReplyNotificationHandler.

    This class encapsulates related behavior for its module layer.
    """

    event_name = "comment.replied"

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
        parent_owner_id = str(event.payload.get("parent_owner_id") or "").strip()
        if not parent_owner_id:
            parent_comment_id = str(
                event.payload.get("parent_comment_id") or ""
            ).strip()
            if parent_comment_id:
                parent_owner_id = str(
                    user_lookup.get_comment_author_id(parent_comment_id) or ""
                ).strip()

        if not parent_owner_id or parent_owner_id == event.actor_id:
            return []

        thread_id = str(event.thread_id) if event.thread_id else None
        comment_id = str(event.payload.get("comment_id") or "").strip() or None
        link = str(event.payload.get("link", "")).strip() or build_thread_link(
            thread_id=thread_id,
            comment_id=comment_id,
        )
        content = str(
            event.payload.get("reply_notification_message", "You received a reply")
        )

        return [
            NotificationCreate(
                user_id=parent_owner_id,
                type="reply",
                content=content,
                link=link,
            )
        ]
