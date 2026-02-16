"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

import re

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
    results: list[str] = []
    for match in MENTION_PATTERN.finditer(content):
        token = match.group(1).strip().lower()
        if token and token not in seen:
            seen.add(token)
            results.append(token)
    return results
