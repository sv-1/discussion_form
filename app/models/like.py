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
from app.models.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.user import User


class Like(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """
    Like.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "likes"
    __table_args__ = (
        CheckConstraint(
            "likeable_type IN ('thread', 'comment')", name="ck_likes_likeable_type"
        ),
        UniqueConstraint(
            "user_id", "likeable_id", "likeable_type", name="uq_likes_user_target"
        ),
        Index("ix_likes_user_id", "user_id"),
        Index("ix_likes_likeable", "likeable_type", "likeable_id"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    likeable_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    likeable_type: Mapped[str] = mapped_column(String(20), nullable=False)

    user: Mapped["User"] = relationship(back_populates="likes", lazy="joined")
