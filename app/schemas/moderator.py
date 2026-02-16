"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class ModeratorQueueStatus(StrEnum):
    """
    ModeratorQueueStatus.

    This class encapsulates related behavior for its module layer.
    """

    PENDING = "pending"
    COMPLETED = "completed"


class ModeratorReviewAction(StrEnum):
    """
    ModeratorReviewAction.

    This class encapsulates related behavior for its module layer.
    """

    APPROVED = "approved"
    DELETED = "deleted"


class ModeratorQueueItemResponse(BaseModel):
    """
    ModeratorQueueItemResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    item_type: str
    item_id: str
    action: str
    status: ModeratorQueueStatus
    raw_status: str
    moderator_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    thread_title: str | None = None
    thread_author_name: str | None = None
    thread_description: str | None = None


class ModeratorQueueListResponse(BaseModel):
    """
    ModeratorQueueListResponse.

    This class encapsulates related behavior for its module layer.
    """

    items: list[ModeratorQueueItemResponse]
    page: int
    size: int
    total: int


class ModeratorQueueReviewRequest(BaseModel):
    """
    ModeratorQueueReviewRequest.

    This class encapsulates related behavior for its module layer.
    """

    action: ModeratorReviewAction


class ModeratorQueueReviewResponse(BaseModel):
    """
    ModeratorQueueReviewResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    action: str
    status: ModeratorQueueStatus
    raw_status: str
    moderator_id: str
    completed_at: datetime


class ModeratorStatsResponse(BaseModel):
    """
    ModeratorStatsResponse.

    This class encapsulates related behavior for its module layer.
    """

    pending_count: int
    completed_count: int
    reviewed_by_me: int
    last_reviewed_at: datetime | None = None
