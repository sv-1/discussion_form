"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from notifications_service.models.base import Base


class NotificationDatabase:
    """
    NotificationDatabase.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, database_url: str) -> None:
        self.engine = create_engine(database_url, future=True, pool_pre_ping=True)
        self._session_factory = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
            class_=Session,
            expire_on_commit=False,
        )

    @property
    def session_factory(self) -> Callable[[], Session]:
        """
        Session factory.

        Returns:
            Callable[[], Session]: Result of the operation.

        Example:
            >>> session_factory(...)
        """
        return self._session_factory

    def create_tables(self) -> None:
        """
        Create tables.

        Returns:
            None.

        Example:
            >>> create_tables(...)
        """
        Base.metadata.create_all(bind=self.engine)

    def dispose(self) -> None:
        """
        Dispose.

        Returns:
            None.

        Example:
            >>> dispose(...)
        """
        self.engine.dispose()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """
        Session scope.

        Returns:
            Generator[Session, None, None]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> session_scope(...)
        """
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


@contextmanager
def session_scope(
    session_factory: Callable[[], Session]
) -> Generator[Session, None, None]:
    """
    Session scope.

    Args:
        session_factory: Session factory.

    Returns:
        Generator[Session, None, None]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> session_scope(...)
    """
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
