"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundException, ValidationException
from app.core.logging import get_logger
from app.events import DomainEventBroker, get_event_broker, publish_event
from app.models.comment import Comment
from app.models.thread import Thread
from app.models.user import User
from app.repositories.comment_repository import CommentRepository
from app.repositories.like_repository import LikeRepository
from app.repositories.thread_repository import ThreadRepository
from app.schemas.comment import (
    CommentCreateRequest,
    CommentLikeActionResponse,
    CommentResponse,
    CommentTreeResponse,
    CommentUpdateRequest,
)
from app.services.authorization_service import AuthorizationService, Permission
from app.utils.helpers import extract_mentions


class CommentService:
    """
    CommentService.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        authorization_service: AuthorizationService,
        db: Session | None = None,
        comment_repository: CommentRepository | None = None,
        thread_repository: ThreadRepository | None = None,
        like_repository: LikeRepository | None = None,
        event_broker: DomainEventBroker | None = None,
    ) -> None:
        self.authorization_service = authorization_service
        if (
            comment_repository is not None
            and thread_repository is not None
            and like_repository is not None
        ):
            self.comment_repository = comment_repository
            self.thread_repository = thread_repository
            self.like_repository = like_repository
        elif db is not None:
            self.comment_repository = CommentRepository(db)
            self.thread_repository = ThreadRepository(db)
            self.like_repository = LikeRepository(db)
        else:
            raise ValueError(
                "Provide either `db` or `comment_repository`, "
                "`thread_repository`, and `like_repository`"
            )
        self.event_broker = event_broker or get_event_broker()
        self.logger = get_logger(__name__)
        self.settings = get_settings()

    async def create_comment(
        self,
        *,
        thread_id: UUID,
        current_user: User,
        payload: CommentCreateRequest,
    ) -> CommentResponse:
        """
        Create comment.

        Args:
            thread_id: Thread id.
            current_user: Current user.
            payload: Payload.

        Returns:
            CommentResponse: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await create_comment(...)
        """
        self.authorization_service.ensure_permission(
            current_user, Permission.CREATE_COMMENT
        )
        thread = await self._ensure_thread_exists(thread_id)

        parent_depth = -1
        parent: Comment | None = None
        if payload.parent_comment_id is not None:
            parent = await self.comment_repository.get_by_id(payload.parent_comment_id)
            if parent is None or parent.is_deleted:
                raise NotFoundException(message="Parent comment not found")
            if parent.thread_id != thread_id:
                raise ValidationException(
                    message="Parent comment does not belong to this thread"
                )
            parent_depth = parent.depth

        next_depth = parent_depth + 1
        if next_depth > self.settings.comment_max_depth:
            raise ValidationException(
                message=(
                    "Comment nesting depth exceeded. "
                    f"Maximum allowed depth is {self.settings.comment_max_depth}"
                )
            )

        comment = await self.comment_repository.create_nested(
            thread_id=thread_id,
            author_id=current_user.id,
            content=payload.content,
            parent_comment_id=payload.parent_comment_id,
        )
        self.logger.info(
            "Comment created",
            extra={
                "event": "comments.create.success",
                "comment_id": str(comment.id),
                "thread_id": str(thread_id),
                "author_id": str(current_user.id),
                "depth": comment.depth,
            },
        )

        await self._emit_comment_created_event(
            comment=comment,
            actor_id=current_user.id,
            thread_owner_id=thread.author_id,
        )
        if parent is not None:
            await self._emit_comment_replied_event(
                comment=comment,
                actor_id=current_user.id,
                parent_owner_id=parent.author_id,
                thread_owner_id=thread.author_id,
            )

        mentions = extract_mentions(payload.content)
        if mentions:
            await self._emit_user_mentioned_event(
                comment=comment,
                actor_id=current_user.id,
                mentions=mentions,
                content=payload.content,
            )

        return CommentResponse(
            id=str(comment.id),
            thread_id=str(comment.thread_id),
            parent_comment_id=(
                str(comment.parent_comment_id) if comment.parent_comment_id else None
            ),
            author_id=str(comment.author_id),
            content=comment.content,
            depth=comment.depth,
            created_at=comment.created_at,
            updated_at=comment.updated_at,
            like_count=0,
            replies=[],
        )

    async def get_thread_comments(self, *, thread_id: UUID) -> CommentTreeResponse:
        """
        Get thread comments.

        Args:
            thread_id: Thread id.

        Returns:
            CommentTreeResponse: Result of the operation.

        Example:
            >>> await get_thread_comments(...)
        """
        await self._ensure_thread_exists(thread_id)
        rows = await self.comment_repository.get_thread_tree_with_like_counts(thread_id)
        tree = self._build_tree(rows)
        return CommentTreeResponse(items=tree)

    async def update_comment(
        self,
        *,
        comment_id: UUID,
        current_user: User,
        payload: CommentUpdateRequest,
    ) -> CommentResponse:
        """
        Update comment.

        Args:
            comment_id: Comment id.
            current_user: Current user.
            payload: Payload.

        Returns:
            CommentResponse: Result of the operation.

        Example:
            >>> await update_comment(...)
        """
        comment = await self._get_comment_or_404(comment_id)
        
        # Check if user is the thread owner
        thread = await self._ensure_thread_exists(comment.thread_id)
        is_thread_owner = thread.author_id == current_user.id
        
        # Thread owner can edit any comment, otherwise check comment ownership
        if not is_thread_owner:
            self.authorization_service.ensure_permission(
                current_user,
                Permission.EDIT_OWN_COMMENT,
                resource_owner_id=comment.author_id,
            )
        updated = await self.comment_repository.update_content(
            comment_id, payload.content
        )
        if updated is None:
            raise NotFoundException(message="Comment not found")

        like_count = await self.like_repository.get_like_count(
            likeable_id=updated.id, likeable_type="comment"
        )
        self.logger.info(
            "Comment updated",
            extra={
                "event": "comments.update.success",
                "comment_id": str(updated.id),
                "editor_id": str(current_user.id),
            },
        )
        
        # Emit WebSocket event for real-time updates
        await self._emit_comment_updated_event(
            comment_id=updated.id,
            thread_id=updated.thread_id,
            content=updated.content,
            actor_id=current_user.id,
        )
        
        return CommentResponse(
            id=str(updated.id),
            thread_id=str(updated.thread_id),
            parent_comment_id=(
                str(updated.parent_comment_id) if updated.parent_comment_id else None
            ),
            author_id=str(updated.author_id),
            content=updated.content,
            depth=updated.depth,
            created_at=updated.created_at,
            updated_at=updated.updated_at,
            like_count=like_count,
            replies=[],
        )

    async def delete_comment(self, *, comment_id: UUID, current_user: User) -> None:
        """
        Delete comment.

        Args:
            comment_id: Comment id.
            current_user: Current user.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await delete_comment(...)
        """
        comment = await self._get_comment_or_404(comment_id)
        
        # Check if user is the thread owner
        thread = await self._ensure_thread_exists(comment.thread_id)
        is_thread_owner = thread.author_id == current_user.id
        
        # Thread owner can delete any comment, otherwise check comment ownership
        if not is_thread_owner:
            self.authorization_service.ensure_permission(
                current_user,
                Permission.DELETE_OWN_COMMENT,
                resource_owner_id=comment.author_id,
            )
        deleted = await self.comment_repository.soft_delete(comment_id)
        if not deleted:
            raise NotFoundException(message="Comment not found")
        self.logger.info(
            "Comment soft-deleted",
            extra={
                "event": "comments.delete.success",
                "comment_id": str(comment_id),
                "actor_id": str(current_user.id),
            },
        )
        
        # Emit WebSocket event for real-time deletion
        await self._emit_comment_deleted_event(
            comment_id=comment_id,
            thread_id=comment.thread_id,
            actor_id=current_user.id,
        )

    async def like_comment(
        self, *, comment_id: UUID, current_user: User
    ) -> CommentLikeActionResponse:
        """
        Like comment.

        Args:
            comment_id: Comment id.
            current_user: Current user.

        Returns:
            CommentLikeActionResponse: Result of the operation.

        Example:
            >>> await like_comment(...)
        """
        comment = await self._get_comment_or_404(comment_id)
        await self.like_repository.add_like_if_absent(
            user_id=current_user.id,
            likeable_id=comment.id,
            likeable_type="comment",
        )
        count = await self.like_repository.get_like_count(
            likeable_id=comment.id, likeable_type="comment"
        )
        self.logger.info(
            "Comment liked",
            extra={
                "event": "comments.like.success",
                "comment_id": str(comment.id),
                "user_id": str(current_user.id),
                "like_count": count,
            },
        )
        await self._emit_like_toggled_event(
            thread_id=comment.thread_id,
            target_type="comment",
            target_id=comment.id,
            owner_user_id=comment.author_id,
            liked=True,
            like_count=count,
            actor_id=current_user.id,
            actor_name=current_user.name or current_user.email,
        )
        return CommentLikeActionResponse(liked=True, count=count)

    async def unlike_comment(
        self, *, comment_id: UUID, current_user: User
    ) -> CommentLikeActionResponse:
        """
        Unlike comment.

        Args:
            comment_id: Comment id.
            current_user: Current user.

        Returns:
            CommentLikeActionResponse: Result of the operation.

        Example:
            >>> await unlike_comment(...)
        """
        comment = await self._get_comment_or_404(comment_id)
        await self.like_repository.remove_like_if_present(
            user_id=current_user.id,
            likeable_id=comment.id,
            likeable_type="comment",
        )
        count = await self.like_repository.get_like_count(
            likeable_id=comment.id, likeable_type="comment"
        )
        self.logger.info(
            "Comment unliked",
            extra={
                "event": "comments.unlike.success",
                "comment_id": str(comment.id),
                "user_id": str(current_user.id),
                "like_count": count,
            },
        )
        await self._emit_like_toggled_event(
            thread_id=comment.thread_id,
            target_type="comment",
            target_id=comment.id,
            owner_user_id=comment.author_id,
            liked=False,
            like_count=count,
            actor_id=current_user.id,
            actor_name=current_user.name or current_user.email,
        )
        return CommentLikeActionResponse(liked=False, count=count)

    async def _ensure_thread_exists(self, thread_id: UUID) -> Thread:
        thread = await self.thread_repository.get_by_id(thread_id)
        if thread is None or thread.is_deleted:
            raise NotFoundException(message="Thread not found")
        return thread

    async def _get_comment_or_404(self, comment_id: UUID) -> Comment:
        comment = await self.comment_repository.get_by_id(comment_id)
        if comment is None or comment.is_deleted:
            raise NotFoundException(message="Comment not found")
        return comment

    def _build_tree(self, rows: list[dict]) -> list[CommentResponse]:
        nodes: dict[UUID, CommentResponse] = {}
        for row in rows:
            comment_id = row["id"]
            nodes[comment_id] = CommentResponse(
                id=str(comment_id),
                thread_id=str(row["thread_id"]),
                parent_comment_id=(
                    str(row["parent_comment_id"]) if row["parent_comment_id"] else None
                ),
                author_id=str(row["author_id"]),
                content=row["content"],
                depth=row["depth"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                like_count=int(row["like_count"]),
                author_email=row["author"]["email"],
                author_name=row["author"]["name"],
                author_avatar_url=row["author"]["avatar_url"],
                replies=[],
            )

        roots: list[CommentResponse] = []
        for row in rows:
            node = nodes[row["id"]]
            parent_id = row["parent_comment_id"]
            if parent_id and parent_id in nodes:
                nodes[parent_id].replies.append(node)
            else:
                roots.append(node)
        return roots

    @publish_event(
        event_name="comment.created",
        actor_id_getter=lambda _self, _result, **kwargs: str(kwargs["actor_id"]),
        thread_id_getter=lambda _self, _result, **kwargs: str(
            kwargs["comment"].thread_id
        ),
        payload_getter=lambda _self, result, **_kwargs: result,
    )
    async def _emit_comment_created_event(
        self,
        *,
        comment: Comment,
        actor_id: UUID,
        thread_owner_id: UUID,
    ) -> dict[str, str | int | None]:
        # Get author info from comment
        author = comment.author if hasattr(comment, 'author') else None
        return {
            "thread_id": str(comment.thread_id),
            "comment_id": str(comment.id),
            "thread_owner_id": str(thread_owner_id),
            "content": comment.content,
            "parent_comment_id": (
                str(comment.parent_comment_id) if comment.parent_comment_id else None
            ),
            "depth": comment.depth,
            "created_at": comment.created_at.isoformat(),
            "link": f"/threads/{comment.thread_id}#comment-{comment.id}",
            "author_id": str(comment.author_id),
            "author_name": author.name if author else None,
            "author_email": author.email if author else None,
            "author_avatar_url": author.avatar_url if author else None,
            "notify_user_ids": [str(thread_owner_id)],
            "notification_message": f"{author.name if author else 'Someone'} commented on your thread",
        }

    @publish_event(
        event_name="comment.replied",
        actor_id_getter=lambda _self, _result, **kwargs: str(kwargs["actor_id"]),
        thread_id_getter=lambda _self, _result, **kwargs: str(
            kwargs["comment"].thread_id
        ),
        payload_getter=lambda _self, result, **_kwargs: result,
    )
    async def _emit_comment_replied_event(
        self,
        *,
        comment: Comment,
        actor_id: UUID,
        parent_owner_id: UUID,
        thread_owner_id: UUID,
    ) -> dict[str, str | int | None]:
        return {
            "thread_id": str(comment.thread_id),
            "comment_id": str(comment.id),
            "parent_comment_id": (
                str(comment.parent_comment_id) if comment.parent_comment_id else None
            ),
            "parent_owner_id": str(parent_owner_id),
            "thread_owner_id": str(thread_owner_id),
            "content": comment.content,
            "depth": comment.depth,
            "created_at": comment.created_at.isoformat(),
            "reply_notification_message": f"{comment.author.name or comment.author.email} replied to your comment",
            "link": f"/threads/{comment.thread_id}#comment-{comment.id}",
        }

    @publish_event(
        event_name="user.mentioned",
        actor_id_getter=lambda _self, _result, **kwargs: str(kwargs["actor_id"]),
        thread_id_getter=lambda _self, _result, **kwargs: str(
            kwargs["comment"].thread_id
        ),
        payload_getter=lambda _self, result, **_kwargs: result,
    )
    async def _emit_user_mentioned_event(
        self,
        *,
        comment: Comment,
        actor_id: UUID,
        mentions: list[str],
        content: str,
    ) -> dict[str, str | list[str] | None]:
        return {
            "thread_id": str(comment.thread_id),
            "comment_id": str(comment.id),
            "content": content,
            "mentions": mentions,
            "mention_notification_message": f"{comment.author.name or comment.author.email} mentioned you in a comment",
            "link": f"/threads/{comment.thread_id}#comment-{comment.id}",
        }

    @publish_event(
        event_name="comment.deleted",
        actor_id_getter=lambda _self, _result, **kwargs: str(kwargs["actor_id"]),
        thread_id_getter=lambda _self, _result, **kwargs: str(kwargs["thread_id"]),
        payload_getter=lambda _self, result, **_kwargs: result,
    )
    async def _emit_comment_deleted_event(
        self,
        *,
        comment_id: UUID,
        thread_id: UUID,
        actor_id: UUID,
    ) -> dict[str, str]:
        return {
            "comment_id": str(comment_id),
            "thread_id": str(thread_id),
        }

    @publish_event(
        event_name="comment.updated",
        actor_id_getter=lambda _self, _result, **kwargs: str(kwargs["actor_id"]),
        thread_id_getter=lambda _self, _result, **kwargs: str(kwargs["thread_id"]),
        payload_getter=lambda _self, result, **_kwargs: result,
    )
    async def _emit_comment_updated_event(
        self,
        *,
        comment_id: UUID,
        thread_id: UUID,
        content: str,
        actor_id: UUID,
    ) -> dict[str, str]:
        return {
            "comment_id": str(comment_id),
            "thread_id": str(thread_id),
            "content": content,
        }

    @publish_event(
        event_name="like.toggled",
        actor_id_getter=lambda _self, _result, **kwargs: str(kwargs["actor_id"]),
        thread_id_getter=lambda _self, _result, **kwargs: str(kwargs["thread_id"]),
        payload_getter=lambda _self, result, **_kwargs: result,
    )
    async def _emit_like_toggled_event(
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
    ) -> dict[str, str | bool | int]:
        return {
            "thread_id": str(thread_id),
            "target_type": target_type,
            "target_id": str(target_id),
            "liked": liked,
            "like_count": like_count,
            "owner_user_id": str(owner_user_id),
            "notification_message": f"{actor_name} liked your comment",
            "link": f"/threads/{thread_id}#comment-{target_id}",
        }
