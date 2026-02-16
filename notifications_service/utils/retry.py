"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


async def with_retry(
    action: Callable[[], Awaitable[T]],
    *,
    max_attempts: int,
    base_delay_seconds: float,
) -> T:
    """
    With retry.

    Args:
        action: Action.
        max_attempts: Max attempts.
        base_delay_seconds: Base delay seconds.

    Returns:
        T: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> await with_retry(...)
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    attempt = 0
    while True:
        attempt += 1
        try:
            return await action()
        except Exception:
            if attempt >= max_attempts:
                raise
            await asyncio.sleep(base_delay_seconds * attempt)
