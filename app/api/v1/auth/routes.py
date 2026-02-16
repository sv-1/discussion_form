"""
HTTP route handlers for the auth API module.
"""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.dependencies import get_auth_service
from app.schemas.auth import (
    EmailVerificationConfirmRequest,
    EmailVerificationTokenRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    PasswordResetTokenRequest,
    Token,
    TokenRefreshRequest,
    TokenValueResponse,
    TokenWithUser,
    UserInTokenResponse,
    UserRegisterRequest,
)
from app.schemas.common import ErrorResponse
from app.services.auth_service import AuthService

router = APIRouter()

ERROR_RESPONSES = {
    400: {
        "model": ErrorResponse,
        "description": "Bad request",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "bad_request",
                        "message": "Bad request",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                    }
                }
            }
        },
    },
    401: {
        "model": ErrorResponse,
        "description": "Unauthorized",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "authentication_error",
                        "message": "Invalid email or password",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                    }
                }
            }
        },
    },
    404: {
        "model": ErrorResponse,
        "description": "Resource not found",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "not_found",
                        "message": "Resource not found",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                    }
                }
            }
        },
    },
    422: {
        "model": ErrorResponse,
        "description": "Validation error",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "validation_error",
                        "message": "Validation error",
                        "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
                        "details": [
                            {
                                "loc": ["body", "email"],
                                "msg": "value is not a valid email address",
                            }
                        ],
                    }
                }
            }
        },
    },
}


def _user_to_token_response(user: object) -> UserInTokenResponse:
    created_at = getattr(user, "created_at", None)
    updated_at = getattr(user, "updated_at", None)
    roles_rel = getattr(user, "roles", [])
    role_names = [r.name for r in roles_rel] if roles_rel else []
    return UserInTokenResponse(
        id=str(getattr(user, "id", "")),
        email=getattr(user, "email", ""),
        name=getattr(user, "name", None),
        avatar_url=getattr(user, "avatar_url", None),
        bio=getattr(user, "bio", None),
        is_active=getattr(user, "is_active", True),
        created_at=created_at.isoformat() if created_at else "",
        updated_at=updated_at.isoformat() if updated_at else "",
        roles=role_names,
    )


@router.post(
    "/register",
    response_model=TokenWithUser,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
    summary="Register User",
    description=(
        "Creates a new user account and immediately returns auth tokens with user data, "
        "eliminating the need for a separate login call."
    ),
)
async def register_user(
    payload: UserRegisterRequest = Body(
        ...,
        examples=[
            {
                "email": "sagar@example.com",
                "password": "StrongPass1!",
                "name": "Sagar Vashist",
            },
        ],
    ),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenWithUser:
    """
    Register user.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        TokenWithUser: Tokens plus user data.

    Example:
        >>> await register_user(...)
    """
    result = await auth_service.register_and_login(
        email=payload.email,
        password=payload.password,
        name=payload.name,
    )
    return TokenWithUser(
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        token_type=result.get("token_type", "bearer"),
        user=_user_to_token_response(result["user"]),
    )


@router.post(
    "/login",
    response_model=TokenWithUser,
    responses=ERROR_RESPONSES,
    summary="Login User",
    description=(
        "OAuth2 password flow login endpoint. "
        "Accepts `application/x-www-form-urlencoded` with fields `username` and `password`. "
        "Returns tokens and user data to avoid a separate /users/me round-trip."
    ),
)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenWithUser:
    """
    Login.

    Args:
        form_data: Form data.
        auth_service: Auth service.

    Returns:
        TokenWithUser: Tokens plus user data.

    Example:
        >>> await login(...)
    """
    result = await auth_service.login(
        email=form_data.username.strip().lower(),
        password=form_data.password,
    )
    return TokenWithUser(
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        token_type=result.get("token_type", "bearer"),
        user=_user_to_token_response(result["user"]),
    )


@router.post(
    "/refresh",
    response_model=Token,
    responses=ERROR_RESPONSES,
    summary="Refresh Tokens",
    description="Validates refresh token and returns a new access/refresh token pair.",
)
async def refresh_token(
    payload: TokenRefreshRequest = Body(
        ...,
        examples=[{"refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."}],
    ),
    auth_service: AuthService = Depends(get_auth_service),
) -> Token:
    """
    Refresh token.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        Token: Result of the operation.

    Example:
        >>> await refresh_token(...)
    """
    token_payload = await auth_service.refresh_access_token(
        refresh_token=payload.refresh_token
    )
    return Token(**token_payload)


@router.post(
    "/reset-password-request",
    response_model=TokenValueResponse,
    responses=ERROR_RESPONSES,
    summary="Request Password Reset",
    description="Generates a password-reset token for a valid email account.",
)
async def request_password_reset(
    payload: PasswordResetTokenRequest = Body(
        ...,
        examples=[{"email": "sagar@example.com"}],
    ),
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenValueResponse:
    """
    Request password reset.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        TokenValueResponse: Result of the operation.

    Example:
        >>> await request_password_reset(...)
    """
    token = await auth_service.generate_password_reset_token(email=payload.email)
    # A synthetic token keeps client contract stable while not revealing account existence.
    return TokenValueResponse(token=token or "requested")


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    responses=ERROR_RESPONSES,
    summary="Reset Password",
    description="Resets password using a valid reset token.",
)
async def reset_password(
    payload: PasswordResetConfirmRequest = Body(
        ...,
        examples=[
            {
                "reset_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "new_password": "AnotherStrongPass2@",
            },
        ],
    ),
    auth_service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    """
    Reset password.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        MessageResponse: Result of the operation.

    Example:
        >>> await reset_password(...)
    """
    await auth_service.reset_password(
        reset_token=payload.reset_token, new_password=payload.new_password
    )
    return MessageResponse(message="Password has been reset")


@router.post(
    "/password-reset-token", response_model=TokenValueResponse, include_in_schema=False
)
async def legacy_password_reset_token_endpoint(
    payload: PasswordResetTokenRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenValueResponse:
    """
    Legacy password reset token endpoint.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        TokenValueResponse: Result of the operation.

    Example:
        >>> await legacy_password_reset_token_endpoint(...)
    """
    return await request_password_reset(payload=payload, auth_service=auth_service)


@router.post("/password-reset", response_model=MessageResponse, include_in_schema=False)
async def legacy_password_reset_endpoint(
    payload: PasswordResetConfirmRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    """
    Legacy password reset endpoint.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        MessageResponse: Result of the operation.

    Example:
        >>> await legacy_password_reset_endpoint(...)
    """
    return await reset_password(payload=payload, auth_service=auth_service)


@router.post("/email-verification-token", response_model=TokenValueResponse)
async def generate_email_verification_token(
    payload: EmailVerificationTokenRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenValueResponse:
    """
    Generate email verification token.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        TokenValueResponse: Result of the operation.

    Example:
        >>> await generate_email_verification_token(...)
    """
    token = await auth_service.generate_email_verification_token(email=payload.email)
    return TokenValueResponse(token=token or "requested")


@router.post("/email-verify", response_model=MessageResponse)
async def verify_email_token(
    payload: EmailVerificationConfirmRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    """
    Verify email token.

    Args:
        payload: Payload.
        auth_service: Auth service.

    Returns:
        MessageResponse: Result of the operation.

    Example:
        >>> await verify_email_token(...)
    """
    verification = await auth_service.verify_email_token(
        verification_token=payload.verification_token
    )
    return MessageResponse(message=f"Email verified for user {verification['user_id']}")
