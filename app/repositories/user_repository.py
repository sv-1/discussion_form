"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.role import Role
from app.models.user import User
from app.models.user_role import UserRole
from app.repositories.base import BaseRepository, RepositoryError


class UserRepository(BaseRepository[User]):
    """
    UserRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(db, User)

    async def find_by_email(self, email: str) -> User | None:
        """
        Find by email.

        Args:
            email: Email.

        Returns:
            User | None: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await find_by_email(...)
        """
        self.logger.info("Finding user by email")
        try:
            stmt = select(User).where(func.lower(User.email) == email.lower())
            return self.db.scalar(stmt)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to find user by email")
            raise RepositoryError("Failed to find user by email") from exc

    async def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        name: str | None = None,
        avatar_url: str | None = None,
        bio: str | None = None,
        is_active: bool = True,
    ) -> User:
        """
        Create user.

        Args:
            email: Email.
            password_hash: Password hash.
            name: Name.
            avatar_url: Avatar url.
            bio: Bio.
            is_active: Is active.

        Returns:
            User: Result of the operation.

        Example:
            >>> await create_user(...)
        """
        return await self.create(
            {
                "email": email,
                "password_hash": password_hash,
                "name": name,
                "avatar_url": avatar_url,
                "bio": bio,
                "is_active": is_active,
            }
        )

    async def update_profile(
        self,
        user_id: UUID,
        *,
        name: str | None = None,
        avatar_url: str | None = None,
        bio: str | None = None,
    ) -> User | None:
        """
        Update profile.

        Args:
            user_id: User id.
            name: Name.
            avatar_url: Avatar url.
            bio: Bio.

        Returns:
            User | None: Result of the operation.

        Example:
            >>> await update_profile(...)
        """
        payload = {"name": name, "avatar_url": avatar_url, "bio": bio}
        # Keep null assignment possible; filter only keys explicitly set.
        filtered_payload = {k: v for k, v in payload.items() if v is not None}
        if not filtered_payload:
            return await self.get_by_id(user_id)
        return await self.update(user_id, filtered_payload)

    async def update_password_hash(
        self, user_id: UUID, password_hash: str
    ) -> User | None:
        """
        Update password hash.

        Args:
            user_id: User id.
            password_hash: Password hash.

        Returns:
            User | None: Result of the operation.

        Example:
            >>> await update_password_hash(...)
        """
        return await self.update(user_id, {"password_hash": password_hash})

    async def get_public_user_by_id(self, user_id: UUID) -> User | None:
        """
        Get active user by ID for public profile display.

        Args:
            user_id: User id.

        Returns:
            User | None: Active user or None if not found / inactive.

        Example:
            >>> await get_public_user_by_id(...)
        """
        self.logger.info("Fetching public user by id")
        try:
            stmt = select(User).where(User.id == user_id, User.is_active.is_(True))
            return self.db.scalar(stmt)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch public user by id")
            raise RepositoryError("Failed to fetch public user by id") from exc

    async def get_users_by_role(self, role_name: str) -> list[User]:
        """
        Get all active users with a specific role.

        Args:
            role_name: Role name (e.g. 'moderator', 'admin').

        Returns:
            list[User]: Active users with that role.

        Example:
            >>> await get_users_by_role(...)
        """
        self.logger.info("Fetching users by role")
        try:
            stmt = (
                select(User)
                .join(UserRole, UserRole.user_id == User.id)
                .join(Role, Role.id == UserRole.role_id)
                .where(
                    func.lower(Role.name) == role_name.lower(),
                    User.is_active.is_(True),
                )
                .distinct()
            )
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch users by role")
            raise RepositoryError("Failed to fetch users by role") from exc

    async def search_by_name(self, query: str, limit: int = 10) -> list[User]:
        """Search active users by name (case-insensitive partial match)."""
        self.logger.info("Searching users by name")
        try:
            pattern = f"%{query}%"
            stmt = (
                select(User)
                .where(
                    User.name.isnot(None),
                    User.name.ilike(pattern),
                    User.is_active.is_(True),
                )
                .order_by(User.name)
                .limit(limit)
            )
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to search users by name")
            raise RepositoryError("Failed to search users by name") from exc

    async def find_by_names(self, names: list[str]) -> list[User]:
        """Find active users whose lowercased name matches any in the given list."""
        if not names:
            return []
        self.logger.info("Finding users by names")
        try:
            stmt = (
                select(User)
                .where(
                    func.lower(User.name).in_([n.lower() for n in names]),
                    User.is_active.is_(True),
                )
            )
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to find users by names")
            raise RepositoryError("Failed to find users by names") from exc

    async def list_users_with_roles(
        self,
        *,
        skip: int,
        limit: int,
        email: str | None = None,
        name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[User], int]:
        """
        List users with roles.

        Args:
            skip: Skip.
            limit: Limit.
            email: Email filter.
            name: Name filter.
            role: Role filter.
            is_active: Active filter.

        Returns:
            tuple[list[User], int]: Users and total count.

        Example:
            >>> await list_users_with_roles(...)
        """
        self.logger.info("Listing users with role filters")
        try:
            stmt = select(User).options(selectinload(User.roles))
            total_stmt = select(func.count(func.distinct(User.id))).select_from(User)

            if role:
                role_lower = role.lower()
                stmt = stmt.join(UserRole, UserRole.user_id == User.id).join(
                    Role, Role.id == UserRole.role_id
                )
                total_stmt = total_stmt.join(
                    UserRole, UserRole.user_id == User.id
                ).join(Role, Role.id == UserRole.role_id)
                stmt = stmt.where(func.lower(Role.name) == role_lower)
                total_stmt = total_stmt.where(func.lower(Role.name) == role_lower)

            if email:
                pattern = f"%{email}%"
                stmt = stmt.where(User.email.ilike(pattern))
                total_stmt = total_stmt.where(User.email.ilike(pattern))
            if name:
                pattern = f"%{name}%"
                stmt = stmt.where(User.name.ilike(pattern))
                total_stmt = total_stmt.where(User.name.ilike(pattern))
            if is_active is not None:
                stmt = stmt.where(User.is_active.is_(is_active))
                total_stmt = total_stmt.where(User.is_active.is_(is_active))

            stmt = (
                stmt.distinct()
                .order_by(User.created_at.desc())
                .offset(skip)
                .limit(limit)
            )

            rows = list(self.db.scalars(stmt).all())
            total = int(self.db.scalar(total_stmt) or 0)
            return rows, total
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to list users with roles")
            raise RepositoryError("Failed to list users with roles") from exc
