"""
Data model definitions for persistence and serialization.
"""

from notifications_service.models.base import Base
from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.models.notification import Notification

__all__ = [
    "Base",
    "Notification",
    "NotificationCreate",
    "NotificationEvent",
]
