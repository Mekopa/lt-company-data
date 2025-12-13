"""Search endpoints."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Request

from api.core.security import APIKey, validate_api_key
from api.core.exceptions import ValidationError

router = APIRouter()


@router.post("/search", summary="Advanced search", description="Advanced search with complex filters and fuzzy matching.")
async def advanced_search(
    request: Request,
    api_key: APIKey = Depends(validate_api_key),
):
    """
    Advanced search endpoint.

    Request body:
    ```json
    {
        "query": "search term",
        "fields": ["name", "activity_name"],
        "filters": {
            "municipality": "Vilniaus m.",
            "revenue": {"gte": 1000000}
        },
        "fuzzy": true,
        "page": 1,
        "page_size": 50
    }
    ```
    """
    body = await request.json()

    query_text = body.get("query", "")
    filters = body.get("filters", {})
    fuzzy = body.get("fuzzy", True)
    page = body.get("page", 1)
    page_size = min(body.get("page_size", 50), 500)

    if not query_text and not filters:
        raise ValidationError("Either 'query' or 'filters' must be provided")

    # Build search query
    params = []
    where_clauses = ["1=1"]

    if query_text:
        params.append(f"%{query_text.lower()}%")
        where_clauses.append(f"name_search LIKE ${len(params)}")

    # Apply filters
    for field, value in filters.items():
        if isinstance(value, dict):
            # Operator-based filter
            for op, op_value in value.items():
                if op == "gte":
                    params.append(op_value)
                    where_clauses.append(f"{field} >= ${len(params)}")
                elif op == "lte":
                    params.append(op_value)
                    where_clauses.append(f"{field} <= ${len(params)}")
                elif op == "gt":
                    params.append(op_value)
                    where_clauses.append(f"{field} > ${len(params)}")
                elif op == "lt":
                    params.append(op_value)
                    where_clauses.append(f"{field} < ${len(params)}")
        else:
            # Exact match
            params.append(value)
            where_clauses.append(f"{field} = ${len(params)}")

    where_clause = " AND ".join(where_clauses)

    # Count query
    count_query = f"SELECT COUNT(*) FROM company_overview WHERE {where_clause}"

    # Search query with similarity scoring
    offset = (page - 1) * page_size
    params.extend([page_size, offset])

    search_query = f"""
        SELECT
            company_code, name, legal_form, status, municipality,
            employee_count, revenue, net_profit, activity_code, activity_name
        FROM company_overview
        WHERE {where_clause}
        ORDER BY
            CASE WHEN name_search LIKE $1 THEN 0 ELSE 1 END,
            revenue DESC NULLS LAST
        LIMIT ${len(params) - 1} OFFSET ${len(params)}
    """

    async with request.app.state.db.acquire() as conn:
        total = await conn.fetchval(count_query, *params[:-2]) if len(params) > 2 else await conn.fetchval(count_query)
        rows = await conn.fetch(search_query, *params)

    total_pages = (total + page_size - 1) // page_size if total else 0

    return {
        "data": [dict(row) for row in rows],
        "meta": {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request.state, "request_id", None),
            "version": "v1",
            "query": query_text,
        },
        "pagination": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        },
    }
