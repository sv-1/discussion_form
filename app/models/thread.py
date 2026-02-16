"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.comment import Comment
    from app.models.thread_tag import ThreadTag
    from app.models.user import User


class Thread(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    """
    Thread.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "threads"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="ck_threads_title_not_blank"),
        CheckConstraint(
            "length(trim(description)) > 0", name="ck_threads_description_not_blank"
        ),
        Index("ix_threads_author_id", "author_id"),
        Index("ix_threads_created_at", "created_at"),
        Index("ix_threads_updated_at", "updated_at"),
        Index("ix_threads_is_deleted_created", "is_deleted", "created_at"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    author_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    author: Mapped["User"] = relationship(back_populates="threads", lazy="joined")
    tags: Mapped[list["ThreadTag"]] = relationship(
        back_populates="thread",
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    # lazy="select": comments are NEVER needed for list/detail thread queries;
    # get_with_comments() uses explicit selectinload to load them only on thread detail.
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="thread",
        lazy="select",
        cascade="all, delete-orphan",
    )
