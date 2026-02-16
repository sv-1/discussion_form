"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestException, NotFoundException
from app.core.logging import get_logger
from app.events import DomainEvent, DomainEventBroker, get_event_broker
from app.models.thread import Thread
from app.models.user import User
from app.repositories.comment_repository import CommentRepository
from app.repositories.like_repository import LikeRepository
from app.repositories.moderation_queue_repository import ModerationQueueRepository
from app.repositories.thread_repository import ThreadRepository
from app.repositories.user_repository import UserRepository
from app.schemas.thread import (
    ThreadAuthorResponse,
    ThreadCommentAuthorResponse,
    ThreadCommentTreeResponse,
    ThreadCreate,
    ThreadDetailResponse,
    ThreadLikeActionResponse,
    ThreadLikedUserResponse,
    ThreadLikeUsersPageResponse,
    ThreadListResponse,
    ThreadRead,
    ThreadSortBy,
    ThreadUpdateRequest,
)
from app.services.authorization_service import AuthorizationService, Permission


class ThreadService:
    """
    ThreadService.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        authorization_service: AuthorizationService,
        db: Session | None = None,
        thread_repository: ThreadRepository | None = None,
        comment_repository: CommentRepository | None = None,
        like_repository: LikeRepository | None = None,
        event_broker: DomainEventBroker | None = None,
        queue_repository: ModerationQueueRepository | None = None,
        user_repository: UserRepository | None = None,
    ) -> None:
        self.authorization_service = authorization_service
        if (
            thread_repository is not None
            and comment_repository is not None
            and like_repository is not None
        ):
            self.thread_repository = thread_repository
            self.comment_repository = comment_repository
            self.like_repository = like_repository
        elif db is not None:
            self.thread_repository = ThreadRepository(db)
            self.comment_repository = CommentRepository(db)
            self.like_repository = LikeRepository(db)
        else:
            raise ValueError(
                "Provide either `db` or `thread_repository`, "
                "`comment_repository`, and `like_repository`"
            )
        self.event_broker = event_broker or get_event_broker()
        self.queue_repository = queue_repository or (
            ModerationQueueRepository(db) if db is not None else None
        )
        self.user_repository = user_repository or (
            UserRepository(db) if db is not None else None
        )
        self.logger = get_logger(__name__)

    async def create_thread(
        self, *, current_user: User, payload: ThreadCreate
    ) -> ThreadDetailResponse:
        """
        Create thread.

        Args:
            current_user: Current user.
            payload: Payload.

        Returns:
            ThreadDetailResponse: Result of the operation.

        Example:
            >>> await create_thread(...)
        """
        self.authorization_service.ensure_permission(
            current_user, Permission.CREATE_THREAD
        )

        thread = await self.thread_repository.create_thread_with_tags(
            title=payload.title,
            description=payload.description,
            author_id=current_user.id,
            tags=payload.tags,
        )

        # Add to moderation queue
        if self.queue_repository is not None:
            try:
                await self.queue_repository.create_for_thread(thread_id=thread.id)
            except Exception:
                self.logger.exception(
                    "Failed to add thread to moderation queue",
                    extra={"thread_id": str(thread.id)},
                )

        # Notify moderators/admins via domain event (handled by notifications microservice)
        await self._publish_thread_created_event(thread=thread, actor=current_user)

        return await self.get_thread_detail(
            thread_id=thread.id, current_user=current_user
        )

    async def list_threads(
        self,
        *,
        page: int,
        size: int,
        sort_by: ThreadSortBy,
        tags: list[str] | None = None,
    ) -> ThreadListResponse:
        """
        List threads.

        Args:
            page: Page.
            size: Size.
            sort_by: Sort by.
            tags: Tags.

        Returns:
            ThreadListResponse: Result of the operation.

        Example:
            >>> await list_threads(...)
        """
        skip = (page - 1) * size
        normalized_tags = self._normalize_filter_tags(tags)

        threads, like_count_map, total = (
            await self.thread_repository.list_with_like_counts(
                skip=skip,
                limit=size,
                sort_by=sort_by.value,
                tags=normalized_tags or None,
            )
        )

        ordered_items = [
            self._to_thread_read(thread, like_count=like_count_map.get(thread.id, 0))
            for thread in threads
        ]
        return ThreadListResponse(
            items=ordered_items, page=page, size=size, total=total
        )

    async def get_thread_detail(
        self,
        *,
        thread_id: UUID,
        current_user: User | None,
    ) -> ThreadDetailResponse:
        """
        Get thread detail.

        Args:
            thread_id: Thread id.
            current_user: Current user.

        Returns:
            ThreadDetailResponse: Result of the operation.

        Example:
            >>> await get_thread_detail(...)
        """
        thread = await self._get_thread_or_404(thread_id)

        comment_rows = await self.comment_repository.get_thread_tree_with_like_counts(thread.id)
        comment_tree = self._build_comment_tree_from_rows(comment_rows)

        like_count = await self.like_repository.get_like_count(
            likeable_id=thread.id, likeable_type="thread"
        )
        liked_by_me = False
        if current_user is not None:
            liked_by_me = await self._is_thread_liked_by_user(
                thread.id, current_user.id
            )

        return ThreadDetailResponse(
            id=str(thread.id),
            title=thread.title,
            description=thread.description,
            author=self._to_author(thread.author),
            tags=sorted([tag.tag_name for tag in thread.tags]),
            created_at=thread.created_at,
            updated_at=thread.updated_at,
            like_count=like_count,
            liked_by_me=liked_by_me,
            comments=comment_tree,
        )

    async def update_thread(
        self,
        *,
        thread_id: UUID,
        current_user: User,
        payload: ThreadUpdateRequest,
    ) -> ThreadDetailResponse:
        """
        Update thread.

        Args:
            thread_id: Thread id.
            current_user: Current user.
            payload: Payload.

        Returns:
            ThreadDetailResponse: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await update_thread(...)
        """
        thread = await self._get_thread_or_404(thread_id)
        self.authorization_service.ensure_permission(
            current_user,
            Permission.EDIT_OWN_THREAD,
            resource_owner_id=thread.author_id,
        )

        if (
            payload.title is None
            and payload.description is None
            and payload.tags is None
        ):
            raise BadRequestException(
                message="At least one updatable field is required"
            )

        updated = await self.thread_repository.update_thread_fields_and_tags(
            thread_id,
            title=payload.title,
            description=payload.description,
            tags=payload.tags,
        )
        if updated is None:
            raise NotFoundException(message="Thread not found")

        return await self.get_thread_detail(
            thread_id=thread_id, current_user=current_user
        )

    async def soft_delete_thread(self, *, thread_id: UUID, current_user: User) -> None:
        """
        Soft delete thread.

        Args:
            thread_id: Thread id.
            current_user: Current user.

        Returns:
            None.

        Example:
            >>> await soft_delete_thread(...)
        """
        thread = await self._get_thread_or_404(thread_id)
        self.authorization_service.ensure_permission(
            current_user,
            Permission.DELETE_OWN_THREAD,
            resource_owner_id=thread.author_id,
        )
        await self.thread_repository.soft_delete_thread(thread.id)

    async def like_thread(
        self, *, thread_id: UUID, current_user: User
    ) -> ThreadLikeActionResponse:
        """
        Like thread.

        Args:
            thread_id: Thread id.
            current_user: Current user.

        Returns:
            ThreadLikeActionResponse: Result of the operation.

        Example:
            >>> await like_thread(...)
        """
        thread = await self._get_thread_or_404(thread_id)
        await self.like_repository.add_like_if_absent(
            user_id=current_user.id,
            likeable_id=thread.id,
            likeable_type="thread",
        )

        count = await self.like_repository.get_like_count(
            likeable_id=thread.id, likeable_type="thread"
        )
        await self._publish_like_toggled_event(
            thread_id=thread.id,
            target_type="thread",
            target_id=thread.id,
            owner_user_id=thread.author_id,
            liked=True,
            like_count=count,
            actor_id=current_user.id,
            actor_name=current_user.name or current_user.email,
        )
        return ThreadLikeActionResponse(liked=True, count=count)

    async def unlike_thread(
        self, *, thread_id: UUID, current_user: User
    ) -> ThreadLikeActionResponse:
        """
        Unlike thread.

        Args:
            thread_id: Thread id.
            current_user: Current user.

        Returns:
            ThreadLikeActionResponse: Result of the operation.

        Example:
            >>> await unlike_thread(...)
        """
        thread = await self._get_thread_or_404(thread_id)
        await self.like_repository.remove_like_if_present(
            user_id=current_user.id,
            likeable_id=thread.id,
            likeable_type="thread",
        )

        count = await self.like_repository.get_like_count(
            likeable_id=thread.id, likeable_type="thread"
        )
        await self._publish_like_toggled_event(
            thread_id=thread.id,
            target_type="thread",
            target_id=thread.id,
            owner_user_id=thread.author_id,
            liked=False,
            like_count=count,
            actor_id=current_user.id,
            actor_name=current_user.name or current_user.email,
        )
        return ThreadLikeActionResponse(liked=False, count=count)

    async def get_thread_likes(
        self,
        *,
        thread_id: UUID,
        page: int,
        size: int,
    ) -> ThreadLikeUsersPageResponse:
        """
        Get thread likes.

        Args:
            thread_id: Thread id.
            page: Page.
            size: Size.

        Returns:
            ThreadLikeUsersPageResponse: Result of the operation.

        Example:
            >>> await get_thread_likes(...)
        """
        thread = await self._get_thread_or_404(thread_id)
        skip = (page - 1) * size

        users = await self.like_repository.get_users_who_liked(
            likeable_id=thread.id,
            likeable_type="thread",
            skip=skip,
            limit=size,
        )
        total = await self.like_repository.get_like_count(
            likeable_id=thread.id, likeable_type="thread"
        )

        items = [
            ThreadLikedUserResponse(
                id=str(user.id),
                email=user.email,
                name=user.name,
                avatar_url=user.avatar_url,
            )
            for user in users
        ]
        return ThreadLikeUsersPageResponse(
            items=items, page=page, size=size, total=total
        )

    async def _publish_thread_created_event(self, *, thread: Thread, actor: User) -> None:
        if self.user_repository is None:
            return
        try:
            moderators = await self.user_repository.get_users_by_role("moderator")
            admins = await self.user_repository.get_users_by_role("admin")
            seen: set = set()
            notifiable_user_ids: list[str] = []
            for u in moderators + admins:
                if u.id not in seen:
                    seen.add(u.id)
                    notifiable_user_ids.append(str(u.id))

            if not notifiable_user_ids:
                return

            actor_name = actor.name or actor.email
            event = DomainEvent(
                name="thread.created",
                actor_id=str(actor.id),
                thread_id=str(thread.id),
                payload={
                    "thread_id": str(thread.id),
                    "thread_title": thread.title,
                    "notify_user_ids": notifiable_user_ids,
                    "notification_message": f"New thread posted by {actor_name}: {thread.title}",
                    "link": f"/threads/{thread.id}",
                },
            )
            await self.event_broker.publish(event)
        except Exception:
            self.logger.exception(
                "Failed to publish thread.created event",
                extra={"thread_id": str(thread.id)},
            )

    async def _get_thread_or_404(self, thread_id: UUID) -> Thread:
        thread = await self.thread_repository.get_active_with_author_and_tags(thread_id)
        if thread is None:
            raise NotFoundException(message="Thread not found")
        return thread

    def _normalize_filter_tags(self, tags: list[str] | None) -> list[str]:
        if not tags:
            return []
        normalized: list[str] = []
        seen: set[str] = set()
        for item in tags:
            for part in str(item).split(","):
                tag = part.strip().lower()
                if not tag:
                    continue
                if tag in seen:
                    continue
                seen.add(tag)
                normalized.append(tag)
        return normalized

    def _to_author(self, user: User) -> ThreadAuthorResponse:
        return ThreadAuthorResponse(
            id=str(user.id),
            email=user.email,
            name=user.name,
            avatar_url=user.avatar_url,
        )

    def _to_thread_read(self, thread: Thread, *, like_count: int) -> ThreadRead:
        return ThreadRead(
            id=str(thread.id),
            title=thread.title,
            description=thread.description,
            author=self._to_author(thread.author),
            tags=sorted([tag.tag_name for tag in thread.tags]),
            created_at=thread.created_at,
            updated_at=thread.updated_at,
            like_count=int(like_count),
        )

    def _build_comment_tree_from_rows(
        self, rows: list[dict]
    ) -> list[ThreadCommentTreeResponse]:
        nodes_by_id: dict[UUID, ThreadCommentTreeResponse] = {}
        for row in rows:
            comment_id = row["id"]
            author = row["author"]
            nodes_by_id[comment_id] = ThreadCommentTreeResponse(
                id=str(comment_id),
                thread_id=str(row["thread_id"]),
                parent_comment_id=(
                    str(row["parent_comment_id"]) if row["parent_comment_id"] else None
                ),
                author_id=str(row["author_id"]),
                content=row["content"],
                depth=row["depth"],
                like_count=int(row["like_count"]),
                reply_count=0,
                is_deleted=False,
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                author=ThreadCommentAuthorResponse(
                    id=str(author["id"]),
                    email=author["email"],
                    name=author["name"],
                    avatar_url=author.get("avatar_url"),
                ),
                replies=[],
            )

        roots: list[ThreadCommentTreeResponse] = []
        for row in rows:
            current = nodes_by_id[row["id"]]
            parent_id = row["parent_comment_id"]
            if parent_id and parent_id in nodes_by_id:
                parent = nodes_by_id[parent_id]
                parent.replies.append(current)
                parent.reply_count += 1
            else:
                roots.append(current)
        return roots

    async def _is_thread_liked_by_user(self, thread_id: UUID, user_id: UUID) -> bool:
        like = await self.like_repository.get_like(
            user_id=user_id,
            likeable_id=thread_id,
            likeable_type="thread",
        )
        return like is not None

    async def _publish_like_toggled_event(
        self,
        *,
        thread_id: UUID,
        target_type: str,
        target_id: UUID,
        owner_user_id: UUID,
        liked: bool,
        like_count: int,
        actor_id: UUID,
        actor_name: str,
    ) -> None:
        event = DomainEvent(
            name="like.toggled",
            actor_id=str(actor_id),
            thread_id=str(thread_id),
            payload={
                "thread_id": str(thread_id),
                "target_type": target_type,
                "target_id": str(target_id),
                "liked": liked,
                "like_count": like_count,
                "owner_user_id": str(owner_user_id),
                "notification_message": f"{actor_name} liked your thread",
                "link": f"/threads/{thread_id}",
            },
        )
        try:
            await self.event_broker.publish(event)
        except Exception:
            self.logger.exception(
                "Failed to publish domain event",
                extra={
                    "event": "domain_event.publish_failed",
                    "domain_event_name": event.name,
                    "domain_event_id": event.id,
                },
            )
