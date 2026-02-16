"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, Generator
from contextlib import asynccontextmanager, contextmanager, suppress
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import IO, Any

from fastapi import WebSocket
from redis import Redis
from sqlalchemy.orm import Session

from app.core.database import new_session
from app.core.logging import get_logger
from app.core.redis_client import get_redis_client
from app.websocket.manager import (
    ManagedConnection,
    WebSocketConnectionManager,
    get_websocket_manager,
)

logger = get_logger(__name__)


@contextmanager
def null_context() -> Generator[None, None, None]:
    """
    Null context.

    Returns:
        Generator[None, None, None]: Result of the operation.

    Example:
        >>> null_context(...)
    """
    yield


@contextmanager
def database_session() -> Generator[Session, None, None]:
    """
    Database session.

    Returns:
        Generator[Session, None, None]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> database_session(...)
    """
    session = new_session()
    try:
        yield session
        session.commit()
        logger.debug(
            "Database session committed", extra={"event": "context.database.commit"}
        )
    except Exception:
        session.rollback()
        logger.exception(
            "Database session rolled back", extra={"event": "context.database.rollback"}
        )
        raise
    finally:
        session.close()
        logger.debug(
            "Database session closed", extra={"event": "context.database.closed"}
        )


@contextmanager
def redis_connection() -> Generator[Redis, None, None]:
    """
    Redis connection.

    Returns:
        Generator[Redis, None, None]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> redis_connection(...)
    """
    redis_client = get_redis_client()
    try:
        redis_client.ping()
        logger.debug("Redis connection opened", extra={"event": "context.redis.open"})
        yield redis_client
    except Exception:
        logger.exception(
            "Redis context failed", extra={"event": "context.redis.failed"}
        )
        raise
    finally:
        with suppress(Exception):
            redis_client_any: Any = redis_client
            redis_client_any.close()
        logger.debug("Redis connection closed", extra={"event": "context.redis.closed"})


@asynccontextmanager
async def websocket_connection(
    *,
    websocket: WebSocket,
    user_id: str,
    initial_rooms: list[str] | None = None,
    manager: WebSocketConnectionManager | None = None,
) -> AsyncGenerator[ManagedConnection, None]:
    """
    Websocket connection.

    Args:
        websocket: Websocket.
        user_id: User id.
        initial_rooms: Initial rooms.
        manager: Manager.

    Returns:
        AsyncGenerator[ManagedConnection, None]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> await websocket_connection(...)
    """
    ws_manager = manager or get_websocket_manager()
    try:
        async with ws_manager.connection_context(
            websocket=websocket,
            user_id=user_id,
            initial_rooms=initial_rooms,
        ) as connection:
            logger.debug(
                "WebSocket connection opened via context manager",
                extra={
                    "event": "context.websocket.open",
                    "connection_id": connection.connection_id,
                    "user_id": connection.user_id,
                },
            )
            yield connection
    except Exception:
        logger.exception(
            "WebSocket context failed", extra={"event": "context.websocket.failed"}
        )
        raise
    finally:
        logger.debug(
            "WebSocket context closed", extra={"event": "context.websocket.closed"}
        )


@contextmanager
def transaction_scope(session: Session | None = None) -> Generator[Session, None, None]:
    """
    Transaction scope.

    Args:
        session: Session.

    Returns:
        Generator[Session, None, None]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> transaction_scope(...)
    """
    if session is None:
        with database_session() as own_session:
            nested = own_session.begin_nested()
            try:
                yield own_session
                nested.commit()
                logger.debug(
                    "Nested transaction committed",
                    extra={"event": "context.transaction.commit"},
                )
            except Exception:
                nested.rollback()
                logger.exception(
                    "Nested transaction rolled back",
                    extra={"event": "context.transaction.rollback"},
                )
                raise
        return

    nested = session.begin_nested()
    try:
        yield session
        nested.commit()
        logger.debug(
            "Nested transaction committed",
            extra={"event": "context.transaction.commit"},
        )
    except Exception:
        nested.rollback()
        logger.exception(
            "Nested transaction rolled back",
            extra={"event": "context.transaction.rollback"},
        )
        raise


@contextmanager
def temporary_file_handler(
    *,
    mode: str = "w+b",
    suffix: str = "",
    prefix: str = "discussion_",
    directory: str | None = None,
) -> Generator[tuple[IO[Any], Path], None, None]:
    """
    Temporary file handler.

    Args:
        mode: Mode.
        suffix: Suffix.
        prefix: Prefix.
        directory: Directory.

    Returns:
        Generator[tuple[IO[Any], Path], None, None]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> temporary_file_handler(...)
    """
    file_obj = NamedTemporaryFile(
        mode=mode, suffix=suffix, prefix=prefix, dir=directory, delete=False
    )
    path = Path(file_obj.name)
    try:
        logger.debug(
            "Temporary file created",
            extra={"event": "context.temp_file.created", "path": str(path)},
        )
        yield file_obj, path
    except Exception:
        logger.exception(
            "Temporary file context failed",
            extra={"event": "context.temp_file.failed", "path": str(path)},
        )
        raise
    finally:
        with suppress(Exception):
            file_obj.close()
        with suppress(Exception):
            if path.exists():
                path.unlink()
        logger.debug(
            "Temporary file cleaned",
            extra={"event": "context.temp_file.cleaned", "path": str(path)},
        )
