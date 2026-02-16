"""
Application middleware components.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from time import perf_counter
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import (
    CORRELATION_ID_HEADER,
    get_logger,
    reset_correlation_id,
    set_correlation_id,
)

logger = get_logger(__name__)


class RequestResponseLoggingMiddleware(BaseHTTPMiddleware):
    """
    RequestResponseLoggingMiddleware.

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

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> await dispatch(...)
        """
        correlation_id = request.headers.get(CORRELATION_ID_HEADER, str(uuid4()))
        request.state.correlation_id = correlation_id
        token = set_correlation_id(correlation_id)

        started = perf_counter()
        logger.info(
            "Request started",
            extra={
                "event": "request.started",
                "path": request.url.path,
                "method": request.method,
                "correlation_id": correlation_id,
            },
        )

        try:
            response = await call_next(request)
        except Exception:
            elapsed_ms = round((perf_counter() - started) * 1000, 3)
            logger.exception(
                "Request failed before response was returned",
                extra={
                    "event": "request.exception",
                    "path": request.url.path,
                    "method": request.method,
                    "duration_ms": elapsed_ms,
                    "correlation_id": correlation_id,
                },
            )
            raise
        else:
            elapsed_ms = round((perf_counter() - started) * 1000, 3)
            response.headers[CORRELATION_ID_HEADER] = correlation_id
            logger.info(
                "Request completed",
                extra={
                    "event": "request.completed",
                    "path": request.url.path,
                    "method": request.method,
                    "status_code": response.status_code,
                    "duration_ms": elapsed_ms,
                    "correlation_id": correlation_id,
                },
            )
            return response
        finally:
            reset_correlation_id(token)


RequestLoggingMiddleware = RequestResponseLoggingMiddleware
