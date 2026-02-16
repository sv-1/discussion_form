"""
Core infrastructure configuration and dependency primitives.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, cast
from uuid import uuid4

import bcrypt
from fastapi.security import OAuth2PasswordBearer
from jose import ExpiredSignatureError, JWTError, jwt

from app.core.config import get_settings
from app.core.exceptions import AuthenticationException
from app.core.logging import get_logger

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login", auto_error=False
)
logger = get_logger(__name__)

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"
PASSWORD_RESET_TOKEN_TYPE = "password_reset"
EMAIL_VERIFICATION_TOKEN_TYPE = "email_verification"


async def hash_password(password: str) -> str:
    """
    Hash password.

    Args:
        password: Password.

    Returns:
        str: Result of the operation.

    Example:
        >>> await hash_password(...)
    """
    password_bytes = password.encode("utf-8")
    hashed = await asyncio.to_thread(bcrypt.hashpw, password_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")


async def get_password_hash(password: str) -> str:
    """
    Get password hash.

    Args:
        password: Password.

    Returns:
        str: Result of the operation.

    Example:
        >>> await get_password_hash(...)
    """
    return await hash_password(password)


async def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password.

    Args:
        plain_password: Plain password.
        hashed_password: Hashed password.

    Returns:
        bool: Result of the operation.

    Example:
        >>> await verify_password(...)
    """
    try:
        return await asyncio.to_thread(
            bcrypt.checkpw,
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except ValueError:
        return False


def _create_token(
    *,
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "typ": token_type,
        "iss": settings.jwt_issuer,
        "iat": now,
        "exp": now + expires_delta,
        "jti": str(uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return cast(
        str,
        jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm),
    )


def create_access_token(
    subject: str, extra_claims: dict[str, Any] | None = None
) -> str:
    """
    Create access token.

    Args:
        subject: Subject.
        extra_claims: Extra claims.

    Returns:
        str: Result of the operation.

    Example:
        >>> create_access_token(...)
    """
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type=ACCESS_TOKEN_TYPE,
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        extra_claims=extra_claims,
    )


def create_refresh_token(
    subject: str, extra_claims: dict[str, Any] | None = None
) -> str:
    """
    Create refresh token.

    Args:
        subject: Subject.
        extra_claims: Extra claims.

    Returns:
        str: Result of the operation.

    Example:
        >>> create_refresh_token(...)
    """
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type=REFRESH_TOKEN_TYPE,
        expires_delta=timedelta(minutes=settings.refresh_token_expire_minutes),
        extra_claims=extra_claims,
    )


def create_password_reset_token(subject: str) -> str:
    """
    Create password reset token.

    Args:
        subject: Subject.

    Returns:
        str: Result of the operation.

    Example:
        >>> create_password_reset_token(...)
    """
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type=PASSWORD_RESET_TOKEN_TYPE,
        expires_delta=timedelta(minutes=settings.password_reset_token_expire_minutes),
    )


def create_email_verification_token(subject: str) -> str:
    """
    Create email verification token.

    Args:
        subject: Subject.

    Returns:
        str: Result of the operation.

    Example:
        >>> create_email_verification_token(...)
    """
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type=EMAIL_VERIFICATION_TOKEN_TYPE,
        expires_delta=timedelta(
            minutes=settings.email_verification_token_expire_minutes
        ),
    )


def validate_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    """
    Validate token.

    Args:
        token: Token.
        expected_type: Expected type.

    Returns:
        dict[str, Any]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> validate_token(...)
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except ExpiredSignatureError as exc:
        logger.warning(
            "JWT validation failed because token is expired",
            extra={"event": "security.jwt.validation_failed", "reason": "expired"},
        )
        raise AuthenticationException("Token has expired") from exc
    except JWTError as exc:
        logger.warning(
            "JWT validation failed because token is invalid",
            extra={"event": "security.jwt.validation_failed", "reason": "invalid"},
        )
        raise AuthenticationException("Invalid token") from exc

    token_type = payload.get("typ")
    subject = payload.get("sub")

    if subject is None:
        logger.warning(
            "JWT validation failed because subject is missing",
            extra={
                "event": "security.jwt.validation_failed",
                "reason": "missing_subject",
            },
        )
        raise AuthenticationException("Token subject is missing")
    if expected_type is not None and token_type != expected_type:
        logger.warning(
            "JWT validation failed because token type is invalid",
            extra={
                "event": "security.jwt.validation_failed",
                "reason": "invalid_type",
                "expected_type": expected_type,
                "actual_type": token_type,
            },
        )
        raise AuthenticationException("Token type is invalid for this operation")

    return cast(dict[str, Any], payload)


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    """
    Decode token.

    Args:
        token: Token.
        expected_type: Expected type.

    Returns:
        dict[str, Any]: Result of the operation.

    Example:
        >>> decode_token(...)
    """
    return validate_token(token, expected_type=expected_type)
