"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.user_role import UserRole


class Role(UUIDPrimaryKeyMixin, Base):
    """
    Role.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "roles"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_roles_name_not_blank"),
        Index("ix_roles_name", "name"),
    )

    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    user_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="role",
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    users: Mapped[list["User"]] = relationship(
        secondary="user_roles",
        primaryjoin="Role.id == UserRole.role_id",
        secondaryjoin="User.id == UserRole.user_id",
        lazy="selectin",
        viewonly=True,
        back_populates="roles",
    )
