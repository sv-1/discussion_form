"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.role import Role
from app.models.user_role import UserRole
from app.repositories.base import BaseRepository, RepositoryError


class RoleRepository(BaseRepository[Role]):
    """
    RoleRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(db, Role)

    async def get_by_name(self, name: str) -> Role | None:
        """
        Get by name.

        Args:
            name: Name.

        Returns:
            Role | None: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_by_name(...)
        """
        self.logger.info("Fetching role by name")
        try:
            stmt = select(Role).where(Role.name == name)
            return self.db.scalar(stmt)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch role by name")
            raise RepositoryError("Failed to fetch role") from exc

    async def assign_role(
        self,
        *,
        user_id: UUID,
        role_name: str,
        assigned_by: UUID | None = None,
    ) -> UserRole:
        """
        Assign role.

        Args:
            user_id: User id.
            role_name: Role name.
            assigned_by: Assigned by.

        Returns:
            UserRole: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await assign_role(...)
        """
        with self.transaction("assign role to user"):
            role = await self.get_by_name(role_name)
            if role is None:
                raise RepositoryError(f"Role not found: {role_name}")

            existing_stmt = select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role_id == role.id,
            )
            existing = self.db.scalar(existing_stmt)
            if existing is not None:
                self.logger.info("Role already assigned; returning existing assignment")
                return existing

            assignment = UserRole(
                user_id=user_id, role_id=role.id, assigned_by=assigned_by
            )
            self.db.add(assignment)
            self.db.flush()
            self.db.refresh(assignment)
            return assignment

    async def unassign_role(self, *, user_id: UUID, role_id: UUID) -> bool:
        """
        Unassign role.

        Args:
            user_id: User id.
            role_id: Role id.

        Returns:
            bool: Result of the operation.

        Example:
            >>> await unassign_role(...)
        """
        with self.transaction("remove role from user"):
            assignment_stmt = select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role_id == role_id,
            )
            assignment = self.db.scalar(assignment_stmt)
            if assignment is None:
                return False
            self.db.delete(assignment)
            return True
