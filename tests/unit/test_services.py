from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    BadRequestException,
    NotFoundException,
    ValidationException,
)
from app.core.security import ACCESS_TOKEN_TYPE, validate_token
from app.schemas.admin import RoleAssignmentRequest
from app.schemas.moderator import (
    ModeratorQueueReviewRequest,
    ModeratorQueueStatus,
    ModeratorReviewAction,
)
from app.services.admin_service import AdminService
from app.services.auth_service import AuthService
from app.services.authorization_service import (
    AuthorizationService,
    Permission,
    RoleName,
)
from app.services.comment_service import CommentService
from app.services.moderator_service import ModeratorService
from app.services.search_service import SearchService
from app.services.thread_service import ThreadService
from app.services.user_service import UserService
from tests.fixtures import build_comment, build_role, build_user


@pytest.mark.parametrize(
    ("roles", "expected_role"),
    [
        (["member"], "member"),
        (["moderator", "member"], "moderator"),
        (["member", "admin"], "admin"),
        ([], None),
    ],
)
def test_auth_service_resolve_highest_role(
    roles: list[str], expected_role: str | None
) -> None:
    service = AuthService(db=MagicMock())
    assert service._resolve_highest_role(roles) == expected_role


def test_auth_service_parse_subject_rejects_invalid_uuid() -> None:
    service = AuthService(db=MagicMock())
    with pytest.raises(AuthenticationException):
        service._parse_subject("not-a-uuid")


def test_auth_service_build_token_pair_adds_role_claims() -> None:
    service = AuthService(db=MagicMock())
    user = build_user(
        email="admin@example.com",
        roles=[build_role(name="member"), build_role(name="admin")],
    )

    payload = service._build_token_pair(user)
    decoded = validate_token(payload["access_token"], expected_type=ACCESS_TOKEN_TYPE)

    assert payload["token_type"] == "bearer"
    assert decoded["sub"] == str(user.id)
    assert decoded["role"] == "admin"
    assert set(decoded["roles"]) == {"member", "admin"}


def test_authorization_service_permission_and_role_hierarchy() -> None:
    authz = AuthorizationService()
    member = build_user(user_id=uuid4(), roles=[build_role(name="member")])
    moderator = build_user(user_id=uuid4(), roles=[build_role(name="moderator")])

    assert authz.has_permission(
        member,
        Permission.EDIT_OWN_THREAD,
        resource_owner_id=member.id,
    )
    assert not authz.has_permission(
        member,
        Permission.EDIT_OWN_THREAD,
        resource_owner_id=uuid4(),
    )
    assert authz.has_permission(moderator, Permission.DELETE_ANY_THREAD)
    assert authz.has_role(moderator, RoleName.MEMBER)


def test_authorization_service_restricts_non_admin_from_editing_admin_roles() -> None:
    authz = AuthorizationService()
    moderator = build_user(roles=[build_role(name="moderator")])
    admin_user = build_user(roles=[build_role(name="admin")])

    with pytest.raises(AuthorizationException):
        authz.ensure_can_manage_target_roles(moderator, admin_user)


def test_authorization_service_allows_admin_to_manage_admin_roles() -> None:
    authz = AuthorizationService()
    admin_actor = build_user(roles=[build_role(name="admin")])
    admin_target = build_user(roles=[build_role(name="admin")])

    authz.ensure_can_manage_target_roles(admin_actor, admin_target)


@pytest.mark.asyncio
async def test_user_service_get_me_not_found() -> None:
    service = UserService(db=MagicMock())
    service.user_repository.get_by_id = AsyncMock(return_value=None)

    with pytest.raises(NotFoundException):
        await service.get_me(uuid4())


@pytest.mark.asyncio
async def test_user_service_update_me_requires_at_least_one_field() -> None:
    service = UserService(db=MagicMock())

    with pytest.raises(BadRequestException):
        await service.update_me(uuid4())


@pytest.mark.asyncio
async def test_user_service_update_me_sanitizes_fields_before_repo_call() -> None:
    service = UserService(db=MagicMock())
    updated_user = build_user(name="Alice")
    service.user_repository.update_profile = AsyncMock(return_value=updated_user)

    user_id = uuid4()
    result = await service.update_me(
        user_id,
        name=" <b>Alice</b> ",
        avatar_url=" https://cdn.example.com/avatar.png ",
        bio=" <script>alert(1)</script> hello ",
    )

    assert result is updated_user
    service.user_repository.update_profile.assert_awaited_once_with(
        user_id,
        name="Alice",
        avatar_url="https://cdn.example.com/avatar.png",
        bio="hello",
    )


def test_search_service_sanitization_and_highlight() -> None:
    service = SearchService(db=MagicMock())

    normalized_tags = service._sanitize_tags(["FastAPI, python", "PYTHON", " redis "])
    assert normalized_tags == ["fastapi", "python", "redis"]

    highlighted = service._highlight_fallback(
        "FastAPI and Redis integration is great",
        "redis",
        max_len=120,
    )
    assert "<mark>Redis</mark>" in highlighted


def test_search_service_rejects_invalid_inputs() -> None:
    service = SearchService(db=MagicMock())

    with pytest.raises(ValidationException):
        service._sanitize_query("   ")
    with pytest.raises(ValidationException):
        service._sanitize_tags(["a" * 70])


def test_thread_service_normalizes_filter_tags() -> None:
    service = ThreadService(
        db=MagicMock(),
        authorization_service=AuthorizationService(),
        event_broker=MagicMock(),
    )

    result = service._normalize_filter_tags(["python, fastapi", "FASTAPI", " redis "])
    assert result == ["python", "fastapi", "redis"]


def test_comment_service_build_tree_creates_nested_structure() -> None:
    service = CommentService(
        db=MagicMock(),
        authorization_service=AuthorizationService(),
        event_broker=MagicMock(),
    )
    author = build_user(email="author@example.com", name="Author")
    root = build_comment(author=author, depth=0)
    child = build_comment(
        author=author,
        thread_id=root.thread_id,
        parent_comment_id=root.id,
        depth=1,
    )
    rows = [
        {
            "id": root.id,
            "thread_id": root.thread_id,
            "parent_comment_id": None,
            "author_id": root.author_id,
            "content": root.content,
            "depth": root.depth,
            "created_at": root.created_at,
            "updated_at": root.updated_at,
            "like_count": 2,
            "author": {
                "email": author.email,
                "name": author.name,
                "avatar_url": author.avatar_url,
            },
        },
        {
            "id": child.id,
            "thread_id": child.thread_id,
            "parent_comment_id": child.parent_comment_id,
            "author_id": child.author_id,
            "content": child.content,
            "depth": child.depth,
            "created_at": child.created_at,
            "updated_at": child.updated_at,
            "like_count": 0,
            "author": {
                "email": author.email,
                "name": author.name,
                "avatar_url": author.avatar_url,
            },
        },
    ]

    tree = service._build_tree(rows)
    assert len(tree) == 1
    assert tree[0].id == str(root.id)
    assert len(tree[0].replies) == 1
    assert tree[0].replies[0].id == str(child.id)


@pytest.mark.asyncio
async def test_admin_service_assign_role_success() -> None:
    authz = MagicMock()
    service = AdminService(db=MagicMock(), authorization_service=authz)
    target_user = build_user(email="target@example.com")
    current_admin = build_user(
        email="admin@example.com", roles=[build_role(name="admin")]
    )
    role = build_role(name="member", description="Community member")
    now = datetime.now(timezone.utc)
    assignment = SimpleNamespace(
        user_id=target_user.id,
        role_id=role.id,
        assigned_at=now,
        assigned_by=current_admin.id,
    )

    service.user_repository.get_by_id = AsyncMock(return_value=target_user)
    service.role_repository.get_by_name = AsyncMock(return_value=role)
    service.role_repository.assign_role = AsyncMock(return_value=assignment)

    response = await service.assign_role_to_user(
        user_id=target_user.id,
        payload=RoleAssignmentRequest(role_name="member"),
        current_user=current_admin,
    )

    authz.ensure_can_manage_target_roles.assert_called_once_with(
        current_admin, target_user
    )
    assert response.user_id == str(target_user.id)
    assert response.role.name == "member"


@pytest.mark.asyncio
async def test_admin_service_assign_role_role_not_found() -> None:
    service = AdminService(db=MagicMock(), authorization_service=MagicMock())
    target_user = build_user()
    service.user_repository.get_by_id = AsyncMock(return_value=target_user)
    service.role_repository.get_by_name = AsyncMock(return_value=None)

    with pytest.raises(NotFoundException):
        await service.assign_role_to_user(
            user_id=target_user.id,
            payload=RoleAssignmentRequest(role_name="missing_role"),
            current_user=build_user(roles=[build_role(name="admin")]),
        )


@pytest.mark.asyncio
async def test_moderator_service_review_queue_item_status_checks() -> None:
    service = ModeratorService(db=MagicMock(), authorization_service=MagicMock())
    moderator = build_user(roles=[build_role(name="moderator")])
    payload = ModeratorQueueReviewRequest(action=ModeratorReviewAction.APPROVED)

    service.queue_repository.get_by_id = AsyncMock(return_value=None)
    with pytest.raises(NotFoundException):
        await service.review_queue_item(
            item_id=uuid4(), payload=payload, current_user=moderator
        )

    completed_item = SimpleNamespace(status="completed")
    service.queue_repository.get_by_id = AsyncMock(return_value=completed_item)
    with pytest.raises(BadRequestException):
        await service.review_queue_item(
            item_id=uuid4(), payload=payload, current_user=moderator
        )


@pytest.mark.asyncio
async def test_moderator_service_review_and_stats_success() -> None:
    authz = MagicMock()
    service = ModeratorService(db=MagicMock(), authorization_service=authz)
    moderator = build_user(roles=[build_role(name="moderator")])
    payload = ModeratorQueueReviewRequest(action=ModeratorReviewAction.DELETED)
    now = datetime.now(timezone.utc)
    item_id = uuid4()
    target_id = uuid4()

    pending_item = SimpleNamespace(
        id=item_id,
        item_type="comment",
        item_id=target_id,
        action="review",
        status="pending",
        moderator_id=None,
        created_at=now,
        completed_at=None,
    )
    reviewed_item = SimpleNamespace(
        id=item_id,
        item_type="comment",
        item_id=target_id,
        action="deleted",
        status="completed",
        moderator_id=moderator.id,
        created_at=now,
        completed_at=now,
    )
    service.queue_repository.get_by_id = AsyncMock(return_value=pending_item)
    service.queue_repository.review_item = AsyncMock(return_value=reviewed_item)
    service.queue_repository.get_stats = AsyncMock(
        return_value={
            "pending_count": 1,
            "completed_count": 2,
            "reviewed_by_me": 2,
            "last_reviewed_at": now,
        }
    )

    reviewed = await service.review_queue_item(
        item_id=item_id, payload=payload, current_user=moderator
    )
    stats = await service.get_stats(current_user=moderator)

    authz.ensure_role.assert_called()
    assert reviewed.status == ModeratorQueueStatus.COMPLETED
    assert reviewed.action == ModeratorReviewAction.DELETED.value
    assert stats.pending_count == 1
    assert stats.completed_count == 2
