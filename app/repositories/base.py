"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

ModelType = TypeVar("ModelType")


class RepositoryError(RuntimeError):
    """
    RepositoryError.

    This class encapsulates related behavior for its module layer.
    """

    pass


class BaseRepository(Generic[ModelType]):
    """
    BaseRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session, model: type[ModelType]) -> None:
        self.db = db
        self.model = model
        self.logger = logging.getLogger(
            f"{self.__class__.__module__}.{self.__class__.__name__}"
        )

    # Template method hooks: subclasses can override these to customize CRUD
    # behavior while preserving the common transaction/error handling flow.
    def _build_get_by_id_stmt(self, record_id: Any) -> Select[Any]:
        return select(self.model).where(getattr(self.model, "id") == record_id)

    def _build_get_all_stmt(
        self,
        *,
        skip: int,
        limit: int,
        filters: Sequence[Any] | None,
    ) -> Select[Any]:
        stmt: Select[Any] = select(self.model).offset(skip).limit(limit)
        if filters:
            stmt = stmt.where(*filters)
        return stmt

    def _new_instance(self, payload: Mapping[str, Any]) -> ModelType:
        return self.model(**dict(payload))

    def _apply_update_payload(
        self,
        instance: ModelType,
        payload: Mapping[str, Any],
    ) -> None:
        for field, value in payload.items():
            setattr(instance, field, value)

    async def _before_create(self, payload: Mapping[str, Any]) -> None:
        return None

    async def _after_create(self, instance: ModelType) -> None:
        return None

    async def _before_update(self, record_id: Any, payload: Mapping[str, Any]) -> None:
        return None

    async def _after_update(self, instance: ModelType) -> None:
        return None

    async def _before_delete(self, record_id: Any, instance: ModelType) -> None:
        return None

    async def _after_delete(self, record_id: Any) -> None:
        return None

    @contextmanager
    def transaction(self, operation: str) -> Any:
        """
        Transaction.

        Args:
            operation: Operation.

        Returns:
            Any: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> transaction(...)
        """
        try:
            self.logger.info("DB operation started: %s", operation)
            yield self.db
            self.db.commit()
            self.logger.info("DB operation committed: %s", operation)
        except SQLAlchemyError as exc:
            self.db.rollback()
            self.logger.exception("DB operation failed and rolled back: %s", operation)
            raise RepositoryError(f"{operation} failed") from exc
        except Exception:
            self.db.rollback()
            self.logger.exception("Unexpected error in DB operation: %s", operation)
            raise

    async def get_by_id(self, record_id: Any) -> ModelType | None:
        """
        Get by id.

        Args:
            record_id: Record id.

        Returns:
            ModelType | None: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_by_id(...)
        """
        self.logger.info("Fetching %s by id", self.model.__name__)
        try:
            stmt = self._build_get_by_id_stmt(record_id)
            return self.db.scalar(stmt)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch %s by id", self.model.__name__)
            raise RepositoryError(f"Failed to fetch {self.model.__name__}") from exc

    async def get_all(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        filters: Sequence[Any] | None = None,
    ) -> list[ModelType]:
        """
        Get all.

        Args:
            skip: Skip.
            limit: Limit.
            filters: Filters.

        Returns:
            list[ModelType]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_all(...)
        """
        self.logger.info("Fetching %s list", self.model.__name__)
        try:
            stmt = self._build_get_all_stmt(skip=skip, limit=limit, filters=filters)
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch %s list", self.model.__name__)
            raise RepositoryError(
                f"Failed to fetch {self.model.__name__} list"
            ) from exc

    async def create(self, payload: Mapping[str, Any]) -> ModelType:
        """
        Create.

        Args:
            payload: Payload.

        Returns:
            ModelType: Result of the operation.

        Example:
            >>> await create(...)
        """
        with self.transaction(f"create {self.model.__name__}"):
            await self._before_create(payload)
            instance = self._new_instance(payload)
            self.db.add(instance)
            self.db.flush()
            self.db.refresh(instance)
            await self._after_create(instance)
            return instance

    async def update(
        self, record_id: Any, payload: Mapping[str, Any]
    ) -> ModelType | None:
        """
        Update.

        Args:
            record_id: Record id.
            payload: Payload.

        Returns:
            ModelType | None: Result of the operation.

        Example:
            >>> await update(...)
        """
        with self.transaction(f"update {self.model.__name__}"):
            await self._before_update(record_id, payload)
            instance = await self.get_by_id(record_id)
            if instance is None:
                self.logger.warning(
                    "%s not found for update: %s", self.model.__name__, record_id
                )
                return None
            self._apply_update_payload(instance, payload)
            self.db.flush()
            self.db.refresh(instance)
            await self._after_update(instance)
            return instance

    async def delete(self, record_id: Any) -> bool:
        """
        Delete.

        Args:
            record_id: Record id.

        Returns:
            bool: Result of the operation.

        Example:
            >>> await delete(...)
        """
        with self.transaction(f"delete {self.model.__name__}"):
            instance = await self.get_by_id(record_id)
            if instance is None:
                self.logger.warning(
                    "%s not found for delete: %s", self.model.__name__, record_id
                )
                return False
            await self._before_delete(record_id, instance)
            self.db.delete(instance)
            await self._after_delete(record_id)
            return True
