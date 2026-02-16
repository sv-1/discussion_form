"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.user import User


class ModerationQueue(UUIDPrimaryKeyMixin, Base):
    """
    ModerationQueue.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "moderation_queue"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('thread', 'comment')", name="ck_mod_queue_item_type"
        ),
        CheckConstraint(
            "action IN ('delete', 'restore', 'warn', 'ban', 'approve', 'reject')",
            name="ck_mod_queue_action",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_review', 'approved', 'rejected')",
            name="ck_mod_queue_status",
        ),
        Index("ix_mod_queue_status_created", "status", "created_at"),
        Index("ix_mod_queue_item", "item_type", "item_id"),
        Index("ix_mod_queue_moderator_id", "moderator_id"),
    )

    item_type: Mapped[str] = mapped_column(String(20), nullable=False)
    item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    moderator_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    moderator: Mapped["User | None"] = relationship(
        back_populates="moderation_actions", lazy="joined"
    )
