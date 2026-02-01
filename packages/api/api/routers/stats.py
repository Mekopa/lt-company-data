"""Statistics endpoints."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from api.core.security import APIKey, validate_api_key

router = APIRouter()


@router.get("/stats/summary", summary="Dataset summary", description="Get overall dataset statistics.")
async def get_summary(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get overall dataset statistics."""
    queries = {
        "total_companies": "SELECT COUNT(*) FROM companies",
        "active_companies": "SELECT COUNT(*) FROM company_overview WHERE status LIKE '%Veikiantis%' OR status LIKE '%neįregistruotas%'",
        "with_employees": "SELECT COUNT(*) FROM company_overview WHERE employee_count > 0",
        "with_financials": "SELECT COUNT(DISTINCT company_id) FROM financial_statements",
        "with_revenue": "SELECT COUNT(*) FROM company_overview WHERE revenue > 0",
        "total_employees": "SELECT SUM(employee_count) FROM company_overview",
        "total_revenue": "SELECT SUM(revenue) FROM company_overview",
        "latest_employment_date": "SELECT MAX(snapshot_date) FROM company_employment",
        "latest_fiscal_year": "SELECT MAX(fiscal_year) FROM financial_statements",
    }

    async with request.app.state.db.acquire() as conn:
        results = {}
        for key, query in queries.items():
            results[key] = await conn.fetchval(query)

    return {
        "data": results,
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
        },
    }


@router.get("/stats/by-industry", summary="Stats by industry", description="Get statistics grouped by industry.")
async def stats_by_industry(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
    top: int = Query(20, ge=1, le=100, description="Number of top industries"),
    level: int = Query(2, ge=1, le=5, description="Activity code level (2=section, 4=class)"),
):
    """Get statistics grouped by industry."""
    # Truncate activity code to level
    code_expr = f"LEFT(activity_code, {level})"

    query = f"""
        SELECT
            {code_expr} as activity_code,
            MAX(activity_name) as activity_name,
            COUNT(*) as company_count,
            SUM(employee_count) as total_employees,
            SUM(revenue) as total_revenue,
            AVG(revenue) as avg_revenue,
            SUM(net_profit) as total_profit
        FROM company_overview
        WHERE activity_code IS NOT NULL
        GROUP BY {code_expr}
        ORDER BY company_count DESC
        LIMIT $1
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query, top)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "level": level,
            "count": len(rows),
        },
    }


@router.get("/stats/by-municipality", summary="Stats by municipality", description="Get statistics grouped by municipality.")
async def stats_by_municipality(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
    top: int = Query(20, ge=1, le=100, description="Number of top municipalities"),
):
    """Get statistics grouped by municipality."""
    query = """
        SELECT
            municipality,
            COUNT(*) as company_count,
            SUM(employee_count) as total_employees,
            SUM(revenue) as total_revenue,
            AVG(revenue) as avg_revenue,
            AVG(employee_count) as avg_employees
        FROM company_overview
        WHERE municipality IS NOT NULL AND municipality != ''
        GROUP BY municipality
        ORDER BY company_count DESC
        LIMIT $1
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query, top)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "count": len(rows),
        },
    }


@router.get("/stats/by-legal-form", summary="Stats by legal form", description="Get statistics grouped by legal form.")
async def stats_by_legal_form(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get statistics grouped by legal form."""
    query = """
        SELECT
            legal_form,
            COUNT(*) as company_count,
            SUM(employee_count) as total_employees,
            SUM(revenue) as total_revenue,
            AVG(revenue) as avg_revenue
        FROM company_overview
        WHERE legal_form IS NOT NULL
        GROUP BY legal_form
        ORDER BY company_count DESC
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "count": len(rows),
        },
    }


@router.get("/stats/by-size-band", summary="Stats by company size", description="Get statistics grouped by employee count bands.")
async def stats_by_size_band(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get statistics grouped by employee count bands."""
    query = """
        SELECT
            CASE
                WHEN employee_count IS NULL OR employee_count = 0 THEN 'No employees'
                WHEN employee_count BETWEEN 1 AND 9 THEN '1-9 (Micro)'
                WHEN employee_count BETWEEN 10 AND 49 THEN '10-49 (Small)'
                WHEN employee_count BETWEEN 50 AND 249 THEN '50-249 (Medium)'
                ELSE '250+ (Large)'
            END as size_band,
            COUNT(*) as company_count,
            SUM(employee_count) as total_employees,
            SUM(revenue) as total_revenue,
            AVG(revenue) as avg_revenue
        FROM company_overview
        GROUP BY
            CASE
                WHEN employee_count IS NULL OR employee_count = 0 THEN 'No employees'
                WHEN employee_count BETWEEN 1 AND 9 THEN '1-9 (Micro)'
                WHEN employee_count BETWEEN 10 AND 49 THEN '10-49 (Small)'
                WHEN employee_count BETWEEN 50 AND 249 THEN '50-249 (Medium)'
                ELSE '250+ (Large)'
            END
        ORDER BY
            CASE
                WHEN employee_count IS NULL OR employee_count = 0 THEN 0
                WHEN employee_count BETWEEN 1 AND 9 THEN 1
                WHEN employee_count BETWEEN 10 AND 49 THEN 2
                WHEN employee_count BETWEEN 50 AND 249 THEN 3
                ELSE 4
            END
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "count": len(rows),
        },
    }


@router.get("/stats/by-revenue-band", summary="Stats by revenue band", description="Get statistics grouped by revenue bands.")
async def stats_by_revenue_band(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get statistics grouped by revenue bands."""
    query = """
        SELECT
            CASE
                WHEN revenue IS NULL OR revenue <= 0 THEN 'No revenue'
                WHEN revenue < 100000 THEN '< 100K'
                WHEN revenue < 500000 THEN '100K - 500K'
                WHEN revenue < 1000000 THEN '500K - 1M'
                WHEN revenue < 5000000 THEN '1M - 5M'
                WHEN revenue < 10000000 THEN '5M - 10M'
                WHEN revenue < 50000000 THEN '10M - 50M'
                ELSE '50M+'
            END as revenue_band,
            COUNT(*) as company_count,
            SUM(employee_count) as total_employees,
            SUM(revenue) as total_revenue,
            AVG(net_profit) as avg_profit
        FROM company_overview
        GROUP BY
            CASE
                WHEN revenue IS NULL OR revenue <= 0 THEN 'No revenue'
                WHEN revenue < 100000 THEN '< 100K'
                WHEN revenue < 500000 THEN '100K - 500K'
                WHEN revenue < 1000000 THEN '500K - 1M'
                WHEN revenue < 5000000 THEN '1M - 5M'
                WHEN revenue < 10000000 THEN '5M - 10M'
                WHEN revenue < 50000000 THEN '10M - 50M'
                ELSE '50M+'
            END
        ORDER BY
            CASE
                WHEN revenue IS NULL OR revenue <= 0 THEN 0
                WHEN revenue < 100000 THEN 1
                WHEN revenue < 500000 THEN 2
                WHEN revenue < 1000000 THEN 3
                WHEN revenue < 5000000 THEN 4
                WHEN revenue < 10000000 THEN 5
                WHEN revenue < 50000000 THEN 6
                ELSE 7
            END
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "count": len(rows),
        },
    }
