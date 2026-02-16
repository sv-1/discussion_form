"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class NotificationEvent(BaseModel):
    """
    NotificationEvent.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    name: str
    actor_id: str
    thread_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    causation_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    attempts: int = 0


class NotificationCreate(BaseModel):
    """
    NotificationCreate.

    This class encapsulates related behavior for its module layer.
    """

    user_id: str
    type: str
    content: str
    link: str | None = None
