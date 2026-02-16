"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.role import Role
    from app.models.user import User


class UserRole(Base):
    """
    UserRole.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "user_roles"
    __table_args__ = (
        UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),
        Index("ix_user_roles_role_id", "role_id"),
        Index("ix_user_roles_assigned_by", "assigned_by"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )
    role_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("roles.id"), primary_key=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )

    user: Mapped["User"] = relationship(
        back_populates="role_assignments",
        lazy="joined",
        foreign_keys=[user_id],
    )
    role: Mapped["Role"] = relationship(
        back_populates="user_assignments", lazy="joined"
    )
    assigned_by_user: Mapped["User | None"] = relationship(
        back_populates="assigned_roles",
        lazy="joined",
        foreign_keys=[assigned_by],
    )
