"""
Notification microservice implementation components.
"""

from __future__ import annotations

from notifications_service.handlers.base import NotificationHandler
from notifications_service.handlers.like_handler import LikeNotificationHandler
from notifications_service.handlers.mention_handler import MentionNotificationHandler
from notifications_service.handlers.reply_handler import ReplyNotificationHandler
from notifications_service.handlers.thread_created_handler import (
    ThreadCreatedNotificationHandler,
)
from notifications_service.handlers.thread_comment_handler import (
    ThreadCommentNotificationHandler,
)
from notifications_service.models.events import NotificationEvent


class NotificationHandlerFactory:
    """
    NotificationHandlerFactory.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, handlers: list[NotificationHandler] | None = None) -> None:
        self.handlers = handlers or [
            ThreadCreatedNotificationHandler(),
            ThreadCommentNotificationHandler(),
            ReplyNotificationHandler(),
            MentionNotificationHandler(),
            LikeNotificationHandler(),
        ]

    def resolve_all(self, event: NotificationEvent) -> list[NotificationHandler]:
        """
        Resolve all.

        Args:
            event: Event.

        Returns:
            list[NotificationHandler]: Result of the operation.

        Example:
            >>> resolve_all(...)
        """
        return [handler for handler in self.handlers if handler.can_handle(event)]
