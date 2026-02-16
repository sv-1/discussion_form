"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations


def build_thread_link(
    *, thread_id: str | None, comment_id: str | None = None
) -> str | None:
    """
    Build thread link.

    Args:
        thread_id: Thread id.
        comment_id: Comment id.

    Returns:
        str | None: Result of the operation.

    Example:
        >>> build_thread_link(...)
    """
    if not thread_id:
        return None
    if comment_id:
        return f"/threads/{thread_id}#comment-{comment_id}"
    return f"/threads/{thread_id}"
