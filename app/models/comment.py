"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.thread import Thread
    from app.models.user import User


class Comment(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """
    Comment.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "comments"
    __table_args__ = (
        CheckConstraint(
            "length(trim(content)) > 0", name="ck_comments_content_not_blank"
        ),
        CheckConstraint("depth >= 0", name="ck_comments_depth_non_negative"),
        CheckConstraint(
            "(parent_comment_id IS NULL) OR depth > 0",
            name="ck_comments_depth_when_parent",
        ),
        CheckConstraint(
            "(parent_comment_id IS NOT NULL) OR depth = 0",
            name="ck_comments_root_depth",
        ),
        Index("ix_comments_thread_id", "thread_id"),
        Index("ix_comments_author_id", "author_id"),
        Index("ix_comments_parent_comment_id", "parent_comment_id"),
        Index("ix_comments_thread_created", "thread_id", "created_at"),
        Index("ix_comments_thread_is_deleted_created", "thread_id", "is_deleted", "created_at"),
    )

    thread_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("threads.id"), nullable=False
    )
    parent_comment_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("comments.id"),
        nullable=True,
    )
    author_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    depth: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")

    # selectin for author: repository loads comments + authors in 2 queries total.
    # select (lazy) for thread/parent_comment/replies: tree building uses FK columns,
    # never traverses these relationships in hot paths.
    thread: Mapped["Thread"] = relationship(back_populates="comments", lazy="select")
    author: Mapped["User"] = relationship(back_populates="comments", lazy="selectin")
    parent_comment: Mapped["Comment | None"] = relationship(
        back_populates="replies",
        remote_side="Comment.id",
        lazy="select",
    )
    replies: Mapped[list["Comment"]] = relationship(
        back_populates="parent_comment",
        lazy="select",
        cascade="all, delete-orphan",
    )
