"""Filter parsing utility for query parameters.

Supports filter syntax: filter[field][operator]=value

Examples:
    filter[revenue][gte]=1000000
    filter[activity_code][startswith]=62
    filter[status][in]=Veikiantis,Reorganizuojamas
    filter[employee_count][between]=10,100
    filter[vat_code][isnull]=false

Boolean flags (convenience filters):
    has_email=true
    has_website=true
    has_phone=true
    is_profitable=true
    is_active=true
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from decimal import Decimal, InvalidOperation

from api.core.exceptions import InvalidFilterError


# Boolean flag definitions - maps flag name to SQL condition
BOOLEAN_FLAGS = {
    "has_email": "contact_email IS NOT NULL AND contact_email != ''",
    "has_website": "contact_website IS NOT NULL AND contact_website != ''",
    "has_phone": "contact_phones IS NOT NULL AND array_length(contact_phones, 1) > 0",
    "is_profitable": "net_profit > 0",
    "is_active": "status_code = '0'",  # '0' = normal/operating status
}

# Inverse conditions for when flag=false
BOOLEAN_FLAGS_INVERSE = {
    "has_email": "(contact_email IS NULL OR contact_email = '')",
    "has_website": "(contact_website IS NULL OR contact_website = '')",
    "has_phone": "(contact_phones IS NULL OR array_length(contact_phones, 1) = 0 OR array_length(contact_phones, 1) IS NULL)",
    "is_profitable": "(net_profit <= 0 OR net_profit IS NULL)",
    "is_active": "status_code != '0'",
}


# Allowed fields for filtering
FILTERABLE_FIELDS = {
    # Identity & Classification
    "company_code": "text",
    "name": "text",
    "status": "text",
    "status_code": "text",
    "municipality": "text",
    "legal_form": "text",
    "legal_form_code": "text",
    "activity_code": "text",
    "vat_code": "text",
    "country_code": "text",
    "registration_date": "date",
    # Raw financial data
    "employee_count": "numeric",
    "revenue": "numeric",
    "gross_profit": "numeric",
    "operating_profit": "numeric",
    "net_profit": "numeric",
    "total_assets": "numeric",
    "total_equity": "numeric",
    "total_liabilities": "numeric",
    "share_capital": "numeric",
    "fiscal_year": "numeric",
    "sodra_debt": "numeric",
    "total_shareholders": "numeric",
    # Derived metrics: Profitability (%)
    "profit_margin": "numeric",
    "gross_margin": "numeric",
    "operating_margin": "numeric",
    "roa": "numeric",
    "roe": "numeric",
    # Derived metrics: Leverage (ratio)
    "debt_ratio": "numeric",
    "equity_ratio": "numeric",
    "debt_to_equity": "numeric",
    # Derived metrics: Efficiency (per employee)
    "revenue_per_employee": "numeric",
    "profit_per_employee": "numeric",
    "assets_per_employee": "numeric",
    # Contact info (from rekvizitai.vz.lt)
    "contact_email": "text",
    "contact_website": "text",
    "manager_name": "text",
    "facebook": "text",
    "linkedin": "text",
    "instagram": "text",
    "rekvizitai_rating": "numeric",
    "scrape_status": "text",
}

# SQL operators mapping
OPERATORS = {
    "eq": "=",
    "neq": "!=",
    "gt": ">",
    "gte": ">=",
    "lt": "<",
    "lte": "<=",
    "in": "IN",
    "nin": "NOT IN",
    "startswith": "LIKE",
    "endswith": "LIKE",
    "contains": "ILIKE",
    "isnull": "IS NULL",
    "between": "BETWEEN",
}


def parse_value(value: str, field_type: str) -> Any:
    """Parse a string value to the appropriate type."""
    if field_type == "numeric":
        try:
            # Try integer first
            if "." not in value:
                return int(value)
            return float(value)
        except ValueError:
            raise InvalidFilterError(f"Invalid numeric value: {value}")
    elif field_type == "date":
        # Basic date validation (YYYY-MM-DD)
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            raise InvalidFilterError(f"Invalid date format (use YYYY-MM-DD): {value}")
        return value
    else:
        return value


def parse_filters(query_params: Dict[str, str], start_index: int = 1) -> Tuple[List[str], List[Any], int]:
    """
    Parse filter parameters from query string.

    Args:
        query_params: Dictionary of query parameters
        start_index: Starting parameter index for SQL placeholders

    Returns:
        Tuple of (conditions list, values list, next_index) for SQL WHERE clause

    Example:
        params = {"filter[revenue][gte]": "1000000", "filter[status]": "Veikiantis"}
        conditions, values, next_idx = parse_filters(params, start_index=1)
        # conditions = ["revenue >= $1", "status = $2"]
        # values = [1000000, "Veikiantis"]
        # next_idx = 3
    """
    conditions = []
    values = []
    param_index = start_index

    # Pattern to match filter[field] or filter[field][operator]
    filter_pattern = re.compile(r"^filter\[(\w+)\](?:\[(\w+)\])?$")

    for key, value in query_params.items():
        match = filter_pattern.match(key)
        if not match:
            continue

        field = match.group(1)
        operator = match.group(2) or "eq"  # Default to equality

        # Validate field
        if field not in FILTERABLE_FIELDS:
            raise InvalidFilterError(f"Unknown filter field: {field}", field=field)

        # Validate operator
        if operator not in OPERATORS:
            raise InvalidFilterError(f"Unknown operator: {operator}", field=field)

        field_type = FILTERABLE_FIELDS[field]

        # Handle different operators
        if operator == "isnull":
            # Boolean check for NULL
            is_null = value.lower() in ("true", "1", "yes")
            if is_null:
                conditions.append(f"{field} IS NULL")
            else:
                conditions.append(f"{field} IS NOT NULL")
            # No value to add

        elif operator == "in" or operator == "nin":
            # List of values
            raw_values = [v.strip() for v in value.split(",")]
            parsed_values = [parse_value(v, field_type) for v in raw_values]

            placeholders = ", ".join(f"${param_index + i}" for i in range(len(parsed_values)))
            sql_op = "IN" if operator == "in" else "NOT IN"
            conditions.append(f"{field} {sql_op} ({placeholders})")
            values.extend(parsed_values)
            param_index += len(parsed_values)
            continue  # Skip the param_index increment at the end

        elif operator == "between":
            # Two values separated by comma
            parts = value.split(",")
            if len(parts) != 2:
                raise InvalidFilterError(
                    f"BETWEEN requires two comma-separated values", field=field
                )
            low = parse_value(parts[0].strip(), field_type)
            high = parse_value(parts[1].strip(), field_type)
            conditions.append(f"{field} BETWEEN ${param_index} AND ${param_index + 1}")
            values.extend([low, high])
            param_index += 2
            continue

        elif operator == "startswith":
            parsed_value = parse_value(value, "text")
            conditions.append(f"{field} LIKE ${param_index}")
            values.append(f"{parsed_value}%")
            param_index += 1
            continue

        elif operator == "endswith":
            parsed_value = parse_value(value, "text")
            conditions.append(f"{field} LIKE ${param_index}")
            values.append(f"%{parsed_value}")
            param_index += 1
            continue

        elif operator == "contains":
            parsed_value = parse_value(value, "text")
            conditions.append(f"{field} ILIKE ${param_index}")
            values.append(f"%{parsed_value}%")
            param_index += 1
            continue

        else:
            # Standard comparison operators: eq, neq, gt, gte, lt, lte
            parsed_value = parse_value(value, field_type)
            sql_op = OPERATORS[operator]
            conditions.append(f"{field} {sql_op} ${param_index}")
            values.append(parsed_value)
            param_index += 1
            continue

    return conditions, values, param_index


def build_where_clause(
    conditions: List[str],
    search_query: Optional[str] = None,
    base_param_index: int = 1,
) -> Tuple[str, List[Any], int]:
    """
    Build a WHERE clause from conditions and optional search query.

    Args:
        conditions: List of SQL conditions
        search_query: Optional search string for name search
        base_param_index: Starting parameter index

    Returns:
        Tuple of (where_clause, additional_values, next_param_index)
    """
    all_conditions = ["1=1"]  # Always true base condition
    values = []
    param_index = base_param_index

    # Add search condition if provided
    if search_query:
        all_conditions.append(f"name_search LIKE ${param_index}")
        values.append(f"%{search_query.lower()}%")
        param_index += 1

    # Add filter conditions
    all_conditions.extend(conditions)

    where_clause = " AND ".join(all_conditions)
    return where_clause, values, param_index


def parse_boolean_flags(query_params: Dict[str, str]) -> List[str]:
    """
    Parse boolean flag parameters from query string.

    Args:
        query_params: Dictionary of query parameters

    Returns:
        List of SQL conditions (no parameterized values needed)

    Example:
        params = {"has_email": "true", "is_profitable": "false"}
        conditions = parse_boolean_flags(params)
        # conditions = [
        #     "contact_email IS NOT NULL AND contact_email != ''",
        #     "(net_profit <= 0 OR net_profit IS NULL)"
        # ]
    """
    conditions = []

    for flag_name in BOOLEAN_FLAGS:
        if flag_name in query_params:
            value = query_params[flag_name].lower()

            if value in ("true", "1", "yes"):
                # Flag is true - use positive condition
                conditions.append(BOOLEAN_FLAGS[flag_name])
            elif value in ("false", "0", "no"):
                # Flag is false - use inverse condition
                conditions.append(BOOLEAN_FLAGS_INVERSE[flag_name])
            # If invalid value, silently ignore

    return conditions
