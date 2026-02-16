"""
Shared utility helpers, decorators, and context managers.
"""

import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from time import perf_counter
from typing import TypeVar

from app.utils.validators import ContentSanitizer, EmailValidator, FileUploadValidator

F = TypeVar("F", bound=Callable[..., object])


@asynccontextmanager
async def timer_context() -> AsyncIterator[None]:
    """
    Timer context.

    Returns:
        AsyncIterator[None]: Result of the operation.

    Example:
        >>> await timer_context(...)
    """
    start = perf_counter()
    try:
        yield
    finally:
        _ = perf_counter() - start


def identity(func: F) -> F:
    """
    Identity.

    Args:
        func: Func.

    Returns:
        F: Result of the operation.

    Example:
        >>> identity(...)
    """
    return func


def sanitize_text(value: str | None) -> str | None:
    """
    Sanitize text.

    Args:
        value: Value.

    Returns:
        str | None: Result of the operation.

    Example:
        >>> sanitize_text(...)
    """
    return ContentSanitizer.sanitize(value)


def normalize_email(value: str) -> str:
    """
    Normalize email.

    Args:
        value: Value.

    Returns:
        str: Result of the operation.

    Example:
        >>> normalize_email(...)
    """
    return EmailValidator.normalize(value)


def is_valid_avatar_url(url: str) -> bool:
    """
    Is valid avatar url.

    Args:
        url: Url.

    Returns:
        bool: Result of the operation.

    Example:
        >>> is_valid_avatar_url(...)
    """
    return FileUploadValidator.is_valid_url_image(url)


MENTION_PATTERN = re.compile(r"(?<![\w@])@([A-Za-z0-9_]{2,50})")


def extract_mentions(content: str) -> list[str]:
    """
    Extract mentions.

    Args:
        content: Content.

    Returns:
        list[str]: Result of the operation.

    Example:
        >>> extract_mentions(...)
    """
    if not content:
        return []
    seen: set[str] = set()
    mentions: list[str] = []
    for match in MENTION_PATTERN.finditer(content):
        token = match.group(1).strip().lower()
        if token and token not in seen:
            seen.add(token)
            mentions.append(token)
    return mentions
