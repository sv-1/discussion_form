from __future__ import annotations

from unittest.mock import MagicMock

from notifications_service.handlers.factory import NotificationHandlerFactory
from notifications_service.handlers.thread_created_handler import (
    ThreadCreatedNotificationHandler,
)
from notifications_service.handlers.thread_comment_handler import (
    ThreadCommentNotificationHandler,
)
from notifications_service.models.events import NotificationEvent


def _event(
    *,
    name: str,
    actor_id: str,
    thread_id: str = "thread-1",
    payload: dict | None = None,
) -> NotificationEvent:
    return NotificationEvent(
        id="event-1",
        name=name,
        actor_id=actor_id,
        thread_id=thread_id,
        payload=payload or {},
        causation_id=None,
    )


def test_thread_comment_handler_creates_notification_for_thread_owner() -> None:
    handler = ThreadCommentNotificationHandler()
    event = _event(
        name="comment.created",
        actor_id="user-commenter",
        payload={
            "thread_owner_id": "user-owner",
            "comment_id": "comment-1",
            "notification_message": "Someone commented on your thread",
            "link": "/threads/thread-1#comment-comment-1",
        },
    )

    rows = handler.build_notifications(event, user_lookup=MagicMock())

    assert len(rows) == 1
    assert rows[0].user_id == "user-owner"
    assert rows[0].type == "comment_created"
    assert rows[0].content == "Someone commented on your thread"


def test_thread_comment_handler_skips_self_notifications_and_deduplicates() -> None:
    handler = ThreadCommentNotificationHandler()
    event = _event(
        name="comment.created",
        actor_id="user-owner",
        payload={
            "thread_owner_id": "user-owner",
            "notify_user_ids": ["user-owner", "user-owner", "another-user"],
            "comment_id": "comment-1",
        },
    )

    rows = handler.build_notifications(event, user_lookup=MagicMock())

    assert len(rows) == 1
    assert rows[0].user_id == "another-user"


def test_notification_factory_resolves_comment_created_handler() -> None:
    factory = NotificationHandlerFactory()
    event = _event(
        name="comment.created",
        actor_id="actor-1",
        payload={"thread_owner_id": "owner-1"},
    )

    handlers = factory.resolve_all(event)
    assert any(
        isinstance(handler, ThreadCommentNotificationHandler) for handler in handlers
    )


def test_thread_created_handler_creates_notifications_for_moderators_and_admins() -> None:
    handler = ThreadCreatedNotificationHandler()
    event = _event(
        name="thread.created",
        actor_id="thread-author",
        payload={
            "notify_user_ids": [
                "mod-1",
                "admin-1",
                "thread-author",
                "mod-1",
            ],
            "notification_message": "New thread posted",
            "link": "/threads/thread-1",
        },
    )

    rows = handler.build_notifications(event, user_lookup=MagicMock())

    assert len(rows) == 2
    assert sorted([row.user_id for row in rows]) == ["admin-1", "mod-1"]
    assert all(row.type == "new_thread" for row in rows)
