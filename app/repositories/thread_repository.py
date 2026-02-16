"""
Repository layer abstractions and implementations.
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any
from uuid import UUID

from sqlalchemy import and_, case, func, literal, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, noload, selectinload, with_loader_criteria

from app.models.comment import Comment
from app.models.like import Like
from app.models.thread import Thread
from app.models.thread_tag import ThreadTag
from app.models.user import User
from app.repositories.base import BaseRepository, RepositoryError


class ThreadRepository(BaseRepository[Thread]):
    """
    ThreadRepository.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(db, Thread)

    async def create_thread_with_tags(
        self,
        *,
        title: str,
        description: str,
        author_id: UUID,
        tags: list[str],
    ) -> Thread:
        """
        Create thread with tags.

        Args:
            title: Thread title.
            description: Thread description.
            author_id: Author id.
            tags: Normalized tags.

        Returns:
            Thread: Created thread.

        Example:
            >>> await create_thread_with_tags(...)
        """
        with self.transaction("create thread with tags"):
            thread = Thread(
                title=title,
                description=description,
                author_id=author_id,
            )
            self.db.add(thread)
            self.db.flush()

            for tag in sorted(set(tags)):
                self.db.add(ThreadTag(thread_id=thread.id, tag_name=tag))

            self.db.flush()
            self.db.refresh(thread)
            return thread

    async def list_with_like_counts(
        self,
        *,
        skip: int,
        limit: int,
        sort_by: str,
        tags: list[str] | None = None,
    ) -> tuple[list[Thread], dict[UUID, int], int]:
        """
        List threads with like counts.

        Args:
            skip: Pagination offset.
            limit: Pagination limit.
            sort_by: Sort key.
            tags: Optional tag filters.

        Returns:
            tuple[list[Thread], dict[UUID, int], int]:
                Ordered threads, like-count map and total count.

        Example:
            >>> await list_with_like_counts(...)
        """
        self.logger.info("Fetching threads with like counts")
        try:
            like_count_subquery = (
                select(
                    Like.likeable_id.label("thread_id"),
                    func.count(Like.id).label("like_count"),
                )
                .where(Like.likeable_type == "thread")
                .group_by(Like.likeable_id)
                .subquery()
            )

            id_stmt = (
                select(
                    Thread.id.label("thread_id"),
                    func.coalesce(like_count_subquery.c.like_count, 0).label(
                        "like_count"
                    ),
                )
                .outerjoin(like_count_subquery, like_count_subquery.c.thread_id == Thread.id)
                .where(Thread.is_deleted.is_(False))
                .group_by(Thread.id, like_count_subquery.c.like_count, Thread.created_at)
            )
            if tags:
                id_stmt = id_stmt.join(ThreadTag, ThreadTag.thread_id == Thread.id).where(
                    ThreadTag.tag_name.in_(tags)
                )
            if sort_by == "likes":
                id_stmt = id_stmt.order_by(
                    func.coalesce(like_count_subquery.c.like_count, 0).desc(),
                    Thread.created_at.desc(),
                )
            else:
                id_stmt = id_stmt.order_by(Thread.created_at.desc())

            total_stmt = select(func.count()).select_from(id_stmt.order_by(None).subquery())
            total = int(self.db.scalar(total_stmt) or 0)

            id_rows = list(self.db.execute(id_stmt.offset(skip).limit(limit)).all())
            if not id_rows:
                return [], {}, total

            thread_ids = [row[0] for row in id_rows]
            like_count_map = {row[0]: int(row[1]) for row in id_rows}

            thread_stmt = (
                select(Thread)
                .options(
                    selectinload(Thread.author),
                    selectinload(Thread.tags),
                    noload(Thread.comments),  # never needed for list views
                )
                .where(Thread.id.in_(thread_ids))
            )
            threads = list(self.db.scalars(thread_stmt).all())
            threads_by_id = {thread.id: thread for thread in threads}
            ordered_threads = [
                threads_by_id[thread_id]
                for thread_id in thread_ids
                if thread_id in threads_by_id
            ]
            return ordered_threads, like_count_map, total
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch threads with like counts")
            raise RepositoryError("Failed to fetch threads with like counts") from exc

    async def list_by_author(
        self,
        *,
        author_id: UUID,
        skip: int,
        limit: int,
    ) -> tuple[list[Thread], dict[UUID, int], int]:
        """
        List threads by a specific author with like counts.

        Args:
            author_id: Author's user id.
            skip: Pagination offset.
            limit: Pagination limit.

        Returns:
            tuple[list[Thread], dict[UUID, int], int]:
                Ordered threads, like-count map and total count.

        Example:
            >>> await list_by_author(...)
        """
        self.logger.info("Fetching threads by author with like counts")
        try:
            like_count_subquery = (
                select(
                    Like.likeable_id.label("thread_id"),
                    func.count(Like.id).label("like_count"),
                )
                .where(Like.likeable_type == "thread")
                .group_by(Like.likeable_id)
                .subquery()
            )

            id_stmt = (
                select(
                    Thread.id.label("thread_id"),
                    func.coalesce(like_count_subquery.c.like_count, 0).label("like_count"),
                )
                .outerjoin(like_count_subquery, like_count_subquery.c.thread_id == Thread.id)
                .where(Thread.author_id == author_id, Thread.is_deleted.is_(False))
                .group_by(Thread.id, like_count_subquery.c.like_count, Thread.created_at)
                .order_by(Thread.created_at.desc())
            )

            total_stmt = select(func.count()).select_from(id_stmt.order_by(None).subquery())
            total = int(self.db.scalar(total_stmt) or 0)

            id_rows = list(self.db.execute(id_stmt.offset(skip).limit(limit)).all())
            if not id_rows:
                return [], {}, total

            thread_ids = [row[0] for row in id_rows]
            like_count_map = {row[0]: int(row[1]) for row in id_rows}

            thread_stmt = (
                select(Thread)
                .options(
                    selectinload(Thread.author),
                    selectinload(Thread.tags),
                    noload(Thread.comments),  # never needed for list views
                )
                .where(Thread.id.in_(thread_ids))
            )
            threads = list(self.db.scalars(thread_stmt).all())
            threads_by_id = {thread.id: thread for thread in threads}
            ordered_threads = [
                threads_by_id[tid] for tid in thread_ids if tid in threads_by_id
            ]
            return ordered_threads, like_count_map, total
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch threads by author")
            raise RepositoryError("Failed to fetch threads by author") from exc

    async def get_active_with_author_and_tags(self, thread_id: UUID) -> Thread | None:
        """
        Get active thread with author and tags.

        Args:
            thread_id: Thread id.

        Returns:
            Thread | None: Result of the operation.

        Example:
            >>> await get_active_with_author_and_tags(...)
        """
        self.logger.info("Fetching active thread with author and tags")
        try:
            stmt = (
                select(Thread)
                .options(
                    selectinload(Thread.author),
                    selectinload(Thread.tags),
                    noload(Thread.comments),
                )
                .where(Thread.id == thread_id, Thread.is_deleted.is_(False))
            )
            return self.db.scalar(stmt)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch active thread")
            raise RepositoryError("Failed to fetch active thread") from exc

    async def update_thread_fields_and_tags(
        self,
        thread_id: UUID,
        *,
        title: str | None,
        description: str | None,
        tags: list[str] | None,
    ) -> Thread | None:
        """
        Update thread fields and tags.

        Args:
            thread_id: Thread id.
            title: Optional new title.
            description: Optional new description.
            tags: Optional replacement tag list.

        Returns:
            Thread | None: Updated thread.

        Example:
            >>> await update_thread_fields_and_tags(...)
        """
        with self.transaction("update thread fields and tags"):
            stmt = (
                select(Thread)
                .options(selectinload(Thread.tags))
                .where(Thread.id == thread_id, Thread.is_deleted.is_(False))
            )
            thread = self.db.scalar(stmt)
            if thread is None:
                return None

            if title is not None:
                thread.title = title
            if description is not None:
                thread.description = description

            if tags is not None:
                new_tags = set(tags)
                current_tags = {tag.tag_name: tag for tag in thread.tags}

                for tag_name, tag_obj in current_tags.items():
                    if tag_name not in new_tags:
                        self.db.delete(tag_obj)

                for tag_name in new_tags:
                    if tag_name not in current_tags:
                        self.db.add(ThreadTag(thread_id=thread.id, tag_name=tag_name))

            self.db.flush()
            self.db.refresh(thread)
            return thread

    async def soft_delete_thread(self, thread_id: UUID) -> bool:
        """
        Soft-delete a thread.

        Args:
            thread_id: Thread id.

        Returns:
            bool: True when record was updated.

        Example:
            >>> await soft_delete_thread(...)
        """
        with self.transaction("soft delete thread"):
            thread = await self.get_by_id(thread_id)
            if thread is None or thread.is_deleted:
                return False
            thread.is_deleted = True
            self.db.flush()
            return True

    async def search_threads_with_filters(
        self,
        *,
        query: str | None,
        tags: list[str],
        author: str | None,
        date_from: date | None,
        date_to: date | None,
        page: int,
        size: int,
    ) -> tuple[list[dict[str, Any]], int, bool]:
        """
        Search threads with filters.

        Args:
            query: Optional sanitized query.
            tags: Sanitized tags.
            author: Sanitized author fragment.
            date_from: Optional start date.
            date_to: Optional end date.
            page: Page number.
            size: Page size.

        Returns:
            tuple[list[dict[str, Any]], int, bool]:
                Ordered result rows, total and postgres indicator.

        Example:
            >>> await search_threads_with_filters(...)
        """
        self.logger.info("Searching threads with filters")
        try:
            filtered_ids_stmt = select(Thread.id).where(Thread.is_deleted.is_(False))
            if tags:
                tag_conditions = [
                    ThreadTag.tag_name.ilike(f"%{tag}%") for tag in tags
                ]
                filtered_ids_stmt = filtered_ids_stmt.join(
                    ThreadTag, ThreadTag.thread_id == Thread.id
                ).where(or_(*tag_conditions))
            if author:
                pattern = f"%{author}%"
                filtered_ids_stmt = filtered_ids_stmt.join(
                    User, User.id == Thread.author_id
                ).where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
            if date_from:
                filtered_ids_stmt = filtered_ids_stmt.where(
                    Thread.created_at >= datetime.combine(date_from, time.min)
                )
            if date_to:
                filtered_ids_stmt = filtered_ids_stmt.where(
                    Thread.created_at <= datetime.combine(date_to, time.max)
                )

            filtered_ids = filtered_ids_stmt.distinct().subquery()
            is_postgres = bool(
                self.db.bind and self.db.bind.dialect.name == "postgresql"
            )

            if query and is_postgres:
                search_stmt = self._build_postgres_search_stmt(query, filtered_ids)
            elif query:
                search_stmt = self._build_fallback_search_stmt(query, filtered_ids)
            else:
                search_stmt = self._build_no_query_search_stmt(filtered_ids)

            total = int(
                self.db.scalar(select(func.count()).select_from(search_stmt.subquery()))
                or 0
            )
            offset = (page - 1) * size
            rows = list(self.db.execute(search_stmt.offset(offset).limit(size)).all())
            if not rows:
                return [], total, is_postgres

            ordered_thread_ids: list[UUID] = []
            search_meta: dict[UUID, dict[str, str | float]] = {}
            for row in rows:
                row_map = row._mapping
                thread_id = row_map["thread_id"]
                ordered_thread_ids.append(thread_id)
                search_meta[thread_id] = {
                    "relevance": float(row_map["relevance"] or 0.0),
                    "highlight_title": str(row_map["highlight_title"] or ""),
                    "highlight_description": str(
                        row_map["highlight_description"] or ""
                    ),
                }

            thread_stmt = (
                select(Thread)
                .options(
                    selectinload(Thread.author),
                    selectinload(Thread.tags),
                    noload(Thread.comments),
                )
                .where(Thread.id.in_(ordered_thread_ids))
            )
            threads = list(self.db.scalars(thread_stmt).all())
            threads_by_id = {thread.id: thread for thread in threads}

            results: list[dict[str, Any]] = []
            for thread_id in ordered_thread_ids:
                thread = threads_by_id.get(thread_id)
                if thread is None:
                    continue
                metadata = search_meta[thread_id]
                results.append(
                    {
                        "thread": thread,
                        "relevance": float(metadata["relevance"]),
                        "highlight_title": str(metadata["highlight_title"]),
                        "highlight_description": str(metadata["highlight_description"]),
                    }
                )

            return results, total, is_postgres
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to search threads with filters")
            raise RepositoryError("Failed to search threads with filters") from exc

    async def get_with_pagination(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
        include_deleted: bool = False,
    ) -> list[Thread]:
        """
        Get with pagination.

        Args:
            skip: Skip.
            limit: Limit.
            include_deleted: Include deleted.

        Returns:
            list[Thread]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_with_pagination(...)
        """
        self.logger.info("Fetching threads with pagination")
        try:
            stmt = (
                select(Thread)
                .options(
                    selectinload(Thread.tags),
                    selectinload(Thread.author),
                    noload(Thread.comments),
                )
                .order_by(Thread.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            if not include_deleted:
                stmt = stmt.where(Thread.is_deleted.is_(False))
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch paginated threads")
            raise RepositoryError("Failed to fetch threads") from exc

    async def search(
        self, query: str, *, skip: int = 0, limit: int = 20
    ) -> list[Thread]:
        """
        Search.

        Args:
            query: Query.
            skip: Skip.
            limit: Limit.

        Returns:
            list[Thread]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await search(...)
        """
        self.logger.info("Searching threads")
        try:
            pattern = f"%{query}%"
            stmt = (
                select(Thread)
                .outerjoin(ThreadTag, ThreadTag.thread_id == Thread.id)
                .where(
                    Thread.is_deleted.is_(False),
                    or_(
                        Thread.title.ilike(pattern),
                        Thread.description.ilike(pattern),
                        ThreadTag.tag_name.ilike(pattern),
                    ),
                )
                .options(selectinload(Thread.tags), selectinload(Thread.author))
                .order_by(Thread.created_at.desc())
                .offset(skip)
                .limit(limit)
                .distinct()
            )
            return list(self.db.scalars(stmt).all())
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to search threads")
            raise RepositoryError("Failed to search threads") from exc

    async def get_with_comments(
        self,
        thread_id: UUID,
        *,
        include_deleted_comments: bool = False,
    ) -> Thread | None:
        """
        Get with comments.

        Args:
            thread_id: Thread id.
            include_deleted_comments: Include deleted comments.

        Returns:
            Thread | None: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await get_with_comments(...)
        """
        self.logger.info("Fetching thread with comments")
        try:
            stmt = (
                select(Thread)
                .where(Thread.id == thread_id)
                .options(
                    selectinload(Thread.author),
                    selectinload(Thread.tags),
                    selectinload(Thread.comments).selectinload(Comment.author),
                    selectinload(Thread.comments).selectinload(Comment.replies),
                )
            )
            if not include_deleted_comments:
                stmt = stmt.options(
                    with_loader_criteria(
                        Comment, Comment.is_deleted.is_(False), include_aliases=True
                    )
                )
            return self.db.scalar(stmt)
        except SQLAlchemyError as exc:
            self.logger.exception("Failed to fetch thread with comments")
            raise RepositoryError("Failed to fetch thread with comments") from exc

    def _build_postgres_search_stmt(self, query: str, filtered_ids: Any) -> Any:
        vector = func.to_tsvector(
            "english",
            func.concat(Thread.title, " ", Thread.description),
        )
        ts_query = func.plainto_tsquery("english", query)
        terms = self._tokenize_query(query)
        if not terms:
            terms = [query]

        partial_match_conditions = []
        partial_rank_bonus: Any = 0.0
        for term in terms:
            pattern = f"%{term}%"
            partial_match_conditions.append(
                or_(Thread.title.ilike(pattern), Thread.description.ilike(pattern))
            )
            partial_rank_bonus = partial_rank_bonus + case(
                (Thread.title.ilike(pattern), 1.0),
                (Thread.description.ilike(pattern), 0.6),
                else_=0.0,
            )

        partial_match = and_(*partial_match_conditions)
        rank = (func.ts_rank(vector, ts_query) + partial_rank_bonus).label("relevance")
        highlight_title = func.ts_headline(
            "english",
            Thread.title,
            ts_query,
            "StartSel=<mark>,StopSel=</mark>,MaxWords=20,MinWords=5",
        ).label("highlight_title")
        highlight_description = func.ts_headline(
            "english",
            Thread.description,
            ts_query,
            "StartSel=<mark>,StopSel=</mark>,MaxWords=35,MinWords=10",
        ).label("highlight_description")

        return (
            select(
                Thread.id.label("thread_id"),
                rank,
                highlight_title,
                highlight_description,
            )
            .join(filtered_ids, filtered_ids.c.id == Thread.id)
            .where(or_(vector.op("@@")(ts_query), partial_match))
            .order_by(rank.desc(), Thread.created_at.desc())
        )

    def _build_fallback_search_stmt(self, query: str, filtered_ids: Any) -> Any:
        terms = self._tokenize_query(query)
        if not terms:
            terms = [query]

        term_conditions = []
        rank_expr: Any = 0.0
        for term in terms:
            pattern = f"%{term}%"
            term_conditions.append(
                or_(Thread.title.ilike(pattern), Thread.description.ilike(pattern))
            )
            rank_expr = rank_expr + case(
                (Thread.title.ilike(pattern), 2.0),
                (Thread.description.ilike(pattern), 1.0),
                else_=0.0,
            )

        rank = rank_expr.label("relevance")
        return (
            select(
                Thread.id.label("thread_id"),
                rank,
                Thread.title.label("highlight_title"),
                Thread.description.label("highlight_description"),
            )
            .join(filtered_ids, filtered_ids.c.id == Thread.id)
            .where(and_(*term_conditions))
            .order_by(rank.desc(), Thread.created_at.desc())
        )

    def _build_no_query_search_stmt(self, filtered_ids: Any) -> Any:
        return (
            select(
                Thread.id.label("thread_id"),
                literal(0.0).label("relevance"),
                Thread.title.label("highlight_title"),
                Thread.description.label("highlight_description"),
            )
            .join(filtered_ids, filtered_ids.c.id == Thread.id)
            .order_by(Thread.created_at.desc())
        )

    def _tokenize_query(self, query: str) -> list[str]:
        tokens: list[str] = []
        seen: set[str] = set()
        for raw in query.split():
            token = raw.strip().lower()
            if not token:
                continue
            if token in seen:
                continue
            seen.add(token)
            tokens.append(token)
        return tokens
