"""
Notification microservice implementation components.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from notifications_service.models.events import NotificationCreate, NotificationEvent
from notifications_service.repositories import UserLookupRepository


class NotificationHandler(ABC):
    """
    NotificationHandler.

    This class encapsulates related behavior for its module layer.
    """

    @abstractmethod
    def can_handle(self, event: NotificationEvent) -> bool:
        """
        Can handle.

        Args:
            event: Event.

        Returns:
            bool: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> can_handle(...)
        """
        raise NotImplementedError

    @abstractmethod
    def build_notifications(
        self,
        event: NotificationEvent,
        *,
        user_lookup: UserLookupRepository,
    ) -> list[NotificationCreate]:
        """
        Build notifications.

        Args:
            event: Event.
            user_lookup: User lookup.

        Returns:
            list[NotificationCreate]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> build_notifications(...)
        """
        raise NotImplementedError
