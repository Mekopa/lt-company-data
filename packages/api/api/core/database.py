"""Database connection pool using asyncpg."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import asyncpg

from api.config import get_settings

logger = logging.getLogger(__name__)


class Database:
    """Async database connection pool manager."""

    pool: asyncpg.Pool = None

    @classmethod
    async def connect(cls) -> None:
        """Create database connection pool."""
        settings = get_settings()
        logger.info(f"Connecting to database at {settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}")

        cls.pool = await asyncpg.create_pool(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            database=settings.DB_NAME,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            min_size=settings.DB_POOL_MIN_SIZE,
            max_size=settings.DB_POOL_MAX_SIZE,
            command_timeout=60,
        )
        logger.info("Database connection pool created")

    @classmethod
    async def disconnect(cls) -> None:
        """Close database connection pool."""
        if cls.pool:
            await cls.pool.close()
            logger.info("Database connection pool closed")

    @classmethod
    @asynccontextmanager
    async def connection(cls) -> AsyncGenerator[asyncpg.Connection, None]:
        """Get a connection from the pool."""
        async with cls.pool.acquire() as conn:
            yield conn

    @classmethod
    @asynccontextmanager
    async def transaction(cls) -> AsyncGenerator[asyncpg.Connection, None]:
        """Get a connection with transaction."""
        async with cls.pool.acquire() as conn:
            async with conn.transaction():
                yield conn


async def get_db() -> AsyncGenerator[asyncpg.Connection, None]:
    """FastAPI dependency to get database connection."""
    async with Database.connection() as conn:
        yield conn
