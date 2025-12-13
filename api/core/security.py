"""API key authentication and security."""

import hashlib
import logging
import secrets
from datetime import datetime
from typing import Optional

from fastapi import Depends, Header, Request
from pydantic import BaseModel

from api.config import get_settings
from api.core.database import get_db
from api.core.exceptions import UnauthorizedError, ForbiddenError

logger = logging.getLogger(__name__)


class APIKey(BaseModel):
    """API key information."""

    id: str
    name: str
    tier: str
    is_active: bool
    rate_limit_per_minute: int
    rate_limit_per_day: int
    allowed_endpoints: Optional[list] = None
    allowed_countries: Optional[list] = None
    owner_email: Optional[str] = None


def hash_api_key(key: str) -> str:
    """Hash an API key for storage/comparison."""
    return hashlib.sha256(key.encode()).hexdigest()


def generate_api_key(tier: str = "standard") -> tuple[str, str, str]:
    """
    Generate a new API key.

    Returns:
        tuple: (raw_key, key_hash, key_prefix)
    """
    raw_key = secrets.token_urlsafe(32)
    key = f"sk_{tier}_{raw_key}"
    key_hash = hash_api_key(key)
    key_prefix = key[:12]
    return key, key_hash, key_prefix


async def get_api_key_from_db(conn, key_hash: str) -> Optional[APIKey]:
    """Fetch API key from database."""
    query = """
        SELECT
            id::text, name, tier, is_active,
            rate_limit_per_minute, rate_limit_per_day,
            allowed_endpoints, allowed_countries, owner_email,
            expires_at
        FROM api_keys
        WHERE key_hash = $1
    """
    row = await conn.fetchrow(query, key_hash)

    if not row:
        return None

    # Check if expired
    if row["expires_at"] and row["expires_at"] < datetime.utcnow():
        return None

    return APIKey(
        id=row["id"],
        name=row["name"],
        tier=row["tier"],
        is_active=row["is_active"],
        rate_limit_per_minute=row["rate_limit_per_minute"],
        rate_limit_per_day=row["rate_limit_per_day"],
        allowed_endpoints=row["allowed_endpoints"],
        allowed_countries=row["allowed_countries"],
        owner_email=row["owner_email"],
    )


async def update_api_key_last_used(conn, key_id: str) -> None:
    """Update last_used_at timestamp for API key."""
    await conn.execute(
        "UPDATE api_keys SET last_used_at = NOW() WHERE id = $1::uuid",
        key_id,
    )


async def validate_api_key(
    request: Request,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> APIKey:
    """
    FastAPI dependency to validate API key.

    Usage:
        @router.get("/endpoint")
        async def endpoint(api_key: APIKey = Depends(validate_api_key)):
            ...
    """
    settings = get_settings()

    if not x_api_key:
        raise UnauthorizedError("Missing API key. Include X-API-Key header.")

    # Hash the provided key
    key_hash = hash_api_key(x_api_key)

    # Get database connection from app state
    async with request.app.state.db.acquire() as conn:
        api_key = await get_api_key_from_db(conn, key_hash)

        if not api_key:
            raise UnauthorizedError("Invalid API key")

        if not api_key.is_active:
            raise ForbiddenError("API key is deactivated")

        # Update last used timestamp (fire and forget)
        try:
            await update_api_key_last_used(conn, api_key.id)
        except Exception as e:
            logger.warning(f"Failed to update API key last_used: {e}")

        # Store API key in request state for later use
        request.state.api_key = api_key

        return api_key


async def optional_api_key(
    request: Request,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> Optional[APIKey]:
    """
    Optional API key validation - returns None if no key provided.
    Used for endpoints that work with or without auth (like /health).
    """
    if not x_api_key:
        return None

    try:
        return await validate_api_key(request, x_api_key)
    except (UnauthorizedError, ForbiddenError):
        return None
