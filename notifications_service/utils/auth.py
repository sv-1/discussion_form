"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import ExpiredSignatureError, JWTError, jwt

from notifications_service.utils.config import get_settings

ACCESS_TOKEN_TYPE = "access"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def decode_access_token(token: str) -> dict:
    """
    Decode access token.

    Args:
        token: Token.

    Returns:
        dict: Result of the operation.

    Example:
        >>> decode_access_token(...)
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        ) from exc
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        ) from exc

    token_type = str(payload.get("typ") or "").strip()
    if token_type != ACCESS_TOKEN_TYPE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token type is invalid for this operation",
        )

    issuer = str(payload.get("iss") or "").strip()
    if settings.jwt_issuer and issuer and issuer != settings.jwt_issuer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token issuer is invalid",
        )
    return payload


def get_current_user_id(token: str = Depends(oauth2_scheme)) -> str:
    """
    Get current user id.

    Args:
        token: Token.

    Returns:
        str: Result of the operation.

    Example:
        >>> get_current_user_id(...)
    """
    payload = decode_access_token(token)
    subject = str(payload.get("sub") or "").strip()
    if not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject is missing",
        )
    try:
        return str(UUID(subject))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject is malformed",
        ) from exc
