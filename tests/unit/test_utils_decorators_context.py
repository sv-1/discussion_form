from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from app.core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    BaseAPIException,
)
from app.core.security import create_access_token
from app.utils import context as context_utils
from app.utils import decorators as decorators_utils


@pytest.mark.anyio
async def test_require_auth_validates_jwt_and_preserves_metadata() -> None:
    token = create_access_token("user-123")

    @decorators_utils.require_auth()
    async def guarded(token: str, auth_payload: dict) -> str:
        return auth_payload["sub"]

    assert guarded.__name__ == "guarded"
    assert await guarded(token=token) == "user-123"


@pytest.mark.anyio
async def test_require_auth_rejects_missing_token() -> None:
    @decorators_utils.require_auth()
    async def guarded() -> str:
        return "never"

    with pytest.raises(AuthenticationException):
        await guarded()


def test_rate_limit_enforces_calls_within_period() -> None:
    decorators_utils._generic_rate_limits.clear()

    @decorators_utils.rate_limit(
        calls=1, period=60, key_builder=lambda: "rate-limit-key"
    )
    def limited() -> str:
        return "ok"

    assert limited() == "ok"
    with pytest.raises(BaseAPIException) as exc_info:
        limited()
    assert exc_info.value.status_code == 429


def test_cache_result_returns_cached_value() -> None:
    counter = {"count": 0}

    @decorators_utils.cache_result(ttl=30)
    def cached(value: int) -> int:
        counter["count"] += 1
        return value * 2

    assert cached(10) == 20
    assert cached(10) == 20
    assert counter["count"] == 1


def test_retry_retries_until_success() -> None:
    state = {"attempts": 0}

    @decorators_utils.retry(max_attempts=3, delay=0)
    def flaky() -> str:
        state["attempts"] += 1
        if state["attempts"] < 3:
            raise ValueError("try again")
        return "done"

    assert flaky() == "done"
    assert state["attempts"] == 3


@pytest.mark.anyio
async def test_publish_event_decorator_publishes_to_broker() -> None:
    class FakeBroker:
        def __init__(self) -> None:
            self.events = []

        async def publish(self, event) -> None:
            self.events.append(event)

    class Service:
        def __init__(self) -> None:
            self.event_broker = FakeBroker()

        @decorators_utils.publish_event(
            "unit.test.event",
            actor_id_getter=lambda result, *_args, **_kwargs: result["actor_id"],
            payload_getter=lambda result, *_args, **_kwargs: result,
        )
        async def do_work(self) -> dict[str, str]:
            return {"actor_id": "actor-1", "value": "ok"}

    service = Service()
    result = await service.do_work()
    assert result["value"] == "ok"
    assert len(service.event_broker.events) == 1
    assert service.event_broker.events[0].name == "unit.test.event"


def test_validate_ownership_allows_owner_and_blocks_non_owner() -> None:
    @dataclass
    class DummyUser:
        id: UUID

    @decorators_utils.validate_ownership("thread", resource_arg="thread_resource")
    def update_thread(current_user: DummyUser, thread_resource: dict) -> str:
        return "updated"

    owner_id = uuid4()
    assert (
        update_thread(
            current_user=DummyUser(id=owner_id),
            thread_resource={"author_id": str(owner_id)},
        )
        == "updated"
    )

    with pytest.raises(AuthorizationException):
        update_thread(
            current_user=DummyUser(id=uuid4()),
            thread_resource={"author_id": str(owner_id)},
        )


def test_database_session_commits_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeSession:
        def __init__(self) -> None:
            self.committed = False
            self.rolled_back = False
            self.closed = False

        def commit(self) -> None:
            self.committed = True

        def rollback(self) -> None:
            self.rolled_back = True

        def close(self) -> None:
            self.closed = True

    fake_session = FakeSession()
    monkeypatch.setattr(context_utils, "new_session", lambda: fake_session)

    with context_utils.database_session() as session:
        assert session is fake_session

    assert fake_session.committed is True
    assert fake_session.rolled_back is False
    assert fake_session.closed is True


def test_transaction_scope_rolls_back_nested_on_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeNestedTransaction:
        def __init__(self) -> None:
            self.committed = False
            self.rolled_back = False

        def commit(self) -> None:
            self.committed = True

        def rollback(self) -> None:
            self.rolled_back = True

    class FakeSession:
        def __init__(self) -> None:
            self.nested = FakeNestedTransaction()

        def begin_nested(self) -> FakeNestedTransaction:
            return self.nested

    fake_session = FakeSession()

    with pytest.raises(RuntimeError):
        with context_utils.transaction_scope(fake_session):
            raise RuntimeError("fail")

    assert fake_session.nested.rolled_back is True
    assert fake_session.nested.committed is False


def test_redis_connection_opens_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeRedis:
        def __init__(self) -> None:
            self.pinged = False
            self.closed = False

        def ping(self) -> None:
            self.pinged = True

        def close(self) -> None:
            self.closed = True

    fake_redis = FakeRedis()
    monkeypatch.setattr(context_utils, "get_redis_client", lambda: fake_redis)

    with context_utils.redis_connection() as conn:
        assert conn is fake_redis

    assert fake_redis.pinged is True
    assert fake_redis.closed is True


@pytest.mark.anyio
async def test_websocket_connection_uses_manager_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_connection = SimpleNamespace(connection_id="conn-1", user_id="user-1")

    class FakeManager:
        @asynccontextmanager
        async def connection_context(self, **_kwargs):
            yield fake_connection

    monkeypatch.setattr(context_utils, "get_websocket_manager", lambda: FakeManager())

    async with context_utils.websocket_connection(
        websocket=SimpleNamespace(), user_id="user-1"
    ) as connection:
        assert connection is fake_connection


def test_temporary_file_handler_cleans_up_file() -> None:
    file_path = None
    with context_utils.temporary_file_handler(suffix=".tmp") as (file_obj, path):
        file_obj.write(b"hello")
        file_obj.flush()
        file_path = path
        assert path.exists()

    assert file_path is not None
    assert not file_path.exists()
