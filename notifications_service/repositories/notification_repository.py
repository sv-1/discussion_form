"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from notifications_service.models.events import NotificationCreate
from notifications_service.models.notification import Notification


class NotificationRepository:
    """
    NotificationRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_many(self, rows: Sequence[NotificationCreate]) -> list[Notification]:
        """
        Create many.

        Args:
            rows: Rows.

        Returns:
            list[Notification]: Result of the operation.

        Example:
            >>> create_many(...)
        """
        entities: list[Notification] = []
        for row in rows:
            entity = Notification(
                user_id=row.user_id,
                type=row.type,
                content=row.content,
                link=row.link,
            )
            self.session.add(entity)
            entities.append(entity)

        self.session.flush()
        for entity in entities:
            self.session.refresh(entity)
        return entities

    def get_all(self, user_id: str, *, limit: int = 50) -> list[Notification]:
        """
        Get all.

        Args:
            user_id: User id.
            limit: Limit.

        Returns:
            list[Notification]: Result of the operation.

        Example:
            >>> get_all(...)
        """
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def count_unread(self, user_id: str) -> int:
        """
        Count unread.

        Args:
            user_id: User id.

        Returns:
            int: Result of the operation.

        Example:
            >>> count_unread(...)
        """
        stmt = select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        return int(self.session.execute(stmt).scalar() or 0)

    def mark_read(self, notification_id: str) -> Notification | None:
        """
        Mark read.

        Args:
            notification_id: Notification id.

        Returns:
            Notification | None: Result of the operation.

        Example:
            >>> mark_read(...)
        """
        notification = self.session.get(Notification, notification_id)
        if notification is None:
            return None
        notification.is_read = True
        self.session.flush()
        self.session.refresh(notification)
        return notification

    def get_by_id(self, notification_id: str) -> Notification | None:
        """
        Get by id.

        Args:
            notification_id: Notification id.

        Returns:
            Notification | None: Result of the operation.

        Example:
            >>> get_by_id(...)
        """
        return self.session.get(Notification, notification_id)

    def mark_all_read(self, user_id: str) -> int:
        """
        Mark all read.

        Args:
            user_id: User id.

        Returns:
            int: Result of the operation.

        Example:
            >>> mark_all_read(...)
        """
        stmt = (
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True)
        )
        result = self.session.execute(stmt)
        self.session.flush()
        return int(result.rowcount or 0)
