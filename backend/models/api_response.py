from __future__ import annotations

from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """TD1-7: Standard API response wrapper for non-list endpoints."""

    data: T
    error: Optional[str] = None


class ApiListResponse(BaseModel, Generic[T]):
    """TD1-7: Standard list response wrapper with total count."""

    data: List[T]
    count: int
    error: Optional[str] = None
    # Retry transparency: constraints dropped to produce results (empty = no retry)
    dropped_fields: Optional[List[str]] = None

