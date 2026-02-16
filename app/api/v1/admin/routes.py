"""
HTTP route handlers for the admin API module.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Body, Depends, Path, Query, Response, status

from app.core.dependencies import get_admin_service, require_role_dependency
from app.models.user import User
from app.schemas.admin import (
    AdminUserListResponse,
    RoleAssignmentRequest,
    UserRoleAssignmentResponse,
)
from app.schemas.common import ErrorResponse
from app.services.admin_service import AdminService
from app.services.authorization_service import RoleName

router = APIRouter()

ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Bad request"},
    401: {"model": ErrorResponse, "description": "Authentication required"},
    403: {"model": ErrorResponse, "description": "Admin role required"},
    404: {"model": ErrorResponse, "description": "Resource not found"},
    422: {"model": ErrorResponse, "description": "Validation error"},
}


@router.post(
    "/users/{user_id}/roles",
    response_model=UserRoleAssignmentResponse,
    responses=ERROR_RESPONSES,
    summary="Assign Role To User",
    description="Assigns a role to a user. Only admins can manage roles.",
)
async def assign_role_to_user(
    user_id: UUID = Path(..., description="Target user UUID"),
    payload: RoleAssignmentRequest = Body(
        ...,
        examples=[
            {"role_name": "moderator"},
            {"role_id": "11111111-1111-1111-1111-111111111111"},
        ],
    ),
    current_user: User = Depends(require_role_dependency(RoleName.ADMIN)),
    admin_service: AdminService = Depends(get_admin_service),
) -> UserRoleAssignmentResponse:
    """
    Assign role to user.

    Args:
        user_id: User id.
        payload: Payload.
        current_user: Current user.
        admin_service: Admin service.

    Returns:
        UserRoleAssignmentResponse: Result of the operation.

    Example:
        >>> await assign_role_to_user(...)
    """
    return await admin_service.assign_role_to_user(
        user_id=user_id, payload=payload, current_user=current_user
    )


@router.delete(
    "/users/{user_id}/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERROR_RESPONSES,
    summary="Remove Role From User",
    description="Removes a role assignment from a user. Only admins can manage roles.",
)
async def remove_role_from_user(
    user_id: UUID = Path(..., description="Target user UUID"),
    role_id: UUID = Path(..., description="Role UUID"),
    current_user: User = Depends(require_role_dependency(RoleName.ADMIN)),
    admin_service: AdminService = Depends(get_admin_service),
) -> Response:
    """
    Remove role from user.

    Args:
        user_id: User id.
        role_id: Role id.
        current_user: Current user.
        admin_service: Admin service.

    Returns:
        Response: Result of the operation.

    Example:
        >>> await remove_role_from_user(...)
    """
    await admin_service.remove_role_from_user(
        user_id=user_id, role_id=role_id, current_user=current_user
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/users",
    response_model=AdminUserListResponse,
    responses=ERROR_RESPONSES,
    summary="List Users With Roles",
    description="Lists all users with assigned roles, with pagination and filters.",
)
async def list_users(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    size: int = Query(20, ge=1, le=100, description="Items per page"),
    email: str | None = Query(default=None, max_length=255),
    name: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None, max_length=50),
    is_active: bool | None = Query(default=None),
    current_user: User = Depends(require_role_dependency(RoleName.ADMIN)),
    admin_service: AdminService = Depends(get_admin_service),
) -> AdminUserListResponse:
    """
    List users.

    Args:
        page: Page.
        size: Size.
        email: Email.
        name: Name.
        role: Role.
        is_active: Is active.
        current_user: Current user.
        admin_service: Admin service.

    Returns:
        AdminUserListResponse: Result of the operation.

    Example:
        >>> await list_users(...)
    """
    return await admin_service.list_users(
        page=page,
        size=size,
        email=email,
        name=name,
        role=role,
        is_active=is_active,
    )
