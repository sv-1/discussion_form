"""
Notification microservice implementation components.
"""

from __future__ import annotations

from notifications_service.handlers.base import NotificationHandler
from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.repositories import UserLookupRepository
from notifications_service.utils.links import build_thread_link
from notifications_service.utils.mentions import extract_mentions


class MentionNotificationHandler(NotificationHandler):
    """
    MentionNotificationHandler.

    This class encapsulates related behavior for its module layer.
    """

    event_name = "user.mentioned"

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
        mentions_payload = event.payload.get("mentions")
        if isinstance(mentions_payload, list):
            mentions = [
                str(value).strip().lower()
                for value in mentions_payload
                if str(value).strip()
            ]
        else:
            content = str(event.payload.get("content") or "")
            mentions = extract_mentions(content)
        if not mentions:
            return []

        mention_map = user_lookup.find_user_ids_by_mentions(mentions)
        if not mention_map:
            return []

        thread_id = str(event.thread_id) if event.thread_id else None
        comment_id = str(event.payload.get("comment_id") or "").strip() or None
        link = str(event.payload.get("link", "")).strip() or build_thread_link(
            thread_id=thread_id,
            comment_id=comment_id,
        )
        message = str(
            event.payload.get(
                "mention_notification_message", "You were mentioned in a comment"
            )
        )

        rows: list[NotificationCreate] = []
        seen_user_ids: set[str] = set()
        for mention in mentions:
            user_ids = mention_map.get(mention, [])
            if not user_ids:
                continue
            for user_id in user_ids:
                if user_id == event.actor_id:
                    continue
                if user_id in seen_user_ids:
                    continue
                seen_user_ids.add(user_id)
                rows.append(
                    NotificationCreate(
                        user_id=user_id,
                        type="mention",
                        content=message,
                        link=link,
                    )
                )
        return rows
