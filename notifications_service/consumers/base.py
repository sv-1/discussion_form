"""
Notification microservice implementation components.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable


class EventConsumer(ABC):
    """
    EventConsumer.

    This class encapsulates related behavior for its module layer.
    """

    @abstractmethod
    async def start(self, event_handler: Callable[[str], Awaitable[None]]) -> None:
        """
        Start.

        Args:
            event_handler: Event handler.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await start(...)
        """
        raise NotImplementedError

    @abstractmethod
    async def stop(self) -> None:
        """
        Stop.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await stop(...)
        """
        raise NotImplementedError

    @abstractmethod
    async def is_healthy(self) -> bool:
        """
        Is healthy.

        Returns:
            bool: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await is_healthy(...)
        """
        raise NotImplementedError
