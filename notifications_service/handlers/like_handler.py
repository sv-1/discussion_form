"""
Notification microservice implementation components.
"""

from __future__ import annotations

from notifications_service.handlers.base import NotificationHandler
from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.repositories import UserLookupRepository
from notifications_service.utils.links import build_thread_link


class LikeNotificationHandler(NotificationHandler):
    """
    LikeNotificationHandler.

    This class encapsulates related behavior for its module layer.
    """

    event_name = "like.toggled"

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
        liked = bool(event.payload.get("liked"))
        if not liked:
            return []

        owner_user_id = str(event.payload.get("owner_user_id", "")).strip()
        if not owner_user_id or owner_user_id == event.actor_id:
            return []

        content = str(
            event.payload.get("notification_message", "Your content got a new like")
        )
        link = str(event.payload.get("link", "")).strip() or build_thread_link(
            thread_id=str(event.thread_id) if event.thread_id else None,
            comment_id=(
                str(event.payload.get("target_id"))
                if str(event.payload.get("target_type")) == "comment"
                else None
            ),
        )
        return [
            NotificationCreate(
                user_id=owner_user_id,
                type="like_created",
                content=content,
                link=link,
            )
        ]


# Backward-compatible alias for older imports.
LikeToggledNotificationHandler = LikeNotificationHandler
