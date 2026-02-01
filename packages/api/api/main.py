"""FastAPI application entry point."""

import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Callable

import asyncpg
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api import __version__
from api.config import get_settings
from api.core.exceptions import APIError
from api.models.common import ErrorEnvelope, ErrorResponse, Meta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    settings = get_settings()

    # Startup
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")

    # Create database connection pool
    logger.info(f"Connecting to database at {settings.DB_HOST}:{settings.DB_PORT}")
    app.state.db = await asyncpg.create_pool(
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

    yield

    # Shutdown
    logger.info("Shutting down...")
    await app.state.db.close()
    logger.info("Database connection pool closed")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        description="Foundation REST API for Lithuanian company data. Provides access to company registry, financial statements, employment data, and more.",
        version=settings.APP_VERSION,
        docs_url=f"{settings.API_PREFIX}/docs",
        redoc_url=f"{settings.API_PREFIX}/redoc",
        openapi_url=f"{settings.API_PREFIX}/openapi.json",
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request ID middleware
    @app.middleware("http")
    async def add_request_id(request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
        request.state.request_id = request_id

        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{process_time:.3f}"

        # Log request
        logger.info(
            f"{request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s"
        )

        return response

    # Exception handler for APIError
    @app.exception_handler(APIError)
    async def api_error_handler(request: Request, exc: APIError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.detail,
                    "details": [{"field": d.get("field"), "issue": d.get("issue")} for d in exc.details],
                    "request_id": request_id,
                },
                "meta": {
                    "timestamp": datetime.utcnow().isoformat(),
                    "version": "v1",
                },
            },
        )

    # Generic exception handler
    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.exception(f"Unhandled exception: {exc}")

        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                    "request_id": request_id,
                },
                "meta": {
                    "timestamp": datetime.utcnow().isoformat(),
                    "version": "v1",
                },
            },
        )

    # Import and include routers
    from api.routers import companies, reference, search, stats, system

    app.include_router(system.router, prefix=settings.API_PREFIX, tags=["System"])
    app.include_router(companies.router, prefix=settings.API_PREFIX, tags=["Companies"])
    app.include_router(search.router, prefix=settings.API_PREFIX, tags=["Search"])
    app.include_router(reference.router, prefix=settings.API_PREFIX, tags=["Reference"])
    app.include_router(stats.router, prefix=settings.API_PREFIX, tags=["Statistics"])

    return app


# Create app instance
app = create_app()
