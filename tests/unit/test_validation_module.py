from __future__ import annotations

import pytest

from app.utils.validators import (
    ContentSanitizer,
    EmailValidator,
    FileUploadRules,
    FileUploadValidator,
    PasswordValidator,
    UsernameValidator,
)


def test_email_validator_normalizes_and_validates() -> None:
    assert EmailValidator.validate("  USER@example.com  ") == "user@example.com"


def test_email_validator_rejects_invalid_format() -> None:
    with pytest.raises(ValueError, match="Email format is invalid"):
        EmailValidator.validate("bad-email")


def test_password_validator_enforces_complexity() -> None:
    with pytest.raises(ValueError, match="one uppercase letter"):
        PasswordValidator.validate("weakpass1!")


def test_username_validator_accepts_expected_pattern() -> None:
    assert UsernameValidator.validate("user_name_01") == "user_name_01"


def test_username_validator_rejects_invalid_chars() -> None:
    with pytest.raises(ValueError, match="letters, numbers, and underscore"):
        UsernameValidator.validate("user-name")


def test_content_sanitizer_removes_xss_and_sqli_patterns() -> None:
    raw = " <script>alert(1)</script> hello UNION SELECT * FROM users -- "
    assert ContentSanitizer.sanitize(raw) == "hello * FROM users"


def test_file_upload_validator_accepts_valid_metadata() -> None:
    rules = FileUploadRules(max_size_bytes=1024)
    FileUploadValidator.validate_metadata(
        filename="avatar.png",
        content_type="image/png",
        size_bytes=512,
        rules=rules,
    )


def test_file_upload_validator_rejects_large_file() -> None:
    rules = FileUploadRules(max_size_bytes=100)
    with pytest.raises(ValueError, match="File size exceeds"):
        FileUploadValidator.validate_metadata(
            filename="avatar.png",
            content_type="image/png",
            size_bytes=101,
            rules=rules,
        )
