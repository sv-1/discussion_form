"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.utils.validators import ReusableValidators


class Token(BaseModel):
    """
    Token.

    This class encapsulates related behavior for its module layer.
    """

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenRefreshRequest(BaseModel):
    """
    TokenRefreshRequest.

    This class encapsulates related behavior for its module layer.
    """

    refresh_token: str = Field(examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."])

    @field_validator("refresh_token")
    @classmethod
    def sanitize_refresh_token(cls, value: str) -> str:
        """
        Sanitize refresh token.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> sanitize_refresh_token(...)
        """
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("refresh_token is required")
        return cleaned


class UserRegisterRequest(BaseModel):
    """
    UserRegisterRequest.

    This class encapsulates related behavior for its module layer.
    """

    email: EmailStr = Field(examples=["sagar@example.com"])
    password: str = Field(min_length=8, examples=["StrongPass1!"])
    name: str | None = Field(default=None, max_length=120, examples=["Sagar Vashist"])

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

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        """
        Validate password.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate_password(...)
        """
        return ReusableValidators.validate_password(value)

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


class UserAuthResponse(BaseModel):
    """
    UserAuthResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    email: EmailStr
    name: str | None = None


class UserInTokenResponse(BaseModel):
    """
    Full user data embedded in auth token responses to avoid a separate /users/me round-trip.
    """

    id: str
    email: EmailStr
    name: str | None = None
    avatar_url: str | None = None
    bio: str | None = None
    is_active: bool = True
    created_at: str
    updated_at: str
    roles: list[str] = []


class TokenWithUser(Token):
    """
    Token response that includes user data so the client does not need a separate
    /users/me call after login or registration.
    """

    user: UserInTokenResponse


class PasswordResetTokenRequest(BaseModel):
    """
    PasswordResetTokenRequest.

    This class encapsulates related behavior for its module layer.
    """

    email: EmailStr = Field(examples=["sagar@example.com"])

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


class PasswordResetConfirmRequest(BaseModel):
    """
    PasswordResetConfirmRequest.

    This class encapsulates related behavior for its module layer.
    """

    reset_token: str = Field(examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."])
    new_password: str = Field(min_length=8, examples=["AnotherStrongPass2@"])

    @field_validator("reset_token")
    @classmethod
    def sanitize_reset_token(cls, value: str) -> str:
        """
        Sanitize reset token.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> sanitize_reset_token(...)
        """
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reset_token is required")
        return cleaned

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        """
        Validate new password.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate_new_password(...)
        """
        return ReusableValidators.validate_password(value)


class EmailVerificationTokenRequest(BaseModel):
    """
    EmailVerificationTokenRequest.

    This class encapsulates related behavior for its module layer.
    """

    email: EmailStr = Field(examples=["sagar@example.com"])

    @field_validator("email", mode="before")
    @classmethod
    def sanitize_verification_email(cls, value: str) -> str:
        """
        Sanitize verification email.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> sanitize_verification_email(...)
        """
        return ReusableValidators.validate_email(value)


class EmailVerificationConfirmRequest(BaseModel):
    """
    EmailVerificationConfirmRequest.

    This class encapsulates related behavior for its module layer.
    """

    verification_token: str = Field(
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."]
    )

    @field_validator("verification_token")
    @classmethod
    def sanitize_verification_token(cls, value: str) -> str:
        """
        Sanitize verification token.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> sanitize_verification_token(...)
        """
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("verification_token is required")
        return cleaned


class ChangePasswordRequest(BaseModel):
    """Request body for changing an authenticated user's password."""

    current_password: str = Field(min_length=1, examples=["OldPassword1!"])
    new_password: str = Field(min_length=8, examples=["NewPassword2@"])


class MessageResponse(BaseModel):
    """
    MessageResponse.

    This class encapsulates related behavior for its module layer.
    """

    message: str


class TokenValueResponse(BaseModel):
    """
    TokenValueResponse.

    This class encapsulates related behavior for its module layer.
    """

    token: str
