"""
HTTP route handlers for the threads API module.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Query, Response, status

from app.core.dependencies import (
    get_current_user,
    get_optional_current_user,
    get_thread_service,
)
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.thread import (
    ThreadCreate,
    ThreadDetailResponse,
    ThreadLikeActionResponse,
    ThreadLikeUsersPageResponse,
    ThreadListResponse,
    ThreadSortBy,
    ThreadUpdateRequest,
)
from app.services.thread_service import ThreadService

router = APIRouter()

ERROR_RESPONSES = {
    400: {
        "model": ErrorResponse,
        "description": "Bad request",
    },
    401: {
        "model": ErrorResponse,
        "description": "Authentication required",
    },
    403: {
        "model": ErrorResponse,
        "description": "Permission denied",
    },
    404: {
        "model": ErrorResponse,
        "description": "Thread not found",
    },
    422: {
        "model": ErrorResponse,
        "description": "Validation error",
    },
}


@router.post(
    "",
    response_model=ThreadDetailResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
    summary="Create Thread",
    description="Creates a thread with validated title/description and parsed tags.",
)
async def create_thread(
    payload: ThreadCreate = Body(
        ...,
        examples=[
            {
                "title": "How to implement RBAC in FastAPI?",
                "description": (
                    "I want role hierarchy and resource ownership checks "
                    "with decorators."
                ),
                "tags": ["fastapi", "security", "rbac"],
            }
        ],
    ),
    current_user: User = Depends(get_current_user),
    thread_service: ThreadService = Depends(get_thread_service),
) -> ThreadDetailResponse:
    """
    Create thread.

    Args:
        payload: Payload.
        current_user: Current user.
        thread_service: Thread service.

    Returns:
        ThreadDetailResponse: Result of the operation.

    Example:
        >>> await create_thread(...)
    """
    return await thread_service.create_thread(
        current_user=current_user, payload=payload
    )


@router.get(
    "",
    response_model=ThreadListResponse,
    responses=ERROR_RESPONSES,
    summary="List Threads",
    description=(
        "Returns paginated thread list with author and like count. "
        "Supports sorting and tag filtering."
    ),
)
async def list_threads(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    size: int = Query(20, ge=1, le=100, description="Items per page"),
    sort_by: ThreadSortBy = Query(
        ThreadSortBy.CREATED_AT, description="Sort by created time or like count"
    ),
    tags: list[str] | None = Query(
        default=None,
        description="Tag filters. Use repeated params or comma-separated values.",
        examples=["fastapi,python"],
    ),
    thread_service: ThreadService = Depends(get_thread_service),
) -> ThreadListResponse:
    """
    List threads.

    Args:
        page: Page.
        size: Size.
        sort_by: Sort by.
        tags: Tags.
        thread_service: Thread service.

    Returns:
        ThreadListResponse: Result of the operation.

    Example:
        >>> await list_threads(...)
    """
    return await thread_service.list_threads(
        page=page, size=size, sort_by=sort_by, tags=tags
    )


@router.get(
    "/{thread_id}",
    response_model=ThreadDetailResponse,
    responses=ERROR_RESPONSES,
    summary="Get Thread Detail",
    description="Returns thread details with nested comments and like status for the current user.",
)
async def get_thread_detail(
    thread_id: UUID = Path(..., description="Thread UUID"),
    current_user: User | None = Depends(get_optional_current_user),
    thread_service: ThreadService = Depends(get_thread_service),
) -> ThreadDetailResponse:
    """
    Get thread detail.

    Args:
        thread_id: Thread id.
        current_user: Current user.
        thread_service: Thread service.

    Returns:
        ThreadDetailResponse: Result of the operation.

    Example:
        >>> await get_thread_detail(...)
    """
    return await thread_service.get_thread_detail(
        thread_id=thread_id, current_user=current_user
    )


@router.put(
    "/{thread_id}",
    response_model=ThreadDetailResponse,
    responses=ERROR_RESPONSES,
    summary="Update Thread",
    description=(
        "Updates allowed fields (`title`, `description`, `tags`) "
        "for owner or moderator/admin."
    ),
)
async def update_thread(
    thread_id: UUID = Path(..., description="Thread UUID"),
    payload: ThreadUpdateRequest = Body(
        ...,
        examples=[
            {
                "title": "Updated Thread Title",
                "description": "Updated description with clearer requirements.",
                "tags": ["architecture", "validation"],
            }
        ],
    ),
    current_user: User = Depends(get_current_user),
    thread_service: ThreadService = Depends(get_thread_service),
) -> ThreadDetailResponse:
    """
    Update thread.

    Args:
        thread_id: Thread id.
        payload: Payload.
        current_user: Current user.
        thread_service: Thread service.

    Returns:
        ThreadDetailResponse: Result of the operation.

    Example:
        >>> await update_thread(...)
    """
    return await thread_service.update_thread(
        thread_id=thread_id, current_user=current_user, payload=payload
    )


@router.delete(
    "/{thread_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERROR_RESPONSES,
    summary="Delete Thread",
    description="Soft-deletes a thread. Requires owner or moderator/admin permissions.",
)
async def delete_thread(
    thread_id: UUID = Path(..., description="Thread UUID"),
    current_user: User = Depends(get_current_user),
    thread_service: ThreadService = Depends(get_thread_service),
) -> Response:
    """
    Delete thread.

    Args:
        thread_id: Thread id.
        current_user: Current user.
        thread_service: Thread service.

    Returns:
        Response: Result of the operation.

    Example:
        >>> await delete_thread(...)
    """
    await thread_service.soft_delete_thread(
        thread_id=thread_id, current_user=current_user
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{thread_id}/like",
    response_model=ThreadLikeActionResponse,
    responses=ERROR_RESPONSES,
    summary="Like Thread",
    description="Idempotently likes a thread and returns updated like count.",
)
async def like_thread(
    thread_id: UUID = Path(..., description="Thread UUID"),
    current_user: User = Depends(get_current_user),
    thread_service: ThreadService = Depends(get_thread_service),
) -> ThreadLikeActionResponse:
    """
    Like thread.

    Args:
        thread_id: Thread id.
        current_user: Current user.
        thread_service: Thread service.

    Returns:
        ThreadLikeActionResponse: Result of the operation.

    Example:
        >>> await like_thread(...)
    """
    return await thread_service.like_thread(
        thread_id=thread_id, current_user=current_user
    )


@router.delete(
    "/{thread_id}/like",
    response_model=ThreadLikeActionResponse,
    responses=ERROR_RESPONSES,
    summary="Unlike Thread",
    description="Idempotently removes like from a thread and returns updated like count.",
)
async def unlike_thread(
    thread_id: UUID = Path(..., description="Thread UUID"),
    current_user: User = Depends(get_current_user),
    thread_service: ThreadService = Depends(get_thread_service),
) -> ThreadLikeActionResponse:
    """
    Unlike thread.

    Args:
        thread_id: Thread id.
        current_user: Current user.
        thread_service: Thread service.

    Returns:
        ThreadLikeActionResponse: Result of the operation.

    Example:
        >>> await unlike_thread(...)
    """
    return await thread_service.unlike_thread(
        thread_id=thread_id, current_user=current_user
    )


@router.get(
    "/{thread_id}/likes",
    response_model=ThreadLikeUsersPageResponse,
    responses=ERROR_RESPONSES,
    summary="List Thread Likes",
    description="Returns paginated users who liked the thread.",
)
async def list_thread_likes(
    thread_id: UUID = Path(..., description="Thread UUID"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    thread_service: ThreadService = Depends(get_thread_service),
) -> ThreadLikeUsersPageResponse:
    """
    List thread likes.

    Args:
        thread_id: Thread id.
        page: Page.
        size: Size.
        thread_service: Thread service.

    Returns:
        ThreadLikeUsersPageResponse: Result of the operation.

    Example:
        >>> await list_thread_likes(...)
    """
    return await thread_service.get_thread_likes(
        thread_id=thread_id, page=page, size=size
    )
