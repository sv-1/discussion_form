"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.utils.validators import ReusableValidators


class RoleAssignmentRequest(BaseModel):
    """
    RoleAssignmentRequest.

    This class encapsulates related behavior for its module layer.
    """

    role_id: UUID | None = Field(default=None, description="Role UUID to assign")
    role_name: str | None = Field(
        default=None, min_length=2, max_length=50, description="Role name to assign"
    )

    @model_validator(mode="after")
    def validate_role_identifier(self) -> "RoleAssignmentRequest":
        """
        Validate role identifier.

        Returns:
            'RoleAssignmentRequest': Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> validate_role_identifier(...)
        """
        if self.role_id is None and self.role_name is None:
            raise ValueError("Either role_id or role_name is required")
        if self.role_name is not None:
            cleaned = ReusableValidators.sanitize_optional_text(self.role_name)
            if cleaned is None:
                raise ValueError("role_name cannot be blank")
            self.role_name = ReusableValidators.validate_username(cleaned)
        return self


class RoleInfoResponse(BaseModel):
    """
    RoleInfoResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    name: str
    description: str | None = None


class UserRoleAssignmentResponse(BaseModel):
    """
    UserRoleAssignmentResponse.

    This class encapsulates related behavior for its module layer.
    """

    user_id: str
    role: RoleInfoResponse
    assigned_at: datetime
    assigned_by: str | None = None


class AdminUserResponse(BaseModel):
    """
    AdminUserResponse.

    This class encapsulates related behavior for its module layer.
    """

    id: str
    email: str
    name: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    roles: list[RoleInfoResponse]


class AdminUserListResponse(BaseModel):
    """
    AdminUserListResponse.

    This class encapsulates related behavior for its module layer.
    """

    items: list[AdminUserResponse]
    page: int
    size: int
    total: int
