"""
Notification microservice implementation components.
"""

from notifications_service.handlers.factory import NotificationHandlerFactory
from notifications_service.handlers.like_handler import (
    LikeNotificationHandler,
    LikeToggledNotificationHandler,
)
from notifications_service.handlers.mention_handler import MentionNotificationHandler
from notifications_service.handlers.processor import NotificationEventProcessor
from notifications_service.handlers.reply_handler import ReplyNotificationHandler
from notifications_service.handlers.thread_created_handler import (
    ThreadCreatedNotificationHandler,
)
from notifications_service.handlers.thread_comment_handler import (
    ThreadCommentNotificationHandler,
)

__all__ = [
    "LikeNotificationHandler",
    "LikeToggledNotificationHandler",
    "MentionNotificationHandler",
    "NotificationHandlerFactory",
    "NotificationEventProcessor",
    "ReplyNotificationHandler",
    "ThreadCreatedNotificationHandler",
    "ThreadCommentNotificationHandler",
]
