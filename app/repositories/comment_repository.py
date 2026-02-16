"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.comment import Comment
from app.models.like import Like
from app.models.user import User
from app.repositories.base import BaseRepository, RepositoryError


class CommentRepository(BaseRepository[Comment]):
    """
    CommentRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(db, Comment)

    async def list_for_thread(self, thread_id: UUID) -> list[Comment]:
        """
        List comments for thread.

        Args:
            thread_id: Thread id.

        Returns:
            list[Comment]: Result of the operation.

        Example:
            >>> await list_for_thread(...)
        """
        self.logger.info("Fetching comments for thread")
        try:
            stmt = (
                select(Comment)
                .where(Comment.thread_id == thread_id, Comment.is_deleted.is_(False))
                .options(selectinload(Comment.author))
                .order_by(Comment.created_at.asc())
            )
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch comments for thread")
            raise RepositoryError("Failed to fetch comments for thread") from exc

    async def update_content(self, comment_id: UUID, content: str) -> Comment | None:
        """
        Update comment content.

        Args:
            comment_id: Comment id.
            content: Content.

        Returns:
            Comment | None: Result of the operation.

        Example:
            >>> await update_content(...)
        """
        with self.transaction("update comment content"):
            comment = await self.get_by_id(comment_id)
            if comment is None:
                return None
            comment.content = content
            self.db.flush()
            self.db.refresh(comment)
            return comment

    async def create_nested(
        self,
        *,
        thread_id: UUID,
        author_id: UUID,
        content: str,
        parent_comment_id: UUID | None = None,
    ) -> Comment:
        """
        Create nested.

        Args:
            thread_id: Thread id.
            author_id: Author id.
            content: Content.
            parent_comment_id: Parent comment id.

        Returns:
            Comment: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await create_nested(...)
        """
        with self.transaction("create nested comment"):
            depth = 0
            if parent_comment_id is not None:
                parent = await self.get_by_id(parent_comment_id)
                if parent is None:
                    raise RepositoryError("Parent comment not found")
                if parent.thread_id != thread_id:
                    raise RepositoryError("Parent comment thread mismatch")
                depth = parent.depth + 1

            comment = Comment(
                thread_id=thread_id,
                author_id=author_id,
                content=content,
                parent_comment_id=parent_comment_id,
                depth=depth,
            )
            self.db.add(comment)
            self.db.flush()
            self.db.refresh(comment)
            return comment

    async def get_thread_tree(
        self, thread_id: UUID, *, include_deleted: bool = False
    ) -> list[Comment]:
        """
        Get thread tree.

        Args:
            thread_id: Thread id.
            include_deleted: Include deleted.

        Returns:
            list[Comment]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_thread_tree(...)
        """
        self.logger.info("Fetching thread comment tree")
        try:
            stmt = (
                select(Comment)
                .where(Comment.thread_id == thread_id)
                .options(selectinload(Comment.author), selectinload(Comment.replies))
                .order_by(Comment.created_at.asc())
            )
            if not include_deleted:
                stmt = stmt.where(Comment.is_deleted.is_(False))
            comments = list(self.db.scalars(stmt).all())

            comments_by_id = {comment.id: comment for comment in comments}
            roots: list[Comment] = []
            for comment in comments:
                if (
                    comment.parent_comment_id
                    and comment.parent_comment_id in comments_by_id
                ):
                    continue
                roots.append(comment)
            return roots
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch thread comment tree")
            raise RepositoryError("Failed to fetch comment tree") from exc

    async def soft_delete(self, comment_id: UUID) -> bool:
        """
        Soft delete.

        Args:
            comment_id: Comment id.

        Returns:
            bool: Result of the operation.

        Example:
            >>> await soft_delete(...)
        """
        with self.transaction("soft delete comment"):
            comment = await self.get_by_id(comment_id)
            if comment is None:
                return False
            comment.is_deleted = True
            self.db.flush()
            return True

    async def get_thread_tree_with_like_counts(
        self,
        thread_id: UUID,
        *,
        include_deleted: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Get thread tree with like counts.

        Args:
            thread_id: Thread id.
            include_deleted: Include deleted.

        Returns:
            list[dict[str, Any]]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_thread_tree_with_like_counts(...)
        """
        self.logger.info("Fetching thread comment tree using recursive CTE")
        try:
            base_stmt: Any = select(Comment.id.label("id")).where(
                Comment.thread_id == thread_id,
                Comment.parent_comment_id.is_(None),
            )
            if not include_deleted:
                base_stmt = base_stmt.where(Comment.is_deleted.is_(False))

            comment_tree = base_stmt.cte(name="comment_tree", recursive=True)
            recursive_stmt: Any = (
                select(Comment.id.label("id"))
                .join(
                    comment_tree,
                    Comment.parent_comment_id == comment_tree.c.id,
                )
                .where(Comment.thread_id == thread_id)
            )
            if not include_deleted:
                recursive_stmt = recursive_stmt.where(Comment.is_deleted.is_(False))

            comment_tree = comment_tree.union_all(recursive_stmt)

            like_counts = (
                select(
                    Like.likeable_id.label("comment_id"),
                    func.count(Like.id).label("like_count"),
                )
                .where(Like.likeable_type == "comment")
                .group_by(Like.likeable_id)
                .subquery()
            )

            stmt = (
                select(
                    Comment,
                    User,
                    func.coalesce(like_counts.c.like_count, 0).label("like_count"),
                )
                .join(comment_tree, comment_tree.c.id == Comment.id)
                .join(User, User.id == Comment.author_id)
                .outerjoin(like_counts, like_counts.c.comment_id == Comment.id)
                .order_by(Comment.created_at.asc())
            )

            rows = self.db.execute(stmt).all()
            result: list[dict[str, Any]] = []
            for row in rows:
                comment: Comment = row[0]
                author: User = row[1]
                like_count = int(row[2] or 0)
                result.append(
                    {
                        "id": comment.id,
                        "thread_id": comment.thread_id,
                        "parent_comment_id": comment.parent_comment_id,
                        "author_id": comment.author_id,
                        "content": comment.content,
                        "depth": comment.depth,
                        "created_at": comment.created_at,
                        "updated_at": comment.updated_at,
                        "like_count": like_count,
                        "author": {
                            "id": author.id,
                            "email": author.email,
                            "name": author.name,
                            "avatar_url": author.avatar_url,
                        },
                    }
                )
            return result
        except SQLAlchemyError as exc:
            self.logger.exception(
                "Failed to fetch recursive comment tree with like counts"
            )
            raise RepositoryError("Failed to fetch recursive comment tree") from exc
