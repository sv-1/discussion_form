"""
HTTP route handlers for the comments API module.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Response, status

from app.core.dependencies import get_comment_service, get_current_user
from app.models.user import User
from app.schemas.comment import (
    CommentCreateRequest,
    CommentLikeActionResponse,
    CommentResponse,
    CommentTreeResponse,
    CommentUpdateRequest,
)
from app.schemas.common import ErrorResponse
from app.services.comment_service import CommentService

router = APIRouter()

ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Bad request"},
    401: {"model": ErrorResponse, "description": "Authentication required"},
    403: {"model": ErrorResponse, "description": "Permission denied"},
    404: {"model": ErrorResponse, "description": "Resource not found"},
    422: {"model": ErrorResponse, "description": "Validation error"},
}


@router.post(
    "/threads/{thread_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
    summary="Create Nested Comment",
    description=(
        "Creates a comment on a thread. Supports nested replies with `parent_comment_id` and "
        "enforces maximum nesting depth."
    ),
)
async def create_comment(
    thread_id: UUID = Path(..., description="Thread UUID"),
    payload: CommentCreateRequest = Body(
        ...,
        examples=[
            {"content": "Top level comment"},
            {
                "content": "Reply to another comment",
                "parent_comment_id": "11111111-1111-1111-1111-111111111111",
            },
        ],
    ),
    current_user: User = Depends(get_current_user),
    comment_service: CommentService = Depends(get_comment_service),
) -> CommentResponse:
    """
    Create comment.

    Args:
        thread_id: Thread id.
        payload: Payload.
        current_user: Current user.
        comment_service: Comment service.

    Returns:
        CommentResponse: Result of the operation.

    Example:
        >>> await create_comment(...)
    """
    return await comment_service.create_comment(
        thread_id=thread_id, current_user=current_user, payload=payload
    )


@router.get(
    "/threads/{thread_id}/comments",
    response_model=CommentTreeResponse,
    responses=ERROR_RESPONSES,
    summary="Get Thread Comments Tree",
    description=(
        "Returns nested comment tree for a thread using a recursive CTE query "
        "and includes like counts."
    ),
)
async def get_thread_comments(
    thread_id: UUID = Path(..., description="Thread UUID"),
    comment_service: CommentService = Depends(get_comment_service),
) -> CommentTreeResponse:
    """
    Get thread comments.

    Args:
        thread_id: Thread id.
        comment_service: Comment service.

    Returns:
        CommentTreeResponse: Result of the operation.

    Example:
        >>> await get_thread_comments(...)
    """
    return await comment_service.get_thread_comments(thread_id=thread_id)


@router.put(
    "/comments/{comment_id}",
    response_model=CommentResponse,
    responses=ERROR_RESPONSES,
    summary="Update Comment",
    description="Updates a comment body. Requires owner/moderator/admin permissions.",
)
async def update_comment(
    comment_id: UUID = Path(..., description="Comment UUID"),
    payload: CommentUpdateRequest = Body(
        ..., examples=[{"content": "Updated comment text"}]
    ),
    current_user: User = Depends(get_current_user),
    comment_service: CommentService = Depends(get_comment_service),
) -> CommentResponse:
    """
    Update comment.

    Args:
        comment_id: Comment id.
        payload: Payload.
        current_user: Current user.
        comment_service: Comment service.

    Returns:
        CommentResponse: Result of the operation.

    Example:
        >>> await update_comment(...)
    """
    return await comment_service.update_comment(
        comment_id=comment_id, current_user=current_user, payload=payload
    )


@router.delete(
    "/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERROR_RESPONSES,
    summary="Delete Comment",
    description="Soft-deletes a comment. Requires owner/moderator/admin permissions.",
)
async def delete_comment(
    comment_id: UUID = Path(..., description="Comment UUID"),
    current_user: User = Depends(get_current_user),
    comment_service: CommentService = Depends(get_comment_service),
) -> Response:
    """
    Delete comment.

    Args:
        comment_id: Comment id.
        current_user: Current user.
        comment_service: Comment service.

    Returns:
        Response: Result of the operation.

    Example:
        >>> await delete_comment(...)
    """
    await comment_service.delete_comment(
        comment_id=comment_id, current_user=current_user
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/comments/{comment_id}/like",
    response_model=CommentLikeActionResponse,
    responses=ERROR_RESPONSES,
    summary="Like Comment",
    description="Idempotently likes a comment and returns updated like count.",
)
async def like_comment(
    comment_id: UUID = Path(..., description="Comment UUID"),
    current_user: User = Depends(get_current_user),
    comment_service: CommentService = Depends(get_comment_service),
) -> CommentLikeActionResponse:
    """
    Like comment.

    Args:
        comment_id: Comment id.
        current_user: Current user.
        comment_service: Comment service.

    Returns:
        CommentLikeActionResponse: Result of the operation.

    Example:
        >>> await like_comment(...)
    """
    return await comment_service.like_comment(
        comment_id=comment_id, current_user=current_user
    )


@router.delete(
    "/comments/{comment_id}/like",
    response_model=CommentLikeActionResponse,
    responses=ERROR_RESPONSES,
    summary="Unlike Comment",
    description="Idempotently removes a like from a comment and returns updated like count.",
)
async def unlike_comment(
    comment_id: UUID = Path(..., description="Comment UUID"),
    current_user: User = Depends(get_current_user),
    comment_service: CommentService = Depends(get_comment_service),
) -> CommentLikeActionResponse:
    """
    Unlike comment.

    Args:
        comment_id: Comment id.
        current_user: Current user.
        comment_service: Comment service.

    Returns:
        CommentLikeActionResponse: Result of the operation.

    Example:
        >>> await unlike_comment(...)
    """
    return await comment_service.unlike_comment(
        comment_id=comment_id, current_user=current_user
    )
