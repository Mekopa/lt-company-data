"""Common Pydantic models for API responses."""

from datetime import datetime
from typing import Any, Dict, Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field


T = TypeVar("T")


class Meta(BaseModel):
    """Response metadata."""

    timestamp: datetime = Field(default_factory=datetime.utcnow)
    request_id: Optional[str] = None
    version: str = "v1"


class PaginationInfo(BaseModel):
    """Pagination information."""

    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool
    next_cursor: Optional[str] = None


class Links(BaseModel):
    """HATEOAS links."""

    self_link: Optional[str] = Field(None, alias="self")
    next: Optional[str] = None
    prev: Optional[str] = None
    first: Optional[str] = None
    last: Optional[str] = None

    class Config:
        populate_by_name = True


class ErrorDetail(BaseModel):
    """Error detail item."""

    field: Optional[str] = None
    issue: Optional[str] = None
    provided: Optional[Any] = None


class ErrorResponse(BaseModel):
    """Standard error response."""

    code: str
    message: str
    details: List[ErrorDetail] = []
    request_id: Optional[str] = None
    documentation_url: Optional[str] = None


class ErrorEnvelope(BaseModel):
    """Error response envelope."""

    error: ErrorResponse
    meta: Meta = Field(default_factory=Meta)


class ListResponse(BaseModel, Generic[T]):
    """Paginated list response envelope."""

    data: List[T]
    meta: Meta = Field(default_factory=Meta)
    pagination: Optional[PaginationInfo] = None
    links: Optional[Links] = None


class SingleResponse(BaseModel, Generic[T]):
    """Single item response envelope."""

    data: T
    meta: Meta = Field(default_factory=Meta)


class MessageResponse(BaseModel):
    """Simple message response."""

    message: str
    meta: Meta = Field(default_factory=Meta)
