"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.utils.validators import ReusableValidators


class ThreadSortBy(StrEnum):
    """
    ThreadSortBy.

    This class encapsulates related behavior for its module layer.
    """

    CREATED_AT = "created_at"
    LIKES = "likes"


class ThreadAuthorResponse(BaseModel):
    """
    ThreadAuthorResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    email: str
    name: str | None = None
    avatar_url: str | None = None


class ThreadCommentAuthorResponse(BaseModel):
    """
    ThreadCommentAuthorResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    email: str
    name: str | None = None
    avatar_url: str | None = None


class ThreadCommentTreeResponse(BaseModel):
    """
    ThreadCommentTreeResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    thread_id: str
    parent_comment_id: str | None = None
    author_id: str
    content: str
    depth: int
    like_count: int = 0
    reply_count: int = 0
    is_deleted: bool = False
    created_at: datetime
    updated_at: datetime
    author: ThreadCommentAuthorResponse
    replies: list["ThreadCommentTreeResponse"] = Field(default_factory=list)


class ThreadCreate(BaseModel):
    """
    ThreadCreate.

    This class encapsulates related behavior for its module layer.
    """

    title: str = Field(
        min_length=5,
        max_length=200,
        examples=["How to structure a FastAPI monolith?"],
    )
    description: str = Field(
        min_length=10,
        max_length=5000,
        examples=["I want to design a modular monolith with clear boundaries."],
    )
    tags: list[str] = Field(
        default_factory=list,
        examples=[["fastapi", "architecture", "python"]],
        description="Tag list. You can also pass a comma-separated string.",
    )

    @field_validator("title", "description")
    @classmethod
    def sanitize_content_fields(cls, value: str, info: ValidationInfo) -> str:
        """
        Sanitize content fields.

        Args:
            value: Value.
            info: Info.

        Returns:
            str: Result of the operation.

        Example:
            >>> sanitize_content_fields(...)
        """
        field_name = (info.field_name or "Field").replace("_", " ").capitalize()
        return ReusableValidators.sanitize_required_text(value, field_name=field_name)

    @field_validator("tags", mode="before")
    @classmethod
    def parse_tags(cls, value: list[str] | str | None) -> list[str]:
        """
        Parse tags.

        Args:
            value: Value.

        Returns:
            list[str]: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> parse_tags(...)
        """
        if value is None:
            return []
        if isinstance(value, str):
            raw_tags = value.split(",")
        else:
            raw_tags = []
            for item in value:
                if isinstance(item, str):
                    raw_tags.extend(item.split(","))
                else:
                    raw_tags.append(str(item))

        normalized: list[str] = []
        seen: set[str] = set()
        for tag in raw_tags:
            cleaned = ReusableValidators.sanitize_optional_text(tag)
            if not cleaned:
                continue
            normalized_tag = cleaned.lower().replace(" ", "-")
            if len(normalized_tag) < 2 or len(normalized_tag) > 64:
                raise ValueError("Each tag must be between 2 and 64 characters")
            if normalized_tag in seen:
                continue
            seen.add(normalized_tag)
            normalized.append(normalized_tag)
        return normalized


class ThreadUpdateRequest(BaseModel):
    """
    ThreadUpdateRequest.

    This class encapsulates related behavior for its module layer.
    """

    title: str | None = Field(default=None, min_length=5, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=5000)
    tags: list[str] | None = Field(default=None)

    @field_validator("title", "description")
    @classmethod
    def sanitize_optional_content(cls, value: str | None) -> str | None:
        """
        Sanitize optional content.

        Args:
            value: Value.

        Returns:
            str | None: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> sanitize_optional_content(...)
        """
        if value is None:
            return None
        cleaned = ReusableValidators.sanitize_optional_text(value)
        if not cleaned:
            raise ValueError("Field cannot be empty")
        return cleaned

    @field_validator("tags", mode="before")
    @classmethod
    def parse_tags(cls, value: list[str] | str | None) -> list[str] | None:
        """
        Parse tags.

        Args:
            value: Value.

        Returns:
            list[str] | None: Result of the operation.

        Example:
            >>> parse_tags(...)
        """
        if value is None:
            return None
        return ThreadCreate.parse_tags(value)


class ThreadLikeActionResponse(BaseModel):
    """
    ThreadLikeActionResponse.

    This class encapsulates related behavior for its module layer.
    """

    liked: bool
    count: int


class ThreadLikedUserResponse(BaseModel):
    """
    ThreadLikedUserResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    email: str
    name: str | None = None
    avatar_url: str | None = None


class ThreadLikeUsersPageResponse(BaseModel):
    """
    ThreadLikeUsersPageResponse.

    This class encapsulates related behavior for its module layer.
    """

    items: list[ThreadLikedUserResponse]
    page: int
    size: int
    total: int


class ThreadRead(BaseModel):
    """
    ThreadRead.

    This class encapsulates related behavior for its module layer.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    author: ThreadAuthorResponse
    tags: list[str]
    created_at: datetime
    updated_at: datetime
    like_count: int


class ThreadListResponse(BaseModel):
    """
    ThreadListResponse.

    This class encapsulates related behavior for its module layer.
    """

    items: list[ThreadRead]
    page: int
    size: int
    total: int


class ThreadDetailResponse(BaseModel):
    """
    ThreadDetailResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    title: str
    description: str
    author: ThreadAuthorResponse
    tags: list[str]
    created_at: datetime
    updated_at: datetime
    like_count: int
    liked_by_me: bool
    comments: list[ThreadCommentTreeResponse]
