"""Company endpoints."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request

from api.config import get_settings
from api.core.exceptions import NotFoundError, ValidationError
from api.core.security import APIKey, validate_api_key
from api.models.common import Meta, PaginationInfo, Links
from api.utils.filters import parse_filters, parse_boolean_flags

router = APIRouter()


@router.get("/companies", summary="List companies", description="Get paginated list of companies with filtering and field selection.")
async def list_companies(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
    # Pagination
    page: int = Query(1, ge=1, le=200, description="Page number"),
    page_size: int = Query(50, ge=1, le=500, description="Results per page"),
    # Field selection
    fields: Optional[str] = Query(None, description="Field selection: summary, standard, full, or comma-separated list"),
    # Sorting
    sort: Optional[str] = Query(None, description="Sort fields (prefix with - for descending)"),
    # Search
    q: Optional[str] = Query(None, description="Search query (searches name)"),
    # Boolean flags
    has_email: Optional[bool] = Query(None, description="Filter companies with email"),
    has_website: Optional[bool] = Query(None, description="Filter companies with website"),
    has_phone: Optional[bool] = Query(None, description="Filter companies with phone"),
    is_profitable: Optional[bool] = Query(None, description="Filter profitable companies (net_profit > 0)"),
    is_active: Optional[bool] = Query(None, description="Filter active/operating companies"),
):
    """
    List companies with filtering, pagination, and field selection.

    **Field presets:**
    - `summary`: company_code, name, legal_form, status, municipality
    - `standard`: summary + employee_count, revenue, activity_code (default)
    - `full`: all available fields

    **Boolean flags:**
    - `has_email=true` - Companies with email
    - `has_website=true` - Companies with website
    - `has_phone=true` - Companies with phone
    - `is_profitable=true` - Companies with net_profit > 0
    - `is_active=true` - Operating companies (status_code = '0')

    **Filtering:**
    Use query parameters like `filter[field][operator]=value`
    - `filter[revenue][gte]=1000000` - Revenue >= 1M
    - `filter[activity_code][startswith]=62` - IT companies
    - `filter[employee_count][between]=10,100` - 10-100 employees

    **Sorting:**
    - `sort=revenue` - Sort by revenue ascending
    - `sort=-revenue` - Sort by revenue descending
    - `sort=-revenue,name` - Multiple sort fields
    """
    settings = get_settings()

    # Build base query
    select_fields = _resolve_fields(fields)

    # Build WHERE clause
    where_parts = ["1=1"]
    params = []
    param_idx = 1

    # Add search query if provided
    if q:
        where_parts.append(f"name_search LIKE ${param_idx}")
        params.append(f"%{q.lower()}%")
        param_idx += 1

    # Parse boolean flags (no params needed - static SQL conditions)
    boolean_conditions = parse_boolean_flags(dict(request.query_params))
    where_parts.extend(boolean_conditions)

    # Parse filters from query params (starting from current param_idx)
    filter_conditions, filter_values, param_idx = parse_filters(dict(request.query_params), start_index=param_idx)

    # Add filter conditions
    for condition in filter_conditions:
        where_parts.append(condition)
    params.extend(filter_values)

    where_clause = " AND ".join(where_parts)

    # Build ORDER BY
    order_by = _parse_sort(sort) or "id DESC"

    # Count total (only with filter params, not pagination)
    count_query = f"SELECT COUNT(*) FROM company_with_contacts WHERE {where_clause}"

    # Build main query with pagination
    offset = (page - 1) * page_size

    query = f"""
        SELECT {', '.join(select_fields)}
        FROM company_with_contacts
        WHERE {where_clause}
        ORDER BY {order_by}
        LIMIT ${param_idx} OFFSET ${param_idx + 1}
    """
    query_params = params + [page_size, offset]

    async with request.app.state.db.acquire() as conn:
        # Get total count
        total = await conn.fetchval(count_query, *params) if params else await conn.fetchval(count_query)

        # Get data
        rows = await conn.fetch(query, *query_params)

    # Build response
    total_pages = (total + page_size - 1) // page_size if total else 0

    base_url = f"{settings.API_PREFIX}/companies"

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "fields": fields or "standard",
        },
        "pagination": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        },
        "links": {
            "self": f"{base_url}?page={page}&page_size={page_size}",
            "next": f"{base_url}?page={page + 1}&page_size={page_size}" if page < total_pages else None,
            "prev": f"{base_url}?page={page - 1}&page_size={page_size}" if page > 1 else None,
            "first": f"{base_url}?page=1&page_size={page_size}",
            "last": f"{base_url}?page={total_pages}&page_size={page_size}" if total_pages > 0 else None,
        },
    }


@router.get("/companies/{company_code}", summary="Get company", description="Get a single company by registration code.")
async def get_company(
    request: Request,
    company_code: str,
    api_key: APIKey = Depends(validate_api_key),
    fields: Optional[str] = Query(None, description="Field selection"),
):
    """Get a single company by registration code."""
    select_fields = _resolve_fields(fields or "full")

    query = f"""
        SELECT {', '.join(select_fields)}
        FROM company_with_contacts
        WHERE company_code = $1
    """

    async with request.app.state.db.acquire() as conn:
        row = await conn.fetchrow(query, company_code)

    if not row:
        raise NotFoundError("Company", company_code)

    return {
        "data": dict(row),
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
        },
    }


@router.post("/companies/batch", summary="Batch lookup", description="Look up multiple companies by code (max 500).")
async def batch_lookup(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """Batch lookup companies by registration codes."""
    settings = get_settings()

    body = await request.json()
    company_codes = body.get("company_codes", [])

    if not company_codes:
        raise ValidationError("company_codes is required")

    if len(company_codes) > settings.MAX_BATCH_SIZE:
        raise ValidationError(f"Maximum {settings.MAX_BATCH_SIZE} codes per request")

    query = """
        SELECT *
        FROM company_with_contacts
        WHERE company_code = ANY($1)
    """

    async with request.app.state.db.acquire() as conn:
        rows = await conn.fetch(query, company_codes)

    # Create lookup map
    found = {row["company_code"]: dict(row) for row in rows}
    not_found = [code for code in company_codes if code not in found]

    return {
        "data": {
            "companies": list(found.values()),
            "not_found": not_found,
        },
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "requested": len(company_codes),
            "found": len(found),
        },
    }


@router.get("/companies/{company_code}/financials", summary="Financial history", description="Get financial statement history for a company.")
async def get_company_financials(
    request: Request,
    company_code: str,
    api_key: APIKey = Depends(validate_api_key),
    from_year: Optional[int] = Query(None, description="Start year"),
    to_year: Optional[int] = Query(None, description="End year"),
):
    """Get financial statement history for a company."""
    # First get company ID
    id_query = "SELECT id FROM companies WHERE company_code = $1"

    async with request.app.state.db.acquire() as conn:
        company_id = await conn.fetchval(id_query, company_code)

        if not company_id:
            raise NotFoundError("Company", company_code)

        # Build financials query
        params = [company_id]
        where = "company_id = $1"

        if from_year:
            params.append(from_year)
            where += f" AND fiscal_year >= ${len(params)}"

        if to_year:
            params.append(to_year)
            where += f" AND fiscal_year <= ${len(params)}"

        query = f"""
            SELECT
                fiscal_year, period_start, period_end,
                revenue, cost_of_sales, gross_profit,
                operating_profit, net_profit,
                total_assets, non_current_assets, current_assets,
                total_equity, total_liabilities
            FROM financial_statements
            WHERE {where}
            ORDER BY fiscal_year DESC
        """

        rows = await conn.fetch(query, *params)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "company_code": company_code,
            "count": len(rows),
        },
    }


@router.get("/companies/{company_code}/employment", summary="Employment history", description="Get employment history for a company.")
async def get_company_employment(
    request: Request,
    company_code: str,
    api_key: APIKey = Depends(validate_api_key),
):
    """Get employment history for a company."""
    id_query = "SELECT id FROM companies WHERE company_code = $1"

    async with request.app.state.db.acquire() as conn:
        company_id = await conn.fetchval(id_query, company_code)

        if not company_id:
            raise NotFoundError("Company", company_code)

        query = """
            SELECT
                snapshot_date, employee_count, activity_code, activity_name,
                sodra_debt, sodra_deferred_debt
            FROM company_employment
            WHERE company_id = $1
            ORDER BY snapshot_date DESC
        """

        rows = await conn.fetch(query, company_id)

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "company_code": company_code,
            "count": len(rows),
        },
    }


# Helper functions

FIELD_PRESETS = {
    "summary": ["company_code", "name", "legal_form", "status", "municipality"],
    "standard": [
        "company_code", "name", "legal_form", "status", "municipality",
        "employee_count", "revenue", "net_profit", "profit_margin", "debt_ratio",
        "activity_code", "activity_name"
    ],
    "metrics": [
        "company_code", "name",
        # Profitability
        "profit_margin", "gross_margin", "operating_margin", "roa", "roe",
        # Leverage
        "debt_ratio", "equity_ratio", "debt_to_equity",
        # Efficiency
        "revenue_per_employee", "profit_per_employee", "assets_per_employee"
    ],
    "contacts": [
        "company_code", "name", "municipality",
        # Contact info
        "contact_email", "contact_website", "contact_phones",
        "manager_name", "facebook", "linkedin", "instagram"
    ],
    "leads": [
        # Best preset for lead generation
        "company_code", "name", "legal_form", "municipality",
        "employee_count", "revenue", "profit_margin",
        "activity_code", "activity_name",
        # Contact info
        "contact_email", "contact_phones", "contact_website",
        "manager_name", "facebook", "linkedin"
    ],
    "full": [
        "id", "country_code", "company_code", "name", "address", "municipality",
        "status", "status_code", "registration_date", "vat_code",
        "legal_form", "legal_form_code",
        "employee_count", "employment_date", "activity_code", "activity_name", "sodra_debt",
        "fiscal_year", "revenue", "gross_profit", "operating_profit", "net_profit",
        "total_assets", "total_equity", "total_liabilities",
        # Derived metrics
        "profit_margin", "gross_margin", "operating_margin", "roa", "roe",
        "debt_ratio", "equity_ratio", "debt_to_equity",
        "revenue_per_employee", "profit_per_employee", "assets_per_employee",
        "share_capital", "total_shareholders",
        # Contact info (from rekvizitai.vz.lt)
        "contact_email", "contact_website", "contact_phones",
        "manager_name", "facebook", "linkedin", "instagram",
        "rekvizitai_rating", "scrape_status"
    ],
}


def _resolve_fields(fields: Optional[str]) -> List[str]:
    """Resolve field selection parameter."""
    if not fields:
        return FIELD_PRESETS["standard"]

    if fields in FIELD_PRESETS:
        return FIELD_PRESETS[fields]

    # Custom field list
    requested = [f.strip() for f in fields.split(",")]
    valid = [f for f in requested if f in FIELD_PRESETS["full"]]

    if not valid:
        return FIELD_PRESETS["standard"]

    return valid


def _parse_sort(sort: Optional[str]) -> Optional[str]:
    """Parse sort parameter."""
    if not sort:
        return None

    sortable_fields = {
        "name", "revenue", "net_profit", "employee_count", "total_assets", "registration_date",
        # Derived metrics
        "profit_margin", "gross_margin", "operating_margin", "roa", "roe",
        "debt_ratio", "equity_ratio", "debt_to_equity",
        "revenue_per_employee", "profit_per_employee", "assets_per_employee"
    }
    parts = []

    for field in sort.split(","):
        field = field.strip()
        desc = field.startswith("-")
        field_name = field.lstrip("-")

        if field_name in sortable_fields:
            direction = "DESC NULLS LAST" if desc else "ASC NULLS LAST"
            parts.append(f"{field_name} {direction}")

    return ", ".join(parts) if parts else None
