"""
Data model definitions for persistence and serialization.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


class UUIDPrimaryKeyMixin:
    """
    UUIDPrimaryKeyMixin.

    This class encapsulates related behavior for its module layer.
    """

    @declared_attr.directive
    def id(cls) -> Mapped[UUID]:
        """
        Id.

        Returns:
            Mapped[UUID]: Result of the operation.

        Example:
            >>> id(...)
        """
        return mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)


class CreatedAtMixin:
    """
    CreatedAtMixin.

    This class encapsulates related behavior for its module layer.
    """

    @declared_attr.directive
    def created_at(cls) -> Mapped[datetime]:
        """
        Created at.

        Returns:
            Mapped[datetime]: Result of the operation.

        Example:
            >>> created_at(...)
        """
        return mapped_column(
            DateTime(timezone=True), nullable=False, server_default=func.now()
        )


class TimestampMixin(CreatedAtMixin):
    """
    TimestampMixin.

    This class encapsulates related behavior for its module layer.
    """

    @declared_attr.directive
    def updated_at(cls) -> Mapped[datetime]:
        """
        Updated at.

        Returns:
            Mapped[datetime]: Result of the operation.

        Example:
            >>> updated_at(...)
        """
        return mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
            onupdate=func.now(),
        )


class SoftDeleteMixin:
    """
    SoftDeleteMixin.

    This class encapsulates related behavior for its module layer.
    """

    @declared_attr.directive
    def is_deleted(cls) -> Mapped[bool]:
        """
        Is deleted.

        Returns:
            Mapped[bool]: Result of the operation.

        Example:
            >>> is_deleted(...)
        """
        return mapped_column(
            Boolean, nullable=False, default=False, server_default="false", index=True
        )
