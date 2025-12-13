"""Custom exceptions and error handling."""

from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status


class APIError(HTTPException):
    """Base API error."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Optional[List[Dict[str, Any]]] = None,
    ):
        self.code = code
        self.details = details or []
        super().__init__(status_code=status_code, detail=message)


class ValidationError(APIError):
    """Validation error for invalid request parameters."""

    def __init__(self, message: str, details: Optional[List[Dict[str, Any]]] = None):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=message,
            details=details,
        )


class InvalidFilterError(APIError):
    """Invalid filter parameter."""

    def __init__(self, message: str, field: Optional[str] = None):
        details = [{"field": field, "issue": message}] if field else []
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_FILTER",
            message=message,
            details=details,
        )


class NotFoundError(APIError):
    """Resource not found."""

    def __init__(self, resource: str, identifier: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"{resource} not found: {identifier}",
            details=[{"resource": resource, "identifier": identifier}],
        )


class UnauthorizedError(APIError):
    """Missing or invalid authentication."""

    def __init__(self, message: str = "Missing or invalid API key"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message=message,
        )


class ForbiddenError(APIError):
    """Insufficient permissions."""

    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message=message,
        )


class RateLimitError(APIError):
    """Rate limit exceeded."""

    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="RATE_LIMIT_EXCEEDED",
            message=message,
        )


class InternalError(APIError):
    """Internal server error."""

    def __init__(self, message: str = "Internal server error"):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message=message,
        )
