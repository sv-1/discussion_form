"""
Core infrastructure configuration and dependency primitives.
"""

from __future__ import annotations

import json
import logging
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from logging.config import dictConfig
from typing import Any

CORRELATION_ID_HEADER = "X-Correlation-ID"

_correlation_id_ctx_var: ContextVar[str] = ContextVar("correlation_id", default="-")

_STANDARD_LOG_RECORD_ATTRS = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
    "taskName",
    "message",
    "asctime",
    "correlation_id",
}


class CorrelationIdFilter(logging.Filter):
    """
    CorrelationIdFilter.

    This class encapsulates related behavior for its module layer.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """
        Filter.

        Args:
            record: Record.

        Returns:
            bool: Result of the operation.

        Example:
            >>> filter(...)
        """
        if not getattr(record, "correlation_id", None):
            record.correlation_id = get_correlation_id()
        return True


class JsonFormatter(logging.Formatter):
    """
    JsonFormatter.

    This class encapsulates related behavior for its module layer.
    """

    def format(self, record: logging.LogRecord) -> str:
        """
        Format.

        Args:
            record: Record.

        Returns:
            str: Result of the operation.

        Example:
            >>> format(...)
        """
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": getattr(record, "correlation_id", get_correlation_id()),
        }
        event = getattr(record, "event", None)
        if event:
            payload["event"] = event

        context = self._extract_context(record)
        if context:
            payload["context"] = context

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))

    def _extract_context(self, record: logging.LogRecord) -> dict[str, Any]:
        context: dict[str, Any] = {}
        for key, value in record.__dict__.items():
            if key.startswith("_") or key in _STANDARD_LOG_RECORD_ATTRS:
                continue
            context[key] = self._serialize_value(value)
        return context

    def _serialize_value(self, value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, (list, tuple, set)):
            return [self._serialize_value(item) for item in value]
        if isinstance(value, dict):
            return {str(key): self._serialize_value(val) for key, val in value.items()}
        return str(value)


def build_logging_config(log_level: str) -> dict[str, Any]:
    """
    Build logging config.

    Args:
        log_level: Log level.

    Returns:
        dict[str, Any]: Result of the operation.

    Example:
        >>> build_logging_config(...)
    """
    normalized_level = log_level.upper()
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "correlation_id": {
                "()": "app.core.logging.CorrelationIdFilter",
            }
        },
        "formatters": {
            "json": {
                "()": "app.core.logging.JsonFormatter",
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
                "formatter": "json",
                "filters": ["correlation_id"],
            }
        },
        "root": {
            "handlers": ["console"],
            "level": normalized_level,
        },
        "loggers": {
            "uvicorn": {
                "handlers": ["console"],
                "level": normalized_level,
                "propagate": False,
            },
            "uvicorn.error": {
                "handlers": ["console"],
                "level": normalized_level,
                "propagate": False,
            },
            "uvicorn.access": {
                "handlers": ["console"],
                "level": normalized_level,
                "propagate": False,
            },
        },
    }


def configure_logging(log_level: str) -> None:
    """
    Configure logging.

    Args:
        log_level: Log level.

    Returns:
        None.

    Example:
        >>> configure_logging(...)
    """
    dictConfig(build_logging_config(log_level))


def get_logger(name: str) -> logging.Logger:
    """
    Get logger.

    Args:
        name: Name.

    Returns:
        logging.Logger: Result of the operation.

    Example:
        >>> get_logger(...)
    """
    return logging.getLogger(name)


def get_correlation_id() -> str:
    """
    Get correlation id.

    Returns:
        str: Result of the operation.

    Example:
        >>> get_correlation_id(...)
    """
    return _correlation_id_ctx_var.get()


def set_correlation_id(correlation_id: str) -> Token[str]:
    """
    Set correlation id.

    Args:
        correlation_id: Correlation id.

    Returns:
        Token[str]: Result of the operation.

    Example:
        >>> set_correlation_id(...)
    """
    return _correlation_id_ctx_var.set(correlation_id)


def reset_correlation_id(token: Token[str]) -> None:
    """
    Reset correlation id.

    Args:
        token: Token.

    Returns:
        None.

    Example:
        >>> reset_correlation_id(...)
    """
    _correlation_id_ctx_var.reset(token)
