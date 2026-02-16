"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.moderation_queue import ModerationQueue
from app.repositories.base import BaseRepository, RepositoryError

_PENDING_STATUSES = ("pending", "in_review")
_COMPLETED_STATUSES = ("approved", "rejected")


class ModerationQueueRepository(BaseRepository[ModerationQueue]):
    """
    ModerationQueueRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(db, ModerationQueue)

    async def list_queue(
        self,
        *,
        status_filter: str | None,
        skip: int,
        limit: int,
    ) -> tuple[list[ModerationQueue], int]:
        """
        List queue.

        Args:
            status_filter: Status filter.
            skip: Skip.
            limit: Limit.

        Returns:
            tuple[list[ModerationQueue], int]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await list_queue(...)
        """
        self.logger.info("Fetching moderation queue")
        try:
            stmt = select(ModerationQueue)
            if status_filter == "pending":
                stmt = stmt.where(ModerationQueue.status.in_(_PENDING_STATUSES))
            elif status_filter == "completed":
                stmt = stmt.where(ModerationQueue.status.in_(_COMPLETED_STATUSES))

            total_stmt = select(func.count()).select_from(
                stmt.order_by(None).subquery()
            )
            total = int(self.db.scalar(total_stmt) or 0)

            rows_stmt = (
                stmt.order_by(ModerationQueue.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            rows = list(self.db.scalars(rows_stmt).all())
            return rows, total
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch moderation queue")
            raise RepositoryError("Failed to fetch moderation queue") from exc

    async def create_for_thread(self, *, thread_id: UUID) -> ModerationQueue:
        """
        Create a moderation queue entry for a new thread.

        Args:
            thread_id: Thread id.

        Returns:
            ModerationQueue: Result of the operation.

        Example:
            >>> await create_for_thread(...)
        """
        with self.transaction("create moderation queue item for thread"):
            item = ModerationQueue(
                item_type="thread",
                item_id=thread_id,
                action="approve",
                status="pending",
            )
            self.db.add(item)
            self.db.flush()
            self.db.refresh(item)
            return item

    async def review_item(
        self,
        *,
        item_id: UUID,
        moderator_id: UUID,
        reviewed_action: str,
    ) -> ModerationQueue | None:
        """
        Review item.

        Args:
            item_id: Item id.
            moderator_id: Moderator id.
            reviewed_action: Reviewed action.

        Returns:
            ModerationQueue | None: Result of the operation.

        Example:
            >>> await review_item(...)
        """
        with self.transaction("review moderation queue item"):
            item = await self.get_by_id(item_id)
            if item is None:
                return None

            item.action = "approve" if reviewed_action == "approved" else "delete"
            item.status = "approved" if reviewed_action == "approved" else "rejected"
            item.moderator_id = moderator_id
            item.completed_at = datetime.now(timezone.utc)
            self.db.add(item)
            self.db.flush()
            self.db.refresh(item)
            return item

    async def get_stats(self, *, moderator_id: UUID) -> dict[str, object]:
        """
        Get stats.

        Args:
            moderator_id: Moderator id.

        Returns:
            dict[str, object]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_stats(...)
        """
        self.logger.info("Fetching moderation stats")
        try:
            pending_stmt = (
                select(func.count())
                .select_from(ModerationQueue)
                .where(ModerationQueue.status.in_(_PENDING_STATUSES))
            )
            completed_stmt = (
                select(func.count())
                .select_from(ModerationQueue)
                .where(ModerationQueue.status.in_(_COMPLETED_STATUSES))
            )
            reviewed_by_me_stmt = (
                select(func.count())
                .select_from(ModerationQueue)
                .where(
                    ModerationQueue.status.in_(_COMPLETED_STATUSES),
                    ModerationQueue.moderator_id == moderator_id,
                )
            )
            last_reviewed_stmt = select(func.max(ModerationQueue.completed_at)).where(
                ModerationQueue.status.in_(_COMPLETED_STATUSES),
                ModerationQueue.moderator_id == moderator_id,
            )

            return {
                "pending_count": int(self.db.scalar(pending_stmt) or 0),
                "completed_count": int(self.db.scalar(completed_stmt) or 0),
                "reviewed_by_me": int(self.db.scalar(reviewed_by_me_stmt) or 0),
                "last_reviewed_at": self.db.scalar(last_reviewed_stmt),
            }
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch moderation stats")
            raise RepositoryError("Failed to fetch moderation stats") from exc
