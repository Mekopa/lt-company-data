"""Loader for JAR_IREGISTRUOTI.csv - Master company registry."""

import logging
from pathlib import Path
from datetime import datetime

from .base import BaseLoader, ChunkedCSVReader, get_connection, upsert

logger = logging.getLogger(__name__)


def _get_or_create_legal_form(cur, country_code: str, code: str, name: str) -> int:
    """Get or create a legal form and return its ID."""
    if not code:
        return None

    # Try to get existing
    cur.execute(
        "SELECT id FROM legal_forms WHERE country_code = %s AND code = %s",
        (country_code, code)
    )
    result = cur.fetchone()
    if result:
        return result[0]

    # Create new
    cur.execute(
        "INSERT INTO legal_forms (country_code, code, name) VALUES (%s, %s, %s) RETURNING id",
        (country_code, code, name or code)
    )
    return cur.fetchone()[0]


def _parse_date(date_str) -> datetime.date:
    """Parse date string to date object."""
    if not date_str or str(date_str).strip() in ('', 'nan', 'None', 'NaT'):
        return None
    try:
        return datetime.strptime(str(date_str).strip(), '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None


def load_companies(data_dir: Path = None, country_code: str = 'LT') -> dict:
    """
    Load companies from JAR_IREGISTRUOTI.csv.

    This is the master company registry. All other data links to this.

    Args:
        data_dir: Directory containing data files
        country_code: Country code (default: LT)

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)
    filepath = loader.get_filepath('JAR_IREGISTRUOTI.csv')

    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return loader.stats

    logger.info(f"Loading companies from {filepath.name}")

    conn = get_connection()

    # Cache legal forms to avoid repeated lookups
    legal_form_cache = {}

    try:
        for chunk in ChunkedCSVReader(filepath):
            data = []

            for _, row in chunk.iterrows():
                company_code = str(row.get('ja_kodas', '')).strip()
                name = str(row.get('ja_pavadinimas', '')).strip()

                if not company_code or not name:
                    loader.stats['skipped'] += 1
                    continue

                # Get or create legal form
                form_code = str(row.get('form_kodas', '')).strip()
                form_name = str(row.get('form_pavadinimas', '')).strip()

                if form_code and form_code not in legal_form_cache:
                    with conn.cursor() as cur:
                        legal_form_cache[form_code] = _get_or_create_legal_form(
                            cur, country_code, form_code, form_name
                        )
                    conn.commit()

                legal_form_id = legal_form_cache.get(form_code)

                # Clean the name - remove extra quotes
                name = name.strip('"').replace('""', '"')

                data.append((
                    country_code,
                    company_code,
                    name,
                    name.lower(),  # name_search
                    legal_form_id,
                    str(row.get('stat_pavadinimas', '')).strip() or None,
                    str(row.get('stat_kodas', '')).strip() or None,
                    _parse_date(row.get('stat_data_nuo')),
                    str(row.get('adresas', '')).strip() or None,
                    None,  # municipality - will be set from SODRA
                    None,  # vat_code - will be set from VMI
                    None,  # vat_registered_date
                    _parse_date(row.get('ja_reg_data')),
                ))
                loader.stats['processed'] += 1

            # Upsert companies
            if data:
                inserted = upsert(
                    conn,
                    'companies',
                    [
                        'country_code', 'company_code', 'name', 'name_search',
                        'legal_form_id', 'status', 'status_code', 'status_date',
                        'address', 'municipality', 'vat_code', 'vat_registered_date',
                        'registration_date'
                    ],
                    data,
                    conflict_columns=['country_code', 'company_code'],
                    update_columns=[
                        'name', 'name_search', 'legal_form_id', 'status',
                        'status_code', 'status_date', 'address', 'registration_date'
                    ]
                )
                loader.stats['inserted'] += inserted

            conn.commit()

        logger.info(f"Loaded {loader.stats['inserted']} companies")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error loading companies: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("Companies")
    return loader.stats
