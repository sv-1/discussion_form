"""
Application middleware components.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import status
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.exceptions import BaseAPIException, ValidationException
from app.core.logging import CORRELATION_ID_HEADER, get_correlation_id, get_logger

logger = get_logger(__name__)


class GlobalExceptionMiddleware(BaseHTTPMiddleware):
    """
    GlobalExceptionMiddleware.

    This class encapsulates related behavior for its module layer.
    """

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Dispatch.

        Args:
            request: Request.
            call_next: Call next.

        Returns:
            Response: Result of the operation.

        Example:
            >>> await dispatch(...)
        """
        try:
            return await call_next(request)
        except BaseAPIException as exc:
            return self._build_error_response(request, exc)
        except RequestValidationError as exc:
            validation_error = ValidationException(details=exc.errors())
            return self._build_error_response(request, validation_error)
        except StarletteHTTPException as exc:
            http_error = BaseAPIException(
                message=str(exc.detail),
                status_code=exc.status_code,
                error_code="http_error",
                details=exc.detail,
            )
            return self._build_error_response(request, http_error)
        except Exception:
            correlation_id = self._resolve_correlation_id(request)
            logger.exception(
                "Unhandled exception",
                extra={
                    "event": "request.unhandled_exception",
                    "path": request.url.path,
                    "method": request.method,
                    "correlation_id": correlation_id,
                },
            )
            internal_error = BaseAPIException(
                message="Internal server error",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="internal_server_error",
            )
            return JSONResponse(
                status_code=internal_error.status_code,
                content=internal_error.to_response(correlation_id),
                headers={CORRELATION_ID_HEADER: correlation_id},
            )

    def _build_error_response(
        self, request: Request, exc: BaseAPIException
    ) -> JSONResponse:
        correlation_id = self._resolve_correlation_id(request)
        log_fn = logger.error if exc.status_code >= 500 else logger.warning
        log_fn(
            "Request failed with handled exception",
            extra={
                "event": "request.handled_exception",
                "path": request.url.path,
                "method": request.method,
                "status_code": exc.status_code,
                "error_code": exc.error_code,
                "details": (
                    exc.details if exc.error_code == "validation_error" else None
                ),
                "correlation_id": correlation_id,
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_response(correlation_id),
            headers={CORRELATION_ID_HEADER: correlation_id},
        )

    def _resolve_correlation_id(self, request: Request) -> str:
        request_id = getattr(request.state, "correlation_id", None)
        if request_id:
            return request_id
        context_id = get_correlation_id()
        if context_id and context_id != "-":
            return context_id
        return str(uuid4())
