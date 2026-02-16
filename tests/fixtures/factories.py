from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.models.comment import Comment
from app.models.role import Role
from app.models.thread import Thread
from app.models.user import User


def build_role(
    *,
    name: str = "member",
    description: str = "Role description",
    role_id: UUID | None = None,
) -> Role:
    role = Role(name=name, description=description)
    role.id = role_id or uuid4()
    return role


def build_user(
    *,
    email: str = "user@example.com",
    password_hash: str = "x" * 32,
    name: str | None = "Test User",
    user_id: UUID | None = None,
    is_active: bool = True,
    roles: list[Role] | None = None,
) -> User:
    user = User(
        email=email, password_hash=password_hash, name=name, is_active=is_active
    )
    user.id = user_id or uuid4()
    user.roles = roles or []
    return user


def build_thread(
    *,
    title: str = "Thread title",
    description: str = "Thread description",
    author_id: UUID | None = None,
    thread_id: UUID | None = None,
    is_deleted: bool = False,
) -> Thread:
    thread = Thread(
        title=title,
        description=description,
        author_id=author_id or uuid4(),
        is_deleted=is_deleted,
    )
    thread.id = thread_id or uuid4()
    return thread


def build_comment(
    *,
    thread_id: UUID | None = None,
    parent_comment_id: UUID | None = None,
    author: User | None = None,
    author_id: UUID | None = None,
    content: str = "Comment body",
    depth: int = 0,
    comment_id: UUID | None = None,
) -> Comment:
    resolved_author = author or build_user(user_id=author_id or uuid4())
    comment = Comment(
        thread_id=thread_id or uuid4(),
        parent_comment_id=parent_comment_id,
        author_id=resolved_author.id,
        content=content,
        depth=depth,
    )
    comment.id = comment_id or uuid4()
    comment.author = resolved_author
    now = datetime.now(timezone.utc)
    comment.created_at = now
    comment.updated_at = now
    return comment
