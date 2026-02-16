"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.utils.validators import ReusableValidators


class CommentCreateRequest(BaseModel):
    """
    CommentCreateRequest.

    This class encapsulates related behavior for its module layer.
    """

    content: str = Field(
        min_length=1,
        max_length=5000,
        examples=["This is a detailed comment on the thread topic."],
    )
    parent_comment_id: UUID | None = Field(
        default=None,
        description="Optional parent comment UUID for nested replies.",
    )

    @field_validator("content")
    @classmethod
    def sanitize_content(cls, value: str) -> str:
        """
        Sanitize content.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> sanitize_content(...)
        """
        return ReusableValidators.sanitize_required_text(
            value, field_name="Comment content"
        )


class CommentUpdateRequest(BaseModel):
    """
    CommentUpdateRequest.

    This class encapsulates related behavior for its module layer.
    """

    content: str = Field(min_length=1, max_length=5000)

    @field_validator("content")
    @classmethod
    def sanitize_content(cls, value: str) -> str:
        """
        Sanitize content.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> sanitize_content(...)
        """
        return ReusableValidators.sanitize_required_text(
            value, field_name="Comment content"
        )


class CommentResponse(BaseModel):
    """
    CommentResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    thread_id: str
    parent_comment_id: str | None = None
    author_id: str
    content: str
    depth: int
    created_at: datetime
    updated_at: datetime
    like_count: int = 0
    author_email: str | None = None
    author_name: str | None = None
    author_avatar_url: str | None = None
    replies: list["CommentResponse"] = Field(default_factory=list)


class CommentTreeResponse(BaseModel):
    """
    CommentTreeResponse.

    This class encapsulates related behavior for its module layer.
    """

    items: list[CommentResponse]


class CommentLikeActionResponse(BaseModel):
    """
    CommentLikeActionResponse.

    This class encapsulates related behavior for its module layer.
    """

    liked: bool
    count: int
