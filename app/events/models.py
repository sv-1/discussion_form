"""
Domain event infrastructure and orchestration utilities.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class DomainEvent(BaseModel):
    """
    DomainEvent.

    This class encapsulates related behavior for its module layer.
    """

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    actor_id: str
    thread_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    causation_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    attempts: int = 0
