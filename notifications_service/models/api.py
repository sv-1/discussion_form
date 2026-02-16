"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    """
    NotificationResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    type: str
    content: str
    link: str | None = None
    is_read: bool
    created_at: str


class NotificationsListResponse(BaseModel):
    """
    NotificationsListResponse.

    This class encapsulates related behavior for its module layer.
    """

    items: list[NotificationResponse]
    unread_count: int


class MessageResponse(BaseModel):
    """
    MessageResponse.

    This class encapsulates related behavior for its module layer.
    """

    message: str
