"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.like import Like
from app.models.user import User
from app.repositories.base import BaseRepository, RepositoryError


class LikeRepository(BaseRepository[Like]):
    """
    LikeRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(db, Like)

    async def get_like(
        self,
        *,
        user_id: UUID,
        likeable_id: UUID,
        likeable_type: str,
    ) -> Like | None:
        """
        Get like.

        Args:
            user_id: User id.
            likeable_id: Likeable id.
            likeable_type: Likeable type.

        Returns:
            Like | None: Result of the operation.

        Example:
            >>> await get_like(...)
        """
        self.logger.info("Fetching like record")
        try:
            stmt = select(Like).where(
                Like.user_id == user_id,
                Like.likeable_id == likeable_id,
                Like.likeable_type == likeable_type,
            )
            return self.db.scalar(stmt)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch like record")
            raise RepositoryError("Failed to fetch like record") from exc

    async def add_like_if_absent(
        self,
        *,
        user_id: UUID,
        likeable_id: UUID,
        likeable_type: str,
    ) -> bool:
        """
        Add like if absent.

        Args:
            user_id: User id.
            likeable_id: Likeable id.
            likeable_type: Likeable type.

        Returns:
            bool: True when new like is created.

        Example:
            >>> await add_like_if_absent(...)
        """
        if likeable_type not in {"thread", "comment"}:
            raise RepositoryError("Invalid likeable_type")

        with self.transaction("add like if absent"):
            existing = await self.get_like(
                user_id=user_id,
                likeable_id=likeable_id,
                likeable_type=likeable_type,
            )
            if existing is not None:
                return False

            self.db.add(
                Like(
                    user_id=user_id,
                    likeable_id=likeable_id,
                    likeable_type=likeable_type,
                )
            )
            self.db.flush()
            return True

    async def remove_like_if_present(
        self,
        *,
        user_id: UUID,
        likeable_id: UUID,
        likeable_type: str,
    ) -> bool:
        """
        Remove like if present.

        Args:
            user_id: User id.
            likeable_id: Likeable id.
            likeable_type: Likeable type.

        Returns:
            bool: True when a like record was removed.

        Example:
            >>> await remove_like_if_present(...)
        """
        if likeable_type not in {"thread", "comment"}:
            raise RepositoryError("Invalid likeable_type")

        with self.transaction("remove like if present"):
            existing = await self.get_like(
                user_id=user_id,
                likeable_id=likeable_id,
                likeable_type=likeable_type,
            )
            if existing is None:
                return False
            self.db.delete(existing)
            self.db.flush()
            return True

    async def toggle_like(
        self,
        *,
        user_id: UUID,
        likeable_id: UUID,
        likeable_type: str,
    ) -> dict[str, int | bool]:
        """
        Toggle like.

        Args:
            user_id: User id.
            likeable_id: Likeable id.
            likeable_type: Likeable type.

        Returns:
            dict[str, int | bool]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await toggle_like(...)
        """
        if likeable_type not in {"thread", "comment"}:
            raise RepositoryError("Invalid likeable_type")

        with self.transaction("toggle like"):
            stmt = select(Like).where(
                Like.user_id == user_id,
                Like.likeable_id == likeable_id,
                Like.likeable_type == likeable_type,
            )
            existing = self.db.scalar(stmt)
            liked: bool
            if existing is not None:
                self.db.delete(existing)
                liked = False
            else:
                self.db.add(
                    Like(
                        user_id=user_id,
                        likeable_id=likeable_id,
                        likeable_type=likeable_type,
                    )
                )
                liked = True

            self.db.flush()
            count = await self.get_like_count(
                likeable_id=likeable_id, likeable_type=likeable_type
            )
            return {"liked": liked, "count": count}

    async def get_like_count(self, *, likeable_id: UUID, likeable_type: str) -> int:
        """
        Get like count.

        Args:
            likeable_id: Likeable id.
            likeable_type: Likeable type.

        Returns:
            int: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_like_count(...)
        """
        self.logger.info("Fetching like count")
        try:
            stmt = select(func.count(Like.id)).where(
                Like.likeable_id == likeable_id,
                Like.likeable_type == likeable_type,
            )
            value = self.db.scalar(stmt)
            return int(value or 0)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch like count")
            raise RepositoryError("Failed to fetch like count") from exc

    async def get_users_who_liked(
        self,
        *,
        likeable_id: UUID,
        likeable_type: str,
        skip: int = 0,
        limit: int = 100,
    ) -> list[User]:
        """
        Get users who liked.

        Args:
            likeable_id: Likeable id.
            likeable_type: Likeable type.
            skip: Skip.
            limit: Limit.

        Returns:
            list[User]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_users_who_liked(...)
        """
        self.logger.info("Fetching users who liked target")
        try:
            stmt = (
                select(User)
                .join(Like, Like.user_id == User.id)
                .where(
                    Like.likeable_id == likeable_id,
                    Like.likeable_type == likeable_type,
                )
                .offset(skip)
                .limit(limit)
            )
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch users who liked target")
            raise RepositoryError("Failed to fetch users who liked") from exc
