from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.models.comment import Comment
from app.models.like import Like
from app.models.moderation_queue import ModerationQueue
from app.models.role import Role
from app.models.thread import Thread
from app.models.thread_tag import ThreadTag
from app.models.user import User
from app.models.user_role import UserRole
from app.repositories.base import BaseRepository, RepositoryError
from app.repositories.comment_repository import CommentRepository
from app.repositories.like_repository import LikeRepository
from app.repositories.moderation_queue_repository import ModerationQueueRepository
from app.repositories.role_repository import RoleRepository
from app.repositories.thread_repository import ThreadRepository
from app.repositories.user_repository import UserRepository


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def db_session() -> MagicMock:
    db = MagicMock()
    scalars_result = MagicMock()
    scalars_result.all.return_value = []
    db.scalars.return_value = scalars_result
    return db


def make_user() -> User:
    return User(email="u@example.com", password_hash="x" * 32, name="User")


def make_thread(author_id=None) -> Thread:
    return Thread(title="Title", description="Desc", author_id=author_id or uuid4())


def make_comment(
    thread_id=None, author_id=None, parent_comment_id=None, depth=0
) -> Comment:
    return Comment(
        thread_id=thread_id or uuid4(),
        author_id=author_id or uuid4(),
        content="Comment",
        parent_comment_id=parent_comment_id,
        depth=depth,
    )


def make_role(name="member") -> Role:
    role = Role(name=name, description="desc")
    role.id = uuid4()
    return role


def make_queue_item(*, status: str = "pending", action: str = "delete") -> ModerationQueue:
    item = ModerationQueue(item_type="comment", item_id=uuid4(), action=action, status=status)
    item.id = uuid4()
    return item


def test_base_repository_get_by_id(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)
    user = make_user()
    db_session.scalar.return_value = user

    result = run(repo.get_by_id(uuid4()))

    assert result is user
    db_session.scalar.assert_called_once()


def test_base_repository_get_by_id_handles_sqla_error(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)
    db_session.scalar.side_effect = SQLAlchemyError("db error")

    with pytest.raises(RepositoryError):
        run(repo.get_by_id(uuid4()))


def test_base_repository_get_all(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)
    users = [make_user(), make_user()]
    db_session.scalars.return_value.all.return_value = users

    result = run(repo.get_all(skip=2, limit=2))

    assert result == users
    db_session.scalars.assert_called_once()


def test_base_repository_get_all_handles_sqla_error(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)
    db_session.scalars.side_effect = SQLAlchemyError("db error")

    with pytest.raises(RepositoryError):
        run(repo.get_all())


def test_base_repository_create_update_delete(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)

    created = run(
        repo.create(
            {
                "email": "new@example.com",
                "password_hash": "y" * 32,
                "name": "New",
            }
        )
    )
    assert isinstance(created, User)
    assert created.email == "new@example.com"
    db_session.add.assert_called_once()
    db_session.flush.assert_called_once()
    db_session.refresh.assert_called_once_with(created)
    db_session.commit.assert_called_once()

    db_session.reset_mock()
    existing = make_user()
    db_session.scalar.return_value = existing
    updated = run(repo.update(uuid4(), {"name": "Updated"}))
    assert updated is existing
    assert existing.name == "Updated"
    db_session.commit.assert_called_once()

    db_session.reset_mock()
    db_session.scalar.return_value = existing
    deleted = run(repo.delete(uuid4()))
    assert deleted is True
    db_session.delete.assert_called_once_with(existing)
    db_session.commit.assert_called_once()


def test_base_repository_update_delete_not_found(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)
    db_session.scalar.return_value = None

    updated = run(repo.update(uuid4(), {"name": "x"}))
    deleted = run(repo.delete(uuid4()))

    assert updated is None
    assert deleted is False
    assert db_session.commit.call_count == 2


def test_base_repository_rollback_on_sqlalchemy_error(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)
    db_session.commit.side_effect = SQLAlchemyError("commit failed")

    with pytest.raises(RepositoryError):
        run(repo.create({"email": "r@example.com", "password_hash": "z" * 32}))

    db_session.rollback.assert_called_once()


def test_base_repository_rollback_on_unexpected_error(db_session: MagicMock) -> None:
    repo = BaseRepository(db_session, User)
    db_session.add.side_effect = RuntimeError("unexpected")

    with pytest.raises(RuntimeError):
        run(repo.create({"email": "r@example.com", "password_hash": "z" * 32}))

    db_session.rollback.assert_called_once()


def test_user_repository_methods(db_session: MagicMock) -> None:
    repo = UserRepository(db_session)
    user = make_user()
    db_session.scalar.return_value = user

    assert run(repo.find_by_email("u@example.com")) is user

    db_session.reset_mock()
    created = run(repo.create_user(email="a@b.com", password_hash="p" * 32, name="A"))
    assert created.email == "a@b.com"
    db_session.commit.assert_called_once()

    repo.update = AsyncMock(return_value=user)
    result = run(repo.update_profile(uuid4(), name="Renamed"))
    assert result is user
    repo.update.assert_awaited_once()

    repo.get_by_id = AsyncMock(return_value=user)
    result_no_payload = run(repo.update_profile(uuid4()))
    assert result_no_payload is user
    repo.get_by_id.assert_awaited_once()


def test_user_repository_find_by_email_handles_error(db_session: MagicMock) -> None:
    repo = UserRepository(db_session)
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.find_by_email("u@example.com"))


def test_user_repository_public_role_search_and_name_paths(
    db_session: MagicMock,
) -> None:
    repo = UserRepository(db_session)
    user = make_user()
    user.id = uuid4()

    db_session.scalar.return_value = user
    assert run(repo.get_public_user_by_id(user.id)) is user

    users = [user]
    db_session.scalars.return_value.all.return_value = users
    assert run(repo.get_users_by_role("member")) == users
    assert run(repo.search_by_name("use", limit=5)) == users
    assert run(repo.find_by_names(["User", "Another"])) == users
    assert run(repo.find_by_names([])) == []


def test_user_repository_public_role_search_and_name_error_paths(
    db_session: MagicMock,
) -> None:
    repo = UserRepository(db_session)

    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_public_user_by_id(uuid4()))

    db_session.reset_mock()
    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_users_by_role("member"))

    db_session.reset_mock()
    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.search_by_name("abc"))

    db_session.reset_mock()
    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.find_by_names(["Alice", "Bob"]))


def test_role_repository_assign_role_paths(db_session: MagicMock) -> None:
    repo = RoleRepository(db_session)
    user_id = uuid4()
    role = make_role("member")

    repo.get_by_name = AsyncMock(return_value=role)
    existing = UserRole(user_id=user_id, role_id=role.id)
    db_session.scalar.return_value = existing
    result_existing = run(repo.assign_role(user_id=user_id, role_name="member"))
    assert result_existing is existing

    db_session.reset_mock()
    repo.get_by_name = AsyncMock(return_value=role)
    db_session.scalar.return_value = None
    result_new = run(
        repo.assign_role(user_id=user_id, role_name="member", assigned_by=uuid4())
    )
    assert isinstance(result_new, UserRole)
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()


def test_role_repository_assign_role_missing_role_rolls_back(
    db_session: MagicMock,
) -> None:
    repo = RoleRepository(db_session)
    repo.get_by_name = AsyncMock(return_value=None)

    with pytest.raises(RepositoryError):
        run(repo.assign_role(user_id=uuid4(), role_name="missing"))

    db_session.rollback.assert_called_once()


def test_thread_repository_methods(db_session: MagicMock) -> None:
    repo = ThreadRepository(db_session)
    threads = [make_thread(), make_thread()]
    db_session.scalars.return_value.all.return_value = threads
    assert run(repo.get_with_pagination(skip=0, limit=10)) == threads
    assert (
        run(repo.get_with_pagination(skip=0, limit=10, include_deleted=True)) == threads
    )
    assert run(repo.search("hello", skip=0, limit=10)) == threads

    thread = make_thread()
    db_session.scalar.return_value = thread
    assert (
        run(repo.get_with_comments(thread.id, include_deleted_comments=False)) is thread
    )
    assert (
        run(repo.get_with_comments(thread.id, include_deleted_comments=True)) is thread
    )


def test_thread_repository_error_paths(db_session: MagicMock) -> None:
    repo = ThreadRepository(db_session)
    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_with_pagination())
    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.search("x"))
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_with_comments(uuid4()))


def test_comment_repository_create_nested_and_soft_delete(
    db_session: MagicMock,
) -> None:
    repo = CommentRepository(db_session)
    thread_id = uuid4()
    author_id = uuid4()

    root = run(
        repo.create_nested(thread_id=thread_id, author_id=author_id, content="root")
    )
    assert root.depth == 0
    db_session.commit.assert_called_once()

    db_session.reset_mock()
    parent = make_comment(thread_id=thread_id, author_id=author_id, depth=2)
    parent.id = uuid4()
    repo.get_by_id = AsyncMock(return_value=parent)
    nested = run(
        repo.create_nested(
            thread_id=thread_id,
            author_id=author_id,
            content="nested",
            parent_comment_id=parent.id,
        )
    )
    assert nested.depth == 3
    assert nested.parent_comment_id == parent.id

    db_session.reset_mock()
    comment = make_comment(thread_id=thread_id, author_id=author_id)
    repo.get_by_id = AsyncMock(return_value=comment)
    assert run(repo.soft_delete(uuid4())) is True
    assert comment.is_deleted is True
    db_session.commit.assert_called_once()

    db_session.reset_mock()
    repo.get_by_id = AsyncMock(return_value=None)
    assert run(repo.soft_delete(uuid4())) is False


def test_comment_repository_create_nested_error_paths(db_session: MagicMock) -> None:
    repo = CommentRepository(db_session)
    thread_id = uuid4()
    author_id = uuid4()

    repo.get_by_id = AsyncMock(return_value=None)
    with pytest.raises(RepositoryError):
        run(
            repo.create_nested(
                thread_id=thread_id,
                author_id=author_id,
                content="x",
                parent_comment_id=uuid4(),
            )
        )
    db_session.rollback.assert_called_once()

    db_session.reset_mock()
    parent = make_comment(thread_id=uuid4(), author_id=author_id, depth=0)
    parent.id = uuid4()
    repo.get_by_id = AsyncMock(return_value=parent)
    with pytest.raises(RepositoryError):
        run(
            repo.create_nested(
                thread_id=thread_id,
                author_id=author_id,
                content="x",
                parent_comment_id=parent.id,
            )
        )
    db_session.rollback.assert_called_once()


def test_comment_repository_get_thread_tree(db_session: MagicMock) -> None:
    repo = CommentRepository(db_session)
    thread_id = uuid4()
    root = make_comment(thread_id=thread_id, depth=0)
    root.id = uuid4()
    child = make_comment(thread_id=thread_id, parent_comment_id=root.id, depth=1)
    child.id = uuid4()
    other_root = make_comment(thread_id=thread_id, depth=0)
    other_root.id = uuid4()

    db_session.scalars.return_value.all.return_value = [root, child, other_root]
    roots = run(repo.get_thread_tree(thread_id))
    assert roots == [root, other_root]

    db_session.scalars.return_value.all.return_value = [root, child, other_root]
    roots_including_deleted = run(repo.get_thread_tree(thread_id, include_deleted=True))
    assert roots_including_deleted == [root, other_root]


def test_comment_repository_get_thread_tree_handles_error(
    db_session: MagicMock,
) -> None:
    repo = CommentRepository(db_session)
    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_thread_tree(uuid4()))


def test_like_repository_methods(db_session: MagicMock) -> None:
    repo = LikeRepository(db_session)
    user_id = uuid4()
    likeable_id = uuid4()

    with pytest.raises(RepositoryError):
        run(
            repo.toggle_like(
                user_id=user_id, likeable_id=likeable_id, likeable_type="bad"
            )
        )

    db_session.scalar.side_effect = [None, 5]
    added = run(
        repo.toggle_like(
            user_id=user_id, likeable_id=likeable_id, likeable_type="thread"
        )
    )
    assert added == {"liked": True, "count": 5}

    db_session.reset_mock()
    existing = Like(user_id=user_id, likeable_id=likeable_id, likeable_type="thread")
    db_session.scalar.side_effect = [existing, 4]
    removed = run(
        repo.toggle_like(
            user_id=user_id, likeable_id=likeable_id, likeable_type="thread"
        )
    )
    assert removed == {"liked": False, "count": 4}
    db_session.delete.assert_called_once_with(existing)

    db_session.reset_mock()
    db_session.scalar.side_effect = None
    db_session.scalar.return_value = None
    assert (
        run(repo.get_like_count(likeable_id=likeable_id, likeable_type="thread")) == 0
    )

    users = [make_user(), make_user()]
    db_session.scalars.return_value.all.return_value = users
    assert (
        run(repo.get_users_who_liked(likeable_id=likeable_id, likeable_type="thread"))
        == users
    )


def test_like_repository_error_paths(db_session: MagicMock) -> None:
    repo = LikeRepository(db_session)
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_like_count(likeable_id=uuid4(), likeable_type="thread"))

    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_users_who_liked(likeable_id=uuid4(), likeable_type="thread"))


def test_thread_repository_create_thread_with_tags_and_deduplicate(
    db_session: MagicMock,
) -> None:
    repo = ThreadRepository(db_session)
    author_id = uuid4()

    created = run(
        repo.create_thread_with_tags(
            title="Thread",
            description="Desc",
            author_id=author_id,
            tags=["python", "fastapi", "python"],
        )
    )

    assert created.author_id == author_id
    added = [call.args[0] for call in db_session.add.call_args_list]
    tag_rows = [obj for obj in added if isinstance(obj, ThreadTag)]
    assert sorted(tag.tag_name for tag in tag_rows) == ["fastapi", "python"]


def test_thread_repository_list_with_like_counts_and_empty_path(
    db_session: MagicMock,
) -> None:
    repo = ThreadRepository(db_session)
    thread_one = make_thread()
    thread_two = make_thread()
    thread_one.id = uuid4()
    thread_two.id = uuid4()

    db_session.scalar.return_value = 2
    db_session.execute.return_value.all.return_value = [(thread_one.id, 3), (thread_two.id, 1)]
    db_session.scalars.return_value.all.return_value = [thread_two, thread_one]

    rows, like_counts, total = run(
        repo.list_with_like_counts(skip=0, limit=10, sort_by="likes", tags=["python"])
    )
    assert [thread.id for thread in rows] == [thread_one.id, thread_two.id]
    assert like_counts == {thread_one.id: 3, thread_two.id: 1}
    assert total == 2

    db_session.reset_mock()
    db_session.scalar.return_value = 0
    db_session.execute.return_value.all.return_value = []
    rows_empty, like_counts_empty, total_empty = run(
        repo.list_with_like_counts(skip=0, limit=10, sort_by="created_at")
    )
    assert rows_empty == []
    assert like_counts_empty == {}
    assert total_empty == 0


def test_thread_repository_get_active_update_and_soft_delete_paths(
    db_session: MagicMock,
) -> None:
    repo = ThreadRepository(db_session)
    thread = make_thread()
    thread.id = uuid4()
    old_tag = ThreadTag(thread_id=thread.id, tag_name="old")
    keep_tag = ThreadTag(thread_id=thread.id, tag_name="keep")
    thread.tags = [old_tag, keep_tag]

    db_session.scalar.return_value = thread
    assert run(repo.get_active_with_author_and_tags(thread.id)) is thread

    db_session.reset_mock()
    db_session.scalar.return_value = thread
    updated = run(
        repo.update_thread_fields_and_tags(
            thread.id,
            title="Updated",
            description=None,
            tags=["keep", "new"],
        )
    )
    assert updated is thread
    assert thread.title == "Updated"
    db_session.delete.assert_called_once_with(old_tag)
    assert any(
        isinstance(call.args[0], ThreadTag) and call.args[0].tag_name == "new"
        for call in db_session.add.call_args_list
    )

    db_session.reset_mock()
    db_session.scalar.return_value = None
    assert (
        run(
            repo.update_thread_fields_and_tags(
                thread.id, title="Nope", description="Nope", tags=[]
            )
        )
        is None
    )

    repo.get_by_id = AsyncMock(return_value=thread)
    thread.is_deleted = False
    assert run(repo.soft_delete_thread(thread.id)) is True

    thread.is_deleted = True
    assert run(repo.soft_delete_thread(thread.id)) is False

    repo.get_by_id = AsyncMock(return_value=None)
    assert run(repo.soft_delete_thread(thread.id)) is False


def test_thread_repository_search_threads_with_filters_and_helpers(
    db_session: MagicMock,
) -> None:
    repo = ThreadRepository(db_session)
    thread = make_thread()
    thread.id = uuid4()

    db_session.bind = MagicMock()
    db_session.bind.dialect.name = "sqlite"
    db_session.scalar.return_value = 1
    db_session.execute.return_value.all.return_value = [
        MagicMock(
            _mapping={
                "thread_id": thread.id,
                "relevance": 0.75,
                "highlight_title": "<mark>Title</mark>",
                "highlight_description": "<mark>Desc</mark>",
            }
        )
    ]
    db_session.scalars.return_value.all.return_value = [thread]

    results, total, is_postgres = run(
        repo.search_threads_with_filters(
            query="title",
            tags=["python"],
            author="user",
            date_from=None,
            date_to=None,
            page=1,
            size=10,
        )
    )
    assert total == 1
    assert is_postgres is False
    assert len(results) == 1
    assert results[0]["thread"].id == thread.id
    assert results[0]["relevance"] == pytest.approx(0.75)

    db_session.bind.dialect.name = "postgresql"
    db_session.execute.return_value.all.return_value = []
    results_empty, total_empty, is_postgres_empty = run(
        repo.search_threads_with_filters(
            query="title",
            tags=[],
            author=None,
            date_from=None,
            date_to=None,
            page=1,
            size=10,
        )
    )
    assert results_empty == []
    assert total_empty == 1
    assert is_postgres_empty is True

    filtered_ids = Thread.__table__.select().with_only_columns(Thread.id).subquery()
    assert repo._build_postgres_search_stmt("abc", filtered_ids) is not None
    assert repo._build_fallback_search_stmt("abc", filtered_ids) is not None
    assert repo._tokenize_query("  python fastapi PYTHON  ") == ["python", "fastapi"]


def test_thread_repository_new_paths_handle_sqlalchemy_errors(db_session: MagicMock) -> None:
    repo = ThreadRepository(db_session)
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.list_with_like_counts(skip=0, limit=5, sort_by="likes"))

    db_session.reset_mock()
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_active_with_author_and_tags(uuid4()))

    db_session.reset_mock()
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(
            repo.search_threads_with_filters(
                query="x",
                tags=[],
                author=None,
                date_from=None,
                date_to=None,
                page=1,
                size=10,
            )
        )


def test_comment_repository_list_update_and_recursive_cte_paths(
    db_session: MagicMock,
) -> None:
    repo = CommentRepository(db_session)
    thread_id = uuid4()
    author = make_user()
    author.id = uuid4()
    comment = make_comment(thread_id=thread_id, author_id=author.id, depth=1)
    comment.id = uuid4()

    db_session.scalars.return_value.all.return_value = [comment]
    assert run(repo.list_for_thread(thread_id)) == [comment]

    repo.get_by_id = AsyncMock(return_value=comment)
    assert run(repo.update_content(comment.id, "updated")) is comment
    assert comment.content == "updated"

    repo.get_by_id = AsyncMock(return_value=None)
    assert run(repo.update_content(comment.id, "x")) is None

    db_session.execute.return_value.all.return_value = [(comment, author, 7)]
    tree = run(repo.get_thread_tree_with_like_counts(thread_id))
    assert len(tree) == 1
    assert tree[0]["id"] == comment.id
    assert tree[0]["author"]["email"] == author.email
    assert tree[0]["like_count"] == 7

    db_session.execute.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_thread_tree_with_like_counts(thread_id))


def test_comment_repository_list_for_thread_handles_error(db_session: MagicMock) -> None:
    repo = CommentRepository(db_session)
    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.list_for_thread(uuid4()))


def test_like_repository_get_like_add_remove_paths(db_session: MagicMock) -> None:
    repo = LikeRepository(db_session)
    user_id = uuid4()
    likeable_id = uuid4()
    like = Like(user_id=user_id, likeable_id=likeable_id, likeable_type="thread")

    db_session.scalar.return_value = like
    assert (
        run(repo.get_like(user_id=user_id, likeable_id=likeable_id, likeable_type="thread"))
        is like
    )

    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_like(user_id=user_id, likeable_id=likeable_id, likeable_type="thread"))

    with pytest.raises(RepositoryError):
        run(repo.add_like_if_absent(user_id=user_id, likeable_id=likeable_id, likeable_type="bad"))

    with pytest.raises(RepositoryError):
        run(repo.remove_like_if_present(user_id=user_id, likeable_id=likeable_id, likeable_type="bad"))

    repo.get_like = AsyncMock(return_value=like)
    assert (
        run(
            repo.add_like_if_absent(
                user_id=user_id, likeable_id=likeable_id, likeable_type="thread"
            )
        )
        is False
    )

    repo.get_like = AsyncMock(return_value=None)
    assert (
        run(
            repo.add_like_if_absent(
                user_id=user_id, likeable_id=likeable_id, likeable_type="thread"
            )
        )
        is True
    )

    repo.get_like = AsyncMock(return_value=None)
    assert (
        run(
            repo.remove_like_if_present(
                user_id=user_id, likeable_id=likeable_id, likeable_type="thread"
            )
        )
        is False
    )

    repo.get_like = AsyncMock(return_value=like)
    assert (
        run(
            repo.remove_like_if_present(
                user_id=user_id, likeable_id=likeable_id, likeable_type="thread"
            )
        )
        is True
    )


def test_user_repository_list_users_with_roles_and_password_hash_paths(
    db_session: MagicMock,
) -> None:
    repo = UserRepository(db_session)
    user = make_user()
    user.id = uuid4()

    repo.update = AsyncMock(return_value=user)
    assert run(repo.update_password_hash(user.id, "x" * 64)) is user
    repo.update.assert_awaited_once_with(user.id, {"password_hash": "x" * 64})

    db_session.scalars.return_value.all.return_value = [user]
    db_session.scalar.return_value = 1
    rows, total = run(
        repo.list_users_with_roles(
            skip=0,
            limit=10,
            email="example",
            name="user",
            role="member",
            is_active=True,
        )
    )
    assert rows == [user]
    assert total == 1

    db_session.scalars.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.list_users_with_roles(skip=0, limit=10))


def test_role_repository_get_by_name_unassign_and_error_paths(
    db_session: MagicMock,
) -> None:
    repo = RoleRepository(db_session)
    role = make_role("admin")
    user_id = uuid4()

    db_session.scalar.return_value = role
    assert run(repo.get_by_name("admin")) is role

    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_by_name("admin"))

    db_session.reset_mock()
    db_session.scalar.side_effect = None
    assignment = UserRole(user_id=user_id, role_id=role.id)
    db_session.scalar.return_value = assignment
    assert run(repo.unassign_role(user_id=user_id, role_id=role.id)) is True
    db_session.delete.assert_called_once_with(assignment)

    db_session.reset_mock()
    db_session.scalar.return_value = None
    assert run(repo.unassign_role(user_id=user_id, role_id=role.id)) is False


def test_moderation_queue_repository_list_review_stats_and_errors(
    db_session: MagicMock,
) -> None:
    repo = ModerationQueueRepository(db_session)
    moderator_id = uuid4()
    pending_item = make_queue_item(status="pending")
    reviewed_item = make_queue_item(status="approved")
    reviewed_item.completed_at = datetime.now(timezone.utc)

    db_session.scalar.return_value = 1
    db_session.scalars.return_value.all.return_value = [pending_item]
    rows, total = run(repo.list_queue(status_filter="pending", skip=0, limit=10))
    assert rows == [pending_item]
    assert total == 1

    repo.get_by_id = AsyncMock(return_value=None)
    assert (
        run(repo.review_item(item_id=uuid4(), moderator_id=moderator_id, reviewed_action="approved"))
        is None
    )

    repo.get_by_id = AsyncMock(return_value=pending_item)
    result = run(
        repo.review_item(
            item_id=pending_item.id,
            moderator_id=moderator_id,
            reviewed_action="approved",
        )
    )
    assert result is pending_item
    assert pending_item.status == "approved"
    assert pending_item.action == "approve"
    assert pending_item.moderator_id == moderator_id

    db_session.scalar.side_effect = [2, 5, 1, reviewed_item.completed_at]
    stats = run(repo.get_stats(moderator_id=moderator_id))
    assert stats["pending_count"] == 2
    assert stats["completed_count"] == 5
    assert stats["reviewed_by_me"] == 1
    assert stats["last_reviewed_at"] == reviewed_item.completed_at

    db_session.reset_mock()
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.list_queue(status_filter="completed", skip=0, limit=10))

    db_session.reset_mock()
    db_session.scalar.side_effect = SQLAlchemyError("db error")
    with pytest.raises(RepositoryError):
        run(repo.get_stats(moderator_id=moderator_id))
