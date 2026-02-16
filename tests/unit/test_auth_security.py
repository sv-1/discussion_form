from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import get_settings
from app.core.exceptions import AuthenticationException
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    create_access_token,
    hash_password,
    validate_token,
    verify_password,
)
from app.services.auth_service import AuthService


async def test_password_hashing_works() -> None:
    password = "StrongPass1!"
    password_hash = await hash_password(password)

    assert password_hash != password
    assert await verify_password(password, password_hash) is True


def test_jwt_generation_works() -> None:
    token = create_access_token("user-123")
    payload = validate_token(token, expected_type=ACCESS_TOKEN_TYPE)

    assert payload["sub"] == "user-123"
    assert payload["typ"] == ACCESS_TOKEN_TYPE
    assert "exp" in payload


def test_expired_token_fails() -> None:
    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": "user-123",
            "typ": ACCESS_TOKEN_TYPE,
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(AuthenticationException):
        validate_token(expired_token, expected_type=ACCESS_TOKEN_TYPE)


async def test_wrong_password_fails() -> None:
    password_hash = await hash_password("CorrectPass1!")
    assert await verify_password("WrongPass1!", password_hash) is False


def test_role_extracted_from_token() -> None:
    token = create_access_token("user-123", extra_claims={"role": "admin"})
    auth_service = AuthService()

    verified = auth_service.verify_access_token(token)

    assert verified["sub"] == "user-123"
    assert verified["role"] == "admin"
