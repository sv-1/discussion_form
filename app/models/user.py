"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.comment import Comment
    from app.models.like import Like
    from app.models.moderation_queue import ModerationQueue
    from app.models.role import Role
    from app.models.thread import Thread
    from app.models.user_role import UserRole


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    User.

    This class encapsulates related behavior for its module layer.
    """

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("length(trim(email)) > 3", name="ck_users_email_not_blank"),
        CheckConstraint(
            "length(password_hash) >= 32", name="ck_users_password_hash_len"
        ),
        CheckConstraint(
            "name IS NULL OR length(trim(name)) > 0", name="ck_users_name_not_blank"
        ),
        Index("ix_users_created_at", "created_at"),
    )

    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default="true", index=True
    )

    # role_assignments and roles are kept selectin because AuthorizationService
    # checks user.roles on every authenticated request.
    role_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        lazy="selectin",
        cascade="all, delete-orphan",
        foreign_keys="UserRole.user_id",
    )
    assigned_roles: Mapped[list["UserRole"]] = relationship(
        back_populates="assigned_by_user",
        lazy="select",  # only loaded in admin context, not on every request
        foreign_keys="UserRole.assigned_by",
    )
    roles: Mapped[list["Role"]] = relationship(
        secondary="user_roles",
        primaryjoin="User.id == UserRole.user_id",
        secondaryjoin="Role.id == UserRole.role_id",
        lazy="selectin",
        viewonly=True,
        back_populates="users",
    )
    # These large collections must never be auto-loaded; use dedicated repo methods.
    threads: Mapped[list["Thread"]] = relationship(
        back_populates="author",
        lazy="select",
        cascade="all, delete-orphan",
    )
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="author",
        lazy="select",
        cascade="all, delete-orphan",
    )
    likes: Mapped[list["Like"]] = relationship(
        back_populates="user",
        lazy="select",
        cascade="all, delete-orphan",
    )
    moderation_actions: Mapped[list["ModerationQueue"]] = relationship(
        back_populates="moderator",
        lazy="select",
    )
