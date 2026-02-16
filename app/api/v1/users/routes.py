"""
HTTP route handlers for the users API module.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query, status

from app.core.dependencies import get_current_user, get_db, get_user_service
from app.core.security import hash_password, verify_password
from app.models.thread import Thread
from app.models.user import User
from app.schemas.auth import ChangePasswordRequest, MessageResponse
from app.schemas.common import ErrorResponse
from app.schemas.thread import ThreadAuthorResponse, ThreadRead
from app.schemas.user import (
    MentionUserResponse,
    PublicUserProfileResponse,
    UserProfileResponse,
    UserProfileUpdateRequest,
    UserThreadsResponse,
)
from app.repositories.user_repository import UserRepository
from app.services.user_service import UserService
from sqlalchemy.orm import Session

router = APIRouter()

ERROR_RESPONSES = {
    400: {
        "model": ErrorResponse,
        "description": "Bad request",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "bad_request",
                        "message": "At least one profile field is required",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                    }
                }
            }
        },
    },
    401: {
        "model": ErrorResponse,
        "description": "Unauthorized",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "authentication_error",
                        "message": "Authentication failed",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                    }
                }
            }
        },
    },
    404: {
        "model": ErrorResponse,
        "description": "User not found",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "not_found",
                        "message": "User profile not found",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                    }
                }
            }
        },
    },
    422: {
        "model": ErrorResponse,
        "description": "Validation error",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "validation_error",
                        "message": "Validation error",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                        "details": [
                            {"loc": ["body", "avatar_url"], "msg": "Invalid avatar URL"}
                        ],
                    }
                }
            }
        },
    },
}


def _map_user_to_profile(user: User) -> UserProfileResponse:
    role_names = [r.name for r in user.roles] if user.roles else []
    return UserProfileResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        avatar_url=user.avatar_url,
        bio=user.bio,
        is_active=user.is_active,
        roles=role_names,
    )


@router.get(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    responses=ERROR_RESPONSES,
    summary="Get Current User Profile",
    description="Returns the authenticated user's profile.",
)
async def get_me(
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> UserProfileResponse:
    """
    Get me.

    Args:
        current_user: Current user.
        user_service: User service.

    Returns:
        UserProfileResponse: Result of the operation.

    Example:
        >>> await get_me(...)
    """
    user = await user_service.get_me(current_user.id)
    return _map_user_to_profile(user)


@router.put(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    responses=ERROR_RESPONSES,
    summary="Update Current User Profile",
    description=(
        "Updates the authenticated user's profile. "
        "Avatar URL must be a valid http(s) URL."
    ),
)
async def update_me(
    payload: UserProfileUpdateRequest = Body(
        ...,
        examples=[
            {
                "name": "Sagar Vashist",
                "bio": "Building a scalable discussion platform.",
                "avatar_url": "https://cdn.example.com/avatars/sagar.png",
            }
        ],
    ),
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> UserProfileResponse:
    """
    Update me.

    Args:
        payload: Payload.
        current_user: Current user.
        user_service: User service.

    Returns:
        UserProfileResponse: Result of the operation.

    Example:
        >>> await update_me(...)
    """
    updated = await user_service.update_me(
        current_user.id,
        name=payload.name,
        avatar_url=payload.avatar_url,
        bio=payload.bio,
    )
    return _map_user_to_profile(updated)


@router.get(
    "/search",
    response_model=list[MentionUserResponse],
    status_code=status.HTTP_200_OK,
    summary="Search Users for @mention",
    description="Search active users by name for @mention autocomplete. Requires authentication.",
)
async def search_users(
    q: str = Query(..., min_length=1, max_length=50, description="Name search query"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MentionUserResponse]:
    repo = UserRepository(db)
    users = await repo.search_by_name(q, limit=10)
    return [
        MentionUserResponse(id=str(u.id), name=u.name, avatar_url=u.avatar_url)
        for u in users
        if u.name
    ]


def _to_thread_read(thread: Thread, like_count: int) -> ThreadRead:
    author = ThreadAuthorResponse(
        id=str(thread.author.id),
        email=thread.author.email,
        name=thread.author.name,
        avatar_url=thread.author.avatar_url,
    )
    return ThreadRead(
        id=str(thread.id),
        title=thread.title,
        description=thread.description,
        author=author,
        tags=sorted([tag.tag_name for tag in thread.tags]),
        created_at=thread.created_at,
        updated_at=thread.updated_at,
        like_count=like_count,
    )


@router.put(
    "/me/password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    responses=ERROR_RESPONSES,
    summary="Change Password",
    description="Change the authenticated user's password. Requires the current password.",
)
async def change_password(
    payload: ChangePasswordRequest = Body(...),
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
) -> MessageResponse:
    if not await verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "bad_request", "message": "Current password is incorrect"}},
        )
    updated = await user_service.user_repository.update_password_hash(
        current_user.id, await hash_password(payload.new_password)
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "User profile not found"}},
        )
    return MessageResponse(message="Password changed successfully")


@router.get(
    "/{user_id}",
    response_model=PublicUserProfileResponse,
    status_code=status.HTTP_200_OK,
    responses=ERROR_RESPONSES,
    summary="Get Public User Profile",
    description="Returns a user's public profile. Does not require authentication.",
)
async def get_user_profile(
    user_id: UUID = Path(..., description="User UUID"),
    user_service: UserService = Depends(get_user_service),
) -> PublicUserProfileResponse:
    """
    Get user profile.

    Args:
        user_id: User id.
        user_service: User service.

    Returns:
        PublicUserProfileResponse: Result of the operation.

    Example:
        >>> await get_user_profile(...)
    """
    user = await user_service.get_public_user(user_id)
    return PublicUserProfileResponse(
        id=str(user.id),
        name=user.name,
        avatar_url=user.avatar_url,
        bio=user.bio,
    )


@router.get(
    "/{user_id}/threads",
    response_model=UserThreadsResponse,
    status_code=status.HTTP_200_OK,
    responses=ERROR_RESPONSES,
    summary="Get User's Threads",
    description="Returns paginated threads authored by the specified user.",
)
async def get_user_threads(
    user_id: UUID = Path(..., description="User UUID"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user_service: UserService = Depends(get_user_service),
) -> UserThreadsResponse:
    """
    Get user threads.

    Args:
        user_id: User id.
        page: Page number.
        size: Page size.
        user_service: User service.

    Returns:
        UserThreadsResponse: Result of the operation.

    Example:
        >>> await get_user_threads(...)
    """
    threads, like_count_map, total = await user_service.get_user_threads(
        user_id, page=page, size=size
    )
    items = [_to_thread_read(t, like_count_map.get(t.id, 0)) for t in threads]
    return UserThreadsResponse(items=items, page=page, size=size, total=total)


