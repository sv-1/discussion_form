"""
HTTP route handlers for the search API module.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_search_service
from app.schemas.common import ErrorResponse
from app.schemas.search import SearchThreadsResponse
from app.services.search_service import SearchService

router = APIRouter()

ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Bad request"},
    401: {"model": ErrorResponse, "description": "Unauthorized"},
    404: {"model": ErrorResponse, "description": "Resource not found"},
    422: {"model": ErrorResponse, "description": "Validation error"},
}


@router.get(
    "/threads",
    response_model=SearchThreadsResponse,
    responses=ERROR_RESPONSES,
    summary="Search Threads",
    description=(
        "Search threads by keyword using PostgreSQL full-text search (title + description), with "
        "optional tag, author, and date filters. Results are ranked by relevance "
        "and include highlights."
    ),
)
async def search_threads(
    q: str | None = Query(
        default=None,
        min_length=1,
        max_length=200,
        description="Keyword query for full-text/partial content search.",
        examples=["fastapi modular architecture"],
    ),
    tags: list[str] | None = Query(
        default=None,
        description="Tag filters. Repeated params or comma-separated values are supported.",
        examples=["fastapi,python"],
    ),
    author: str | None = Query(
        default=None,
        min_length=1,
        max_length=120,
        description="Filter by author name/email (partial match).",
        examples=["sagar"],
    ),
    date_from: date | None = Query(
        default=None,
        description="Start date filter (inclusive).",
        examples=["2026-01-01"],
    ),
    date_to: date | None = Query(
        default=None,
        description="End date filter (inclusive).",
        examples=["2026-02-11"],
    ),
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    size: int = Query(20, ge=1, le=100, description="Page size."),
    search_service: SearchService = Depends(get_search_service),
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
        search_service: Search service.

    Returns:
        SearchThreadsResponse: Result of the operation.

    Example:
        >>> await search_threads(...)
    """
    return await search_service.search_threads(
        q=q,
        tags=tags,
        author=author,
        date_from=date_from,
        date_to=date_to,
        page=page,
        size=size,
    )
