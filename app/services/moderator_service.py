"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestException, NotFoundException
from app.core.logging import get_logger
from app.models.user import User
from app.repositories.moderation_queue_repository import ModerationQueueRepository
from app.repositories.thread_repository import ThreadRepository
from app.schemas.moderator import (
    ModeratorQueueItemResponse,
    ModeratorQueueListResponse,
    ModeratorQueueReviewRequest,
    ModeratorQueueReviewResponse,
    ModeratorQueueStatus,
    ModeratorStatsResponse,
)
from app.services.authorization_service import AuthorizationService, RoleName

_PENDING_STATUSES = {"pending", "in_review"}


class ModeratorService:
    """
    ModeratorService.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        authorization_service: AuthorizationService,
        db: Session | None = None,
        queue_repository: ModerationQueueRepository | None = None,
        thread_repository: ThreadRepository | None = None,
    ) -> None:
        self.authorization_service = authorization_service
        if queue_repository is not None:
            self.queue_repository = queue_repository
        elif db is not None:
            self.queue_repository = ModerationQueueRepository(db)
        else:
            raise ValueError("Either `db` or `queue_repository` must be provided")
        if thread_repository is not None:
            self.thread_repository = thread_repository
        elif db is not None:
            self.thread_repository = ThreadRepository(db)
        else:
            raise ValueError("Either `db` or `thread_repository` must be provided")
        self.logger = get_logger(__name__)

    async def get_queue(
        self,
        *,
        current_user: User,
        status_filter: ModeratorQueueStatus | None,
        page: int,
        size: int,
    ) -> ModeratorQueueListResponse:
        """
        Get queue.

        Args:
            current_user: Current user.
            status_filter: Status filter.
            page: Page.
            size: Size.

        Returns:
            ModeratorQueueListResponse: Result of the operation.

        Example:
            >>> await get_queue(...)
        """
        self.authorization_service.ensure_role(current_user, RoleName.MODERATOR)
        skip = (page - 1) * size
        rows, total = await self.queue_repository.list_queue(
            status_filter=status_filter.value if status_filter else None,
            skip=skip,
            limit=size,
        )
        items = [await self._to_queue_item_response(item) for item in rows]
        self.logger.info(
            "Moderator queue fetched",
            extra={
                "event": "moderator.queue.list.success",
                "moderator_id": str(current_user.id),
                "status_filter": status_filter.value if status_filter else None,
                "page": page,
                "size": size,
                "total": total,
            },
        )
        return ModeratorQueueListResponse(
            items=items, page=page, size=size, total=total
        )

    async def review_queue_item(
        self,
        *,
        item_id: UUID,
        payload: ModeratorQueueReviewRequest,
        current_user: User,
    ) -> ModeratorQueueReviewResponse:
        """
        Review queue item.

        Args:
            item_id: Item id.
            payload: Payload.
            current_user: Current user.

        Returns:
            ModeratorQueueReviewResponse: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await review_queue_item(...)
        """
        self.authorization_service.ensure_role(current_user, RoleName.MODERATOR)
        existing = await self.queue_repository.get_by_id(item_id)
        if existing is None:
            raise NotFoundException(message="Moderation queue item not found")
        if existing.status not in _PENDING_STATUSES:
            raise BadRequestException(
                message="Moderation queue item is already reviewed"
            )

        reviewed = await self.queue_repository.review_item(
            item_id=item_id,
            moderator_id=current_user.id,
            reviewed_action=payload.action.value,
        )
        if reviewed is None:
            raise NotFoundException(message="Moderation queue item not found")

        # Soft-delete the thread if the moderator rejected it
        if payload.action.value == "deleted" and reviewed.item_type == "thread":
            await self.thread_repository.soft_delete_thread(reviewed.item_id)

        normalized_status = self._normalize_status(reviewed.status)
        self.logger.info(
            "Moderation queue item reviewed",
            extra={
                "event": "moderator.queue.review.success",
                "item_id": str(reviewed.id),
                "item_type": reviewed.item_type,
                "item_target_id": str(reviewed.item_id),
                "raw_status": reviewed.status,
                "status": normalized_status.value,
                "action": payload.action.value,
                "moderator_id": str(current_user.id),
            },
        )
        return ModeratorQueueReviewResponse(
            id=str(reviewed.id),
            action=payload.action.value,
            status=normalized_status,
            raw_status=reviewed.status,
            moderator_id=str(current_user.id),
            completed_at=reviewed.completed_at,
        )

    async def get_stats(self, *, current_user: User) -> ModeratorStatsResponse:
        """
        Get stats.

        Args:
            current_user: Current user.

        Returns:
            ModeratorStatsResponse: Result of the operation.

        Example:
            >>> await get_stats(...)
        """
        self.authorization_service.ensure_role(current_user, RoleName.MODERATOR)
        stats = await self.queue_repository.get_stats(moderator_id=current_user.id)
        self.logger.info(
            "Moderator stats fetched",
            extra={
                "event": "moderator.stats.success",
                "moderator_id": str(current_user.id),
                "pending_count": stats["pending_count"],
                "completed_count": stats["completed_count"],
                "reviewed_by_me": stats["reviewed_by_me"],
            },
        )
        return ModeratorStatsResponse(
            pending_count=int(stats["pending_count"]),
            completed_count=int(stats["completed_count"]),
            reviewed_by_me=int(stats["reviewed_by_me"]),
            last_reviewed_at=stats["last_reviewed_at"],
        )

    async def _to_queue_item_response(self, item) -> ModeratorQueueItemResponse:
        thread_title = None
        thread_author_name = None
        thread_description = None
        if item.item_type == "thread":
            try:
                thread = await self.thread_repository.get_active_with_author_and_tags(
                    item.item_id
                )
                if thread:
                    thread_title = thread.title
                    thread_description = thread.description[:200] if thread.description else None
                    thread_author_name = (
                        thread.author.name or thread.author.email
                        if thread.author
                        else None
                    )
            except Exception:
                self.logger.warning(
                    "Failed to enrich queue item with thread details",
                    extra={"item_id": str(item.id), "thread_id": str(item.item_id)},
                )
        return ModeratorQueueItemResponse(
            id=str(item.id),
            item_type=item.item_type,
            item_id=str(item.item_id),
            action=item.action,
            status=self._normalize_status(item.status),
            raw_status=item.status,
            moderator_id=str(item.moderator_id) if item.moderator_id else None,
            created_at=item.created_at,
            completed_at=item.completed_at,
            thread_title=thread_title,
            thread_author_name=thread_author_name,
            thread_description=thread_description,
        )

    def _normalize_status(self, raw_status: str) -> ModeratorQueueStatus:
        if raw_status in _PENDING_STATUSES:
            return ModeratorQueueStatus.PENDING
        return ModeratorQueueStatus.COMPLETED
