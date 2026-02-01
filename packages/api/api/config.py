"""API Configuration - loads settings from environment variables."""

import os
from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """API configuration settings."""

    # Application
    APP_NAME: str = "Lithuanian Company Data Service"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Database
    DB_HOST: str = "localhost"
    DB_PORT: int = 5433
    DB_NAME: str = "companies"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "postgres"
    DB_POOL_MIN_SIZE: int = 10
    DB_POOL_MAX_SIZE: int = 50

    # API Settings
    API_PREFIX: str = "/api/v1"
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 500
    MAX_BATCH_SIZE: int = 500

    # Security
    API_KEY_HEADER: str = "X-API-Key"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"  # Ignore extra env vars from ETL config

    @property
    def database_url(self) -> str:
        """Get async PostgreSQL connection string."""
        return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    @property
    def asyncpg_dsn(self) -> str:
        """Get asyncpg DSN."""
        return f"postgres://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
