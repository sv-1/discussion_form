"""
Core infrastructure configuration and dependency primitives.
"""

from __future__ import annotations

from typing import Any

from fastapi import status


class BaseAPIException(Exception):
    """
    BaseAPIException.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        message: str = "API error",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "api_error",
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details

    def to_response(self, correlation_id: str) -> dict[str, Any]:
        """
        To response.

        Args:
            correlation_id: Correlation id.

        Returns:
            dict[str, Any]: Result of the operation.

        Example:
            >>> to_response(...)
        """
        payload: dict[str, Any] = {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "correlation_id": correlation_id,
            }
        }
        if self.details is not None:
            payload["error"]["details"] = self.details
        return payload


class AuthenticationException(BaseAPIException):
    """
    AuthenticationException.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        message: str = "Authentication failed",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="authentication_error",
            details=details,
        )


class AuthorizationException(BaseAPIException):
    """
    AuthorizationException.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        message: str = "You are not allowed to perform this action",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="authorization_error",
            details=details,
        )


class NotFoundException(BaseAPIException):
    """
    NotFoundException.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        message: str = "Resource not found",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="not_found",
            details=details,
        )


class ValidationException(BaseAPIException):
    """
    ValidationException.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        message: str = "Validation error",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="validation_error",
            details=details,
        )


class BadRequestException(BaseAPIException):
    """
    BadRequestException.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(
        self,
        message: str = "Bad request",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="bad_request",
            details=details,
        )
