"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestException, NotFoundException
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.repositories.thread_repository import ThreadRepository
from app.repositories.user_repository import UserRepository
from app.utils.helpers import sanitize_text


class UserService:
    """
    UserService.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        db: Session | None = None,
        user_repository: UserRepository | None = None,
        thread_repository: ThreadRepository | None = None,
    ) -> None:
        if user_repository is not None:
            self.user_repository = user_repository
            self.thread_repository = thread_repository
            return
        if db is None:
            raise ValueError("Either `db` or `user_repository` must be provided")
        self.user_repository = UserRepository(db)
        self.thread_repository = (
            thread_repository if thread_repository is not None else ThreadRepository(db)
        )

    async def get_me(self, user_id: UUID) -> User:
        """
        Get me.

        Args:
            user_id: User id.

        Returns:
            User: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_me(...)
        """
        user = await self.user_repository.get_by_id(user_id)
        if user is None:
            raise NotFoundException(message="User profile not found")
        return user

    async def update_me(
        self,
        user_id: UUID,
        *,
        name: str | None = None,
        avatar_url: str | None = None,
        bio: str | None = None,
    ) -> User:
        """
        Update me.

        Args:
            user_id: User id.
            name: Name.
            avatar_url: Avatar url.
            bio: Bio.

        Returns:
            User: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await update_me(...)
        """
        sanitized_name = sanitize_text(name)
        sanitized_avatar_url = sanitize_text(avatar_url)
        sanitized_bio = sanitize_text(bio)

        if (
            sanitized_name is None
            and sanitized_avatar_url is None
            and sanitized_bio is None
        ):
            raise BadRequestException(message="At least one profile field is required")

        updated = await self.user_repository.update_profile(
            user_id,
            name=sanitized_name,
            avatar_url=sanitized_avatar_url,
            bio=sanitized_bio,
        )
        if updated is None:
            raise NotFoundException(message="User profile not found")
        return updated

    async def get_public_user(self, user_id: UUID) -> User:
        """
        Get public user profile by ID.

        Args:
            user_id: User id.

        Returns:
            User: Active user.

        Raises:
            NotFoundException: If user not found or inactive.

        Example:
            >>> await get_public_user(...)
        """
        user = await self.user_repository.get_public_user_by_id(user_id)
        if user is None:
            raise NotFoundException(message="User not found")
        return user

    async def get_user_threads(
        self,
        user_id: UUID,
        *,
        page: int,
        size: int,
    ) -> tuple[list, dict, int]:
        """
        Get paginated threads authored by a user.

        Args:
            user_id: User id.
            page: Page number.
            size: Page size.

        Returns:
            tuple[list, dict, int]: Threads, like-count map, total.

        Example:
            >>> await get_user_threads(...)
        """
        await self.get_public_user(user_id)
        skip = (page - 1) * size
        if self.thread_repository is None:
            return [], {}, 0
        return await self.thread_repository.list_by_author(
            author_id=user_id, skip=skip, limit=size
        )

    async def change_password(
        self,
        user_id: UUID,
        *,
        current_password: str,
        current_password_hash: str,
        new_password: str,
    ) -> User:
        if not await verify_password(current_password, current_password_hash):
            raise BadRequestException(message="Current password is incorrect")

        new_hash = await hash_password(new_password)
        updated = await self.user_repository.update_password_hash(user_id, new_hash)
        if updated is None:
            raise NotFoundException(message="User profile not found")
        return updated
