"""Reference data endpoints - industries, legal forms, municipalities."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from api.core.security import APIKey, validate_api_key

router = APIRouter()


@router.get("/industries", summary="List industries", description="Get EVRK/NACE industry codes.")
async def list_industries(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
    parent: Optional[str] = Query(None, description="Filter by parent code"),
    level: Optional[int] = Query(None, description="Filter by level (1-5)"),
):
    """Get list of EVRK/NACE industry codes."""
    params = []
    where_clauses = ["1=1"]

    if parent:
        params.append(parent)
        where_clauses.append(f"parent_code = ${len(params)}")

    if level:
        params.append(level)
        where_clauses.append(f"level = ${len(params)}")

    query = f"""
        SELECT code, name, name_en, level, parent_code
        FROM activity_codes
        WHERE {' AND '.join(where_clauses)}
        ORDER BY code
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query, *params) if params else await conn.fetch(query)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "count": len(rows),
        },
    }


@router.get("/industries/{code}", summary="Get industry", description="Get a specific industry code with company count.")
async def get_industry(
    request: Request,
    code: str,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get industry code details with company count."""
    query = """
        SELECT code, name, name_en, level, parent_code
        FROM activity_codes
        WHERE code = $1
    """

    count_query = """
        SELECT COUNT(*) FROM company_overview
        WHERE activity_code = $1 OR activity_code LIKE $2
    """

    async with request.app.state.db.acquire() as conn:
        row = await conn.fetchrow(query, code)
        count = await conn.fetchval(count_query, code, f"{code}%")

    if not row:
        return {"data": None, "meta": {"timestamp": datetime.utcnow().isoformat()}}

    result = dict(row)
    result["company_count"] = count

    return {
        "data": result,
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
        },
    }


@router.get("/legal-forms", summary="List legal forms", description="Get available legal forms (UAB, AB, MB, etc.).")
async def list_legal_forms(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
    country_code: str = Query("LT", description="Country code"),
):
    """Get list of legal forms with company counts."""
    query = """
        SELECT
            lf.id, lf.code, lf.name, lf.country_code,
            COUNT(c.id) as company_count
        FROM legal_forms lf
        LEFT JOIN companies c ON c.legal_form_id = lf.id
        WHERE lf.country_code = $1
        GROUP BY lf.id, lf.code, lf.name, lf.country_code
        ORDER BY company_count DESC
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query, country_code)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "count": len(rows),
        },
    }


@router.get("/municipalities", summary="List municipalities", description="Get municipalities with company counts.")
async def list_municipalities(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get list of municipalities with company counts."""
    query = """
        SELECT
            municipality,
            COUNT(*) as company_count,
            SUM(employee_count) as total_employees,
            SUM(revenue) as total_revenue
        FROM company_overview
        WHERE municipality IS NOT NULL AND municipality != ''
        GROUP BY municipality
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


@router.get("/countries", summary="List countries", description="Get supported countries.")
async def list_countries(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get list of supported countries."""
    query = """
        SELECT
            c.code, c.name, c.name_local,
            COUNT(co.id) as company_count
        FROM countries c
        LEFT JOIN companies co ON co.country_code = c.code
        GROUP BY c.code, c.name, c.name_local
        ORDER BY c.code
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
