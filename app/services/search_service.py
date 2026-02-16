"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

import re
from datetime import date
from time import perf_counter

from sqlalchemy.orm import Session

from app.core.exceptions import ValidationException
from app.core.logging import get_logger
from app.repositories.thread_repository import ThreadRepository
from app.schemas.search import (
    SearchThreadAuthor,
    SearchThreadResult,
    SearchThreadsResponse,
)
from app.utils.helpers import sanitize_text


class SearchService:
    """
    SearchService.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        db: Session | None = None,
        thread_repository: ThreadRepository | None = None,
    ) -> None:
        if thread_repository is not None:
            self.thread_repository = thread_repository
        elif db is not None:
            self.thread_repository = ThreadRepository(db)
        else:
            raise ValueError("Either `db` or `thread_repository` must be provided")
        self.logger = get_logger(__name__)

    async def search_threads(
        self,
        *,
        q: str | None,
        tags: list[str] | None,
        author: str | None,
        date_from: date | None,
        date_to: date | None,
        page: int,
        size: int,
    ) -> SearchThreadsResponse:
        """
        Search threads.

        Args:
            q: Optional content query.
            tags: Tags.
            author: Author.
            date_from: Date from.
            date_to: Date to.
            page: Page.
            size: Size.

        Returns:
            SearchThreadsResponse: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await search_threads(...)
        """
        started = perf_counter()
        safe_query = self._sanitize_optional_query(q)
        safe_tags = self._sanitize_tags(tags)
        safe_author = self._sanitize_optional_text(author)

        if not safe_query and not safe_tags and not safe_author:
            raise ValidationException(
                message="Provide at least one search filter: q, tags, or author"
            )

        if date_from and date_to and date_from > date_to:
            raise ValidationException(
                message="date_from cannot be greater than date_to"
            )

        rows, total, is_postgres = (
            await self.thread_repository.search_threads_with_filters(
                query=safe_query,
                tags=safe_tags,
                author=safe_author,
                date_from=date_from,
                date_to=date_to,
                page=page,
                size=size,
            )
        )

        if not rows:
            self._log_search_analytics(
                query=safe_query,
                tags=safe_tags,
                author=safe_author,
                date_from=date_from,
                date_to=date_to,
                page=page,
                size=size,
                total=0,
                started=started,
            )
            return SearchThreadsResponse(
                query=safe_query or "", page=page, size=size, total=0, items=[]
            )

        items: list[SearchThreadResult] = []
        for row in rows:
            thread = row["thread"]
            relevance = float(row["relevance"])

            if is_postgres:
                highlight_title = row["highlight_title"] or thread.title
                highlight_description = (
                    row["highlight_description"] or thread.description
                )
            else:
                if safe_query:
                    highlight_title = self._highlight_fallback(
                        thread.title, safe_query, max_len=200
                    )
                    highlight_description = self._highlight_fallback(
                        thread.description, safe_query, max_len=320
                    )
                else:
                    highlight_title = thread.title
                    highlight_description = thread.description

            items.append(
                SearchThreadResult(
                    id=str(thread.id),
                    title=thread.title,
                    description=thread.description,
                    author=SearchThreadAuthor(
                        id=str(thread.author.id),
                        email=thread.author.email,
                        name=thread.author.name,
                    ),
                    tags=sorted([tag.tag_name for tag in thread.tags]),
                    created_at=thread.created_at,
                    relevance=relevance,
                    highlight_title=str(highlight_title),
                    highlight_description=str(highlight_description),
                )
            )

        self._log_search_analytics(
            query=safe_query,
            tags=safe_tags,
            author=safe_author,
            date_from=date_from,
            date_to=date_to,
            page=page,
            size=size,
            total=total,
            started=started,
        )

        return SearchThreadsResponse(
            query=safe_query or "", page=page, size=size, total=total, items=items
        )

    def _sanitize_optional_query(self, value: str | None) -> str | None:
        cleaned = self._sanitize_optional_text(value)
        if not cleaned:
            return None
        if len(cleaned) > 200:
            cleaned = cleaned[:200]
        return cleaned

    def _sanitize_query(self, value: str) -> str:
        cleaned = self._sanitize_optional_query(value)
        if not cleaned:
            raise ValidationException(message="Search keyword `q` is required")
        return cleaned

    def _sanitize_tags(self, tags: list[str] | None) -> list[str]:
        if not tags:
            return []
        normalized: list[str] = []
        seen: set[str] = set()
        for item in tags:
            for piece in str(item).split(","):
                candidate = self._sanitize_optional_text(piece)
                if not candidate:
                    continue
                tag = candidate.lower().replace(" ", "-")
                if not re.fullmatch(r"[a-z0-9][a-z0-9\-]{0,62}[a-z0-9]?", tag):
                    raise ValidationException(message=f"Invalid tag filter: `{piece}`")
                if tag in seen:
                    continue
                seen.add(tag)
                normalized.append(tag)
        return normalized

    def _sanitize_optional_text(self, value: str | None) -> str | None:
        cleaned = sanitize_text(value)
        if cleaned is None:
            return None
        # Keep letters, numbers, whitespace and safe email/name punctuation.
        cleaned = re.sub(r"[^\w\s@.\-]", " ", cleaned, flags=re.UNICODE)
        cleaned = " ".join(cleaned.split())
        return cleaned or None

    def _highlight_fallback(self, source: str, query: str, *, max_len: int) -> str:
        terms = self._tokenize_query(query)
        if not terms:
            terms = [query]

        lowered_source = source.lower()
        index = min(
            (
                position
                for term in terms
                if (position := lowered_source.find(term.lower())) >= 0
            ),
            default=-1,
        )

        if index < 0:
            snippet = source[:max_len]
            return snippet if len(source) <= max_len else f"{snippet}..."

        start = max(index - 40, 0)
        end = min(index + max(len(term) for term in terms) + 120, len(source))
        snippet = source[start:end]
        highlighted = snippet
        for term in sorted(terms, key=len, reverse=True):
            highlighted = re.sub(
                re.escape(term),
                lambda match: f"<mark>{match.group(0)}</mark>",
                highlighted,
                flags=re.IGNORECASE,
            )
        if start > 0:
            highlighted = f"...{highlighted}"
        if end < len(source):
            highlighted = f"{highlighted}..."
        return highlighted

    def _tokenize_query(self, query: str) -> list[str]:
        tokens: list[str] = []
        seen: set[str] = set()
        for raw in re.split(r"\s+", query):
            token = raw.strip().lower()
            if not token:
                continue
            if token in seen:
                continue
            seen.add(token)
            tokens.append(token)
        return tokens

    def _log_search_analytics(
        self,
        *,
        query: str | None,
        tags: list[str],
        author: str | None,
        date_from: date | None,
        date_to: date | None,
        page: int,
        size: int,
        total: int,
        started: float,
    ) -> None:
        duration_ms = round((perf_counter() - started) * 1000, 3)
        self.logger.info(
            "Thread search executed",
            extra={
                "event": "analytics.search.threads",
                "query": query,
                "tags": tags,
                "author": author,
                "date_from": str(date_from) if date_from else None,
                "date_to": str(date_to) if date_to else None,
                "page": page,
                "size": size,
                "total": total,
                "duration_ms": duration_ms,
            },
        )
