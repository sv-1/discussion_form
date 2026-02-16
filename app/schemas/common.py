"""
Pydantic schema models for request and response contracts.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """
    ErrorDetail.

    This class encapsulates related behavior for its module layer.
    """

    code: str
    message: str
    correlation_id: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    """
    ErrorResponse.

    This class encapsulates related behavior for its module layer.
    """

    error: ErrorDetail
