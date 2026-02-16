"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SearchThreadAuthor(BaseModel):
    """
    SearchThreadAuthor.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    email: str
    name: str | None = None


class SearchThreadResult(BaseModel):
    """
    SearchThreadResult.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    title: str
    description: str
    author: SearchThreadAuthor
    tags: list[str]
    created_at: datetime
    relevance: float
    highlight_title: str
    highlight_description: str


class SearchThreadsResponse(BaseModel):
    """
    SearchThreadsResponse.

    This class encapsulates related behavior for its module layer.
    """

    query: str
    page: int
    size: int
    total: int
    items: list[SearchThreadResult]
