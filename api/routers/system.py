"""System endpoints - health checks, schema info."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Request

from api.config import get_settings
from api.core.security import APIKey, optional_api_key
from api.models.common import Meta, SingleResponse

router = APIRouter()


class HealthStatus:
    """Health check response."""

    def __init__(
        self,
        status: str,
        version: str,
        database: str,
        timestamp: datetime,
    ):
        self.status = status
        self.version = version
        self.database = database
        self.timestamp = timestamp


@router.get("/health", summary="Health check", description="Check API and database health. No authentication required.")
async def health_check(request: Request):
    """Health check endpoint - no authentication required."""
    settings = get_settings()

    # Check database connection
    db_status = "unknown"
    try:
        async with request.app.state.db.acquire() as conn:
            await conn.fetchval("SELECT 1")
            db_status = "healthy"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"

    return {
        "data": {
            "status": "healthy" if db_status == "healthy" else "degraded",
            "version": settings.APP_VERSION,
            "database": db_status,
            "timestamp": datetime.utcnow().isoformat(),
        },
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "version": "v1",
        },
    }


@router.get("/schema", summary="API schema", description="Get available fields and their definitions.")
async def get_schema(
    request: Request,
    api_key: APIKey = Depends(optional_api_key),
):
    """Get API schema - field definitions for companies."""
    return {
        "data": {
            "company": {
                "fields": {
                    "id": {"type": "integer", "description": "Internal ID", "filterable": False, "sortable": False},
                    "company_code": {"type": "string", "description": "Company registration code", "filterable": True, "sortable": False},
                    "name": {"type": "string", "description": "Company name", "filterable": True, "sortable": True},
                    "status": {"type": "string", "description": "Company status", "filterable": True, "sortable": False},
                    "municipality": {"type": "string", "description": "Municipality", "filterable": True, "sortable": False},
                    "legal_form": {"type": "string", "description": "Legal form (UAB, AB, etc.)", "filterable": True, "sortable": False},
                    "registration_date": {"type": "date", "description": "Registration date", "filterable": True, "sortable": True},
                    "employee_count": {"type": "integer", "description": "Number of employees", "filterable": True, "sortable": True},
                    "revenue": {"type": "decimal", "description": "Annual revenue (EUR)", "filterable": True, "sortable": True},
                    "net_profit": {"type": "decimal", "description": "Net profit (EUR)", "filterable": True, "sortable": True},
                    "total_assets": {"type": "decimal", "description": "Total assets (EUR)", "filterable": True, "sortable": True},
                    "activity_code": {"type": "string", "description": "NACE activity code", "filterable": True, "sortable": False},
                    "activity_name": {"type": "string", "description": "Activity description", "filterable": False, "sortable": False},
                    "vat_code": {"type": "string", "description": "VAT registration code", "filterable": True, "sortable": False},
                    "address": {"type": "string", "description": "Registered address", "filterable": False, "sortable": False},
                },
                "presets": {
                    "summary": ["company_code", "name", "legal_form", "status", "municipality"],
                    "standard": ["company_code", "name", "legal_form", "status", "municipality", "employee_count", "revenue", "activity_code", "activity_name"],
                    "full": "*",
                },
                "operators": {
                    "eq": "Equal (default)",
                    "neq": "Not equal",
                    "gt": "Greater than",
                    "gte": "Greater than or equal",
                    "lt": "Less than",
                    "lte": "Less than or equal",
                    "in": "In list (comma-separated)",
                    "nin": "Not in list",
                    "startswith": "Starts with",
                    "contains": "Contains (case-insensitive)",
                    "isnull": "Is null check",
                    "between": "Between range (comma-separated)",
                },
            },
        },
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "version": "v1",
            "last_updated": "2025-12-13",
        },
    }
