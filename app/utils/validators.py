"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from email.utils import parseaddr
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

from pydantic import EmailStr, TypeAdapter

from app.core.logging import get_logger

logger = get_logger(__name__)
_email_adapter = TypeAdapter(EmailStr)


class ValidationPatterns:
    """
    ValidationPatterns.

    This class encapsulates related behavior for its module layer.
    """

    EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
    USERNAME = re.compile(r"^[A-Za-z0-9_]{3,50}$")
    HAS_UPPER = re.compile(r"[A-Z]")
    HAS_LOWER = re.compile(r"[a-z]")
    HAS_NUMBER = re.compile(r"\d")
    HAS_SPECIAL = re.compile(r"[^A-Za-z0-9]")
    SCRIPT_TAG = re.compile(r"(?is)<\s*script[^>]*>.*?<\s*/\s*script\s*>")
    HTML_TAGS = re.compile(r"(?is)<[^>]+>")
    SQL_KEYWORDS = re.compile(
        (
            r"(?i)\b("
            r"union\s+select|"
            r"select\s+.+\s+from|"
            r"insert\s+into|"
            r"update\s+\w+\s+set|"
            r"delete\s+from|"
            r"drop\s+table|"
            r"alter\s+table|"
            r"or\s+1=1|"
            r"exec(?:ute)?"
            r")\b"
        )
    )
    SQL_COMMENTS = re.compile(r"(--|/\*|\*/)")
    MULTISPACE = re.compile(r"\s+")


class EmailValidator:
    """
    EmailValidator.

    This class encapsulates related behavior for its module layer.
    """

    @classmethod
    def normalize(cls, value: str) -> str:
        """
        Normalize.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> normalize(...)
        """
        return str(value).strip().lower()

    @classmethod
    def validate(cls, value: str) -> str:
        """
        Validate.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate(...)
        """
        normalized = cls.normalize(value)
        if not normalized:
            cls._fail("Email is required", value)
        if not ValidationPatterns.EMAIL.fullmatch(normalized):
            cls._fail("Email format is invalid", normalized)
        parsed_name, parsed_email = parseaddr(normalized)
        if parsed_name or parsed_email != normalized:
            cls._fail("Email format is invalid", normalized)
        try:
            _email_adapter.validate_python(normalized)
        except Exception:
            cls._fail("Email format is invalid", normalized)
        return normalized

    @classmethod
    def _fail(cls, message: str, value: str) -> None:
        logger.warning(
            "Email validation failed",
            extra={
                "event": "validation.email.failed",
                "reason": message,
                "value": value,
            },
        )
        raise ValueError(message)


class PasswordValidator:
    """
    PasswordValidator.

    This class encapsulates related behavior for its module layer.
    """

    @classmethod
    def validate(cls, password: str, *, min_length: int = 8) -> str:
        """
        Validate.

        Args:
            password: Password.
            min_length: Min length.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> validate(...)
        """
        value = str(password)
        errors: list[str] = []
        if len(value) < min_length:
            errors.append(f"at least {min_length} characters")
        if not ValidationPatterns.HAS_UPPER.search(value):
            errors.append("one uppercase letter")
        if not ValidationPatterns.HAS_LOWER.search(value):
            errors.append("one lowercase letter")
        if not ValidationPatterns.HAS_NUMBER.search(value):
            errors.append("one number")
        if not ValidationPatterns.HAS_SPECIAL.search(value):
            errors.append("one special character")
        if errors:
            message = "Password must contain " + ", ".join(errors)
            logger.warning(
                "Password validation failed",
                extra={
                    "event": "validation.password.failed",
                    "reason": message,
                },
            )
            raise ValueError(message)
        return value


class UsernameValidator:
    """
    UsernameValidator.

    This class encapsulates related behavior for its module layer.
    """

    @classmethod
    def validate(cls, username: str) -> str:
        """
        Validate.

        Args:
            username: Username.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate(...)
        """
        value = str(username).strip()
        if not value:
            cls._fail("Username is required")
        if not ValidationPatterns.USERNAME.fullmatch(value):
            cls._fail(
                "Username must be 3-50 chars and contain only letters, numbers, and underscore"
            )
        return value

    @classmethod
    def _fail(cls, message: str) -> None:
        logger.warning(
            "Username validation failed",
            extra={
                "event": "validation.username.failed",
                "reason": message,
            },
        )
        raise ValueError(message)


class ContentSanitizer:
    """
    ContentSanitizer.

    This class encapsulates related behavior for its module layer.
    """

    @classmethod
    def sanitize(cls, value: str | None) -> str | None:
        """
        Sanitize.

        Args:
            value: Value.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> sanitize(...)
        """
        if value is None:
            return None
        text = unescape(str(value)).strip()
        if not text:
            return None
        text = ValidationPatterns.SCRIPT_TAG.sub("", text)
        text = ValidationPatterns.HTML_TAGS.sub("", text)
        text = ValidationPatterns.SQL_KEYWORDS.sub("", text)
        text = ValidationPatterns.SQL_COMMENTS.sub(" ", text)
        text = ValidationPatterns.MULTISPACE.sub(" ", text).strip()
        return text or None

    @classmethod
    def sanitize_required(cls, value: str, *, field_name: str) -> str:
        """
        Sanitize required.

        Args:
            value: Value.
            field_name: Field name.

        Returns:
            str: Result of the operation.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> sanitize_required(...)
        """
        sanitized = cls.sanitize(value)
        if sanitized is None:
            logger.warning(
                "Content sanitization removed all text",
                extra={
                    "event": "validation.content.empty_after_sanitize",
                    "field_name": field_name,
                },
            )
            raise ValueError(f"{field_name} cannot be blank")
        return sanitized


@dataclass(frozen=True)
class FileUploadRules:
    """
    FileUploadRules.

    This class encapsulates related behavior for its module layer.
    """

    max_size_bytes: int = 5 * 1024 * 1024
    allowed_extensions: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".gif", ".webp")
    allowed_content_types: tuple[str, ...] = (
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
    )


class FileUploadValidator:
    """
    FileUploadValidator.

    This class encapsulates related behavior for its module layer.
    """

    @classmethod
    def validate_metadata(
        cls,
        *,
        filename: str,
        content_type: str | None,
        size_bytes: int,
        rules: FileUploadRules = FileUploadRules(),
    ) -> None:
        """
        Validate metadata.

        Args:
            filename: Filename.
            content_type: Content type.
            size_bytes: Size bytes.
            rules: Rules.

        Returns:
            None.

        Example:
            >>> validate_metadata(...)
        """
        ext = Path(filename or "").suffix.lower()
        if ext not in rules.allowed_extensions:
            cls._fail(
                f"File extension must be one of: {', '.join(rules.allowed_extensions)}",
                filename=filename,
                content_type=content_type,
                size_bytes=size_bytes,
            )
        if content_type and content_type.lower() not in rules.allowed_content_types:
            cls._fail(
                f"File content type must be one of: {', '.join(rules.allowed_content_types)}",
                filename=filename,
                content_type=content_type,
                size_bytes=size_bytes,
            )
        if size_bytes > rules.max_size_bytes:
            cls._fail(
                f"File size exceeds maximum of {rules.max_size_bytes} bytes",
                filename=filename,
                content_type=content_type,
                size_bytes=size_bytes,
            )

    @classmethod
    def validate_url_image(
        cls, value: str, *, rules: FileUploadRules = FileUploadRules()
    ) -> str:
        """
        Validate url image.

        Args:
            value: Value.
            rules: Rules.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate_url_image(...)
        """
        url = str(value).strip()
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            cls._fail(
                "Avatar URL must start with http:// or https://",
                filename=url,
                content_type=None,
                size_bytes=0,
            )
        if not parsed.netloc:
            cls._fail(
                "Avatar URL must be a valid URL with a domain",
                filename=url,
                content_type=None,
                size_bytes=0,
            )
        return url

    @classmethod
    def is_valid_url_image(
        cls, value: str, *, rules: FileUploadRules = FileUploadRules()
    ) -> bool:
        """
        Is valid url image.

        Args:
            value: Value.
            rules: Rules.

        Returns:
            bool: Result of the operation.

        Example:
            >>> is_valid_url_image(...)
        """
        try:
            cls.validate_url_image(value, rules=rules)
            return True
        except ValueError:
            return False

    @classmethod
    def _fail(
        cls, message: str, *, filename: str, content_type: str | None, size_bytes: int
    ) -> None:
        logger.warning(
            "File upload validation failed",
            extra={
                "event": "validation.file_upload.failed",
                "reason": message,
                "upload_filename": filename,
                "upload_content_type": content_type,
                "size_bytes": size_bytes,
            },
        )
        raise ValueError(message)


class ReusableValidators:
    """
    ReusableValidators.

    This class encapsulates related behavior for its module layer.
    """

    @staticmethod
    def validate_email(value: str) -> str:
        """
        Validate email.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate_email(...)
        """
        return EmailValidator.validate(value)

    @staticmethod
    def validate_password(value: str) -> str:
        """
        Validate password.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate_password(...)
        """
        return PasswordValidator.validate(value)

    @staticmethod
    def validate_username(value: str) -> str:
        """
        Validate username.

        Args:
            value: Value.

        Returns:
            str: Result of the operation.

        Example:
            >>> validate_username(...)
        """
        return UsernameValidator.validate(value)

    @staticmethod
    def sanitize_optional_text(value: str | None) -> str | None:
        """
        Sanitize optional text.

        Args:
            value: Value.

        Returns:
            str | None: Result of the operation.

        Example:
            >>> sanitize_optional_text(...)
        """
        return ContentSanitizer.sanitize(value)

    @staticmethod
    def sanitize_required_text(value: str, *, field_name: str) -> str:
        """
        Sanitize required text.

        Args:
            value: Value.
            field_name: Field name.

        Returns:
            str: Result of the operation.

        Example:
            >>> sanitize_required_text(...)
        """
        return ContentSanitizer.sanitize_required(value, field_name=field_name)
