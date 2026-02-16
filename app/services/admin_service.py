"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundException
from app.core.logging import get_logger
from app.models.role import Role
from app.models.user import User
from app.repositories.role_repository import RoleRepository
from app.repositories.user_repository import UserRepository
from app.schemas.admin import (
    AdminUserListResponse,
    AdminUserResponse,
    RoleAssignmentRequest,
    RoleInfoResponse,
    UserRoleAssignmentResponse,
)
from app.services.authorization_service import AuthorizationService
from app.utils.helpers import sanitize_text


class AdminService:
    """
    AdminService.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        authorization_service: AuthorizationService,
        db: Session | None = None,
        user_repository: UserRepository | None = None,
        role_repository: RoleRepository | None = None,
    ) -> None:
        self.authorization_service = authorization_service
        if user_repository is not None and role_repository is not None:
            self.user_repository = user_repository
            self.role_repository = role_repository
        elif db is not None:
            self.user_repository = UserRepository(db)
            self.role_repository = RoleRepository(db)
        else:
            raise ValueError(
                "Provide either `db` or both `user_repository` and `role_repository`"
            )
        self.logger = get_logger(__name__)

    async def assign_role_to_user(
        self,
        *,
        user_id: UUID,
        payload: RoleAssignmentRequest,
        current_user: User,
    ) -> UserRoleAssignmentResponse:
        """
        Assign role to user.

        Args:
            user_id: User id.
            payload: Payload.
            current_user: Current user.

        Returns:
            UserRoleAssignmentResponse: Result of the operation.

        Example:
            >>> await assign_role_to_user(...)
        """
        target_user = await self._get_user_or_404(
            user_id, message="Target user not found"
        )
        self.authorization_service.ensure_can_manage_target_roles(
            current_user, target_user
        )

        role = await self._resolve_role(payload)
        assignment = await self.role_repository.assign_role(
            user_id=target_user.id,
            role_name=role.name,
            assigned_by=current_user.id,
        )
        self.logger.info(
            "User role assigned",
            extra={
                "event": "admin.roles.assign.success",
                "target_user_id": str(target_user.id),
                "role_id": str(role.id),
                "role_name": role.name,
                "assigned_by": str(current_user.id),
            },
        )
        return UserRoleAssignmentResponse(
            user_id=str(assignment.user_id),
            role=RoleInfoResponse(
                id=str(role.id), name=role.name, description=role.description
            ),
            assigned_at=assignment.assigned_at,
            assigned_by=str(assignment.assigned_by) if assignment.assigned_by else None,
        )

    async def remove_role_from_user(
        self, *, user_id: UUID, role_id: UUID, current_user: User
    ) -> None:
        """
        Remove role from user.

        Args:
            user_id: User id.
            role_id: Role id.
            current_user: Current user.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await remove_role_from_user(...)
        """
        target_user = await self._get_user_or_404(
            user_id, message="Target user not found"
        )
        self.authorization_service.ensure_can_manage_target_roles(
            current_user, target_user
        )

        role = await self.role_repository.get_by_id(role_id)
        if role is None:
            raise NotFoundException(message="Role not found")

        removed = await self.role_repository.unassign_role(
            user_id=user_id, role_id=role_id
        )
        if not removed:
            raise NotFoundException(message="Role assignment not found")

        self.logger.info(
            "User role removed",
            extra={
                "event": "admin.roles.remove.success",
                "target_user_id": str(target_user.id),
                "role_id": str(role_id),
                "role_name": role.name,
                "removed_by": str(current_user.id),
            },
        )

    async def list_users(
        self,
        *,
        page: int,
        size: int,
        email: str | None = None,
        name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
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

        Returns:
            AdminUserListResponse: Result of the operation.

        Example:
            >>> await list_users(...)
        """
        skip = (page - 1) * size
        safe_email = sanitize_text(email)
        safe_name = sanitize_text(name)
        safe_role = sanitize_text(role)
        role_lower = safe_role.lower() if safe_role else None

        rows, total = await self.user_repository.list_users_with_roles(
            skip=skip,
            limit=size,
            email=safe_email,
            name=safe_name,
            role=role_lower,
            is_active=is_active,
        )

        items = [
            AdminUserResponse(
                id=str(user.id),
                email=user.email,
                name=user.name,
                is_active=user.is_active,
                created_at=user.created_at,
                updated_at=user.updated_at,
                roles=sorted(
                    [
                        RoleInfoResponse(
                            id=str(role.id),
                            name=role.name,
                            description=role.description,
                        )
                        for role in user.roles
                    ],
                    key=lambda value: value.name,
                ),
            )
            for user in rows
        ]

        self.logger.info(
            "Admin user list fetched",
            extra={
                "event": "admin.users.list.success",
                "page": page,
                "size": size,
                "total": total,
                "email_filter": safe_email,
                "name_filter": safe_name,
                "role_filter": role_lower,
                "is_active_filter": is_active,
            },
        )
        return AdminUserListResponse(items=items, page=page, size=size, total=total)

    async def _resolve_role(self, payload: RoleAssignmentRequest) -> Role:
        if payload.role_id is not None:
            role = await self.role_repository.get_by_id(payload.role_id)
        else:
            role = await self.role_repository.get_by_name(
                (payload.role_name or "").lower()
            )
        if role is None:
            raise NotFoundException(message="Role not found")
        return role

    async def _get_user_or_404(self, user_id: UUID, *, message: str) -> User:
        user = await self.user_repository.get_by_id(user_id)
        if user is None:
            raise NotFoundException(message=message)
        return user
