"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.utils.validators import FileUploadValidator, ReusableValidators


class MentionUserResponse(BaseModel):
    """Lightweight user info for @mention autocomplete."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    avatar_url: str | None = None


class PublicUserProfileResponse(BaseModel):
    """
    Public-safe user profile. Does not expose email or account status.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str | None = None
    avatar_url: str | None = None
    bio: str | None = None


class UserProfileResponse(BaseModel):
    """
    UserProfileResponse.

    This class encapsulates related behavior for its module layer.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    name: str | None = None
    avatar_url: str | None = None
    bio: str | None = None
    is_active: bool
    roles: list[str] = []


class UserProfileUpdateRequest(BaseModel):
    """
    UserProfileUpdateRequest.

    This class encapsulates related behavior for its module layer.
    """

    name: str | None = Field(
        default=None,
        max_length=120,
        examples=["Sagar Vashist"],
    )
    avatar_url: str | None = Field(
        default=None,
        max_length=512,
        examples=["https://cdn.example.com/avatars/sagar.png"],
        description="Public image URL. Must be a valid http/https URL.",
    )
    bio: str | None = Field(
        default=None,
        max_length=1000,
        examples=["Building a scalable discussion platform."],
    )

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, value: str | None) -> str | None:
        """
        Sanitize name.

        Args:
            value: Value.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> sanitize_name(...)
        """
        return ReusableValidators.sanitize_optional_text(value)

    @field_validator("bio")
    @classmethod
    def sanitize_bio(cls, value: str | None) -> str | None:
        """
        Sanitize bio.

        Args:
            value: Value.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> sanitize_bio(...)
        """
        return ReusableValidators.sanitize_optional_text(value)

    @field_validator("avatar_url")
    @classmethod
    def validate_avatar_url(cls, value: str | None) -> str | None:
        """
        Validate avatar url.

        Args:
            value: Value.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> validate_avatar_url(...)
        """
        cleaned = ReusableValidators.sanitize_optional_text(value)
        if cleaned is None:
            return None
        return FileUploadValidator.validate_url_image(cleaned)


class UserRead(BaseModel):
    """
    UserRead.

    This class encapsulates related behavior for its module layer.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    name: str | None = None

    @field_validator("email", mode="before")
    @classmethod
    def sanitize_email(cls, value: str) -> str:
        """
        Sanitize email.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> sanitize_email(...)
        """
        return ReusableValidators.validate_email(value)


class UserThreadsResponse(BaseModel):
    """
    Paginated threads authored by a user.
    """

    items: list  # list[ThreadRead] — typed as list to avoid circular import
    page: int
    size: int
    total: int
