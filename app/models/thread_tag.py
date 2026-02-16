"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.thread import Thread


class ThreadTag(UUIDPrimaryKeyMixin, Base):
    """
    ThreadTag.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "thread_tags"
    __table_args__ = (
        UniqueConstraint("thread_id", "tag_name", name="uq_thread_tags_thread_tag"),
        CheckConstraint(
            "length(trim(tag_name)) > 0", name="ck_thread_tags_tag_not_blank"
        ),
        Index("ix_thread_tags_thread_id", "thread_id"),
        Index("ix_thread_tags_tag_name", "tag_name"),
    )

    thread_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("threads.id"), nullable=False
    )
    tag_name: Mapped[str] = mapped_column(String(64), nullable=False)

    thread: Mapped["Thread"] = relationship(back_populates="tags", lazy="joined")
