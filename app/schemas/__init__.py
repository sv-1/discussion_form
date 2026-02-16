"""
Pydantic schema models for request and response contracts.
"""

from app.schemas.admin import (
    AdminUserListResponse,
    AdminUserResponse,
    RoleInfoResponse,
    UserRoleAssignmentResponse,
)
from app.schemas.auth import Token
from app.schemas.comment import (
    CommentCreateRequest,
    CommentResponse,
    CommentTreeResponse,
)
from app.schemas.common import ErrorResponse
from app.schemas.moderator import ModeratorQueueListResponse, ModeratorStatsResponse
from app.schemas.search import SearchThreadResult, SearchThreadsResponse
from app.schemas.thread import (
    ThreadCreate,
    ThreadDetailResponse,
    ThreadListResponse,
    ThreadRead,
)
from app.schemas.user import UserProfileResponse, UserProfileUpdateRequest, UserRead

__all__ = [
    "AdminUserListResponse",
    "AdminUserResponse",
    "RoleInfoResponse",
    "UserRoleAssignmentResponse",
    "ModeratorQueueListResponse",
    "ModeratorStatsResponse",
    "Token",
    "UserProfileResponse",
    "UserProfileUpdateRequest",
    "UserRead",
    "ErrorResponse",
    "ThreadCreate",
    "ThreadRead",
    "ThreadListResponse",
    "ThreadDetailResponse",
    "CommentCreateRequest",
    "CommentResponse",
    "CommentTreeResponse",
    "SearchThreadsResponse",
    "SearchThreadResult",
]
