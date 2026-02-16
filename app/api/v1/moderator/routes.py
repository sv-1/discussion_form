"""
HTTP route handlers for the moderator API module.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Query

from app.core.dependencies import get_moderator_service, require_role_dependency
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.moderator import (
    ModeratorQueueListResponse,
    ModeratorQueueReviewRequest,
    ModeratorQueueReviewResponse,
    ModeratorQueueStatus,
    ModeratorStatsResponse,
)
from app.services.authorization_service import RoleName
from app.services.moderator_service import ModeratorService

router = APIRouter()

ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Bad request"},
    401: {"model": ErrorResponse, "description": "Authentication required"},
    403: {"model": ErrorResponse, "description": "Moderator role required"},
    404: {"model": ErrorResponse, "description": "Resource not found"},
    422: {"model": ErrorResponse, "description": "Validation error"},
}


@router.get(
    "/queue",
    response_model=ModeratorQueueListResponse,
    responses=ERROR_RESPONSES,
    summary="Get Moderation Queue",
    description="Returns moderation queue items. Use `status=pending|completed` filter.",
)
async def get_moderation_queue(
    status_filter: ModeratorQueueStatus | None = Query(default=None, alias="status"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(require_role_dependency(RoleName.MODERATOR)),
    moderator_service: ModeratorService = Depends(get_moderator_service),
) -> ModeratorQueueListResponse:
    """
    Get moderation queue.

    Args:
        status_filter: Status filter.
        page: Page.
        size: Size.
        current_user: Current user.
        moderator_service: Moderator service.

    Returns:
        ModeratorQueueListResponse: Result of the operation.

    Example:
        >>> await get_moderation_queue(...)
    """
    return await moderator_service.get_queue(
        current_user=current_user,
        status_filter=status_filter,
        page=page,
        size=size,
    )


@router.post(
    "/queue/{item_id}/review",
    response_model=ModeratorQueueReviewResponse,
    responses=ERROR_RESPONSES,
    summary="Review Moderation Queue Item",
    description="Marks moderation item as reviewed with action `approved` or `deleted`.",
)
async def review_moderation_queue_item(
    item_id: UUID = Path(..., description="Moderation queue item UUID"),
    payload: ModeratorQueueReviewRequest = Body(
        ..., examples=[{"action": "approved"}, {"action": "deleted"}]
    ),
    current_user: User = Depends(require_role_dependency(RoleName.MODERATOR)),
    moderator_service: ModeratorService = Depends(get_moderator_service),
) -> ModeratorQueueReviewResponse:
    """
    Review moderation queue item.

    Args:
        item_id: Item id.
        payload: Payload.
        current_user: Current user.
        moderator_service: Moderator service.

    Returns:
        ModeratorQueueReviewResponse: Result of the operation.

    Example:
        >>> await review_moderation_queue_item(...)
    """
    return await moderator_service.review_queue_item(
        item_id=item_id, payload=payload, current_user=current_user
    )


@router.get(
    "/stats",
    response_model=ModeratorStatsResponse,
    responses=ERROR_RESPONSES,
    summary="Get Moderator Stats",
    description="Returns pending/completed counts and moderator activity metrics.",
)
async def get_moderator_stats(
    current_user: User = Depends(require_role_dependency(RoleName.MODERATOR)),
    moderator_service: ModeratorService = Depends(get_moderator_service),
) -> ModeratorStatsResponse:
    """
    Get moderator stats.

    Args:
        current_user: Current user.
        moderator_service: Moderator service.

    Returns:
        ModeratorStatsResponse: Result of the operation.

    Example:
        >>> await get_moderator_stats(...)
    """
    return await moderator_service.get_stats(current_user=current_user)
