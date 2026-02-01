"""Loader for VMI (Tax) data - updates VAT information on companies."""

import logging
from pathlib import Path
from datetime import datetime

from .base import BaseLoader, ChunkedCSVReader, get_connection
from .reference import get_code_to_id_map

logger = logging.getLogger(__name__)


def _parse_date(date_str) -> datetime.date:
    """Parse date string to date object."""
    if not date_str or str(date_str).strip() in ('', 'nan', 'None', 'NaT'):
        return None
    try:
        return datetime.strptime(str(date_str).strip(), '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None


def update_vat_info(data_dir: Path = None, country_code: str = 'LT') -> dict:
    """
    Update VAT information on companies from VMI_MokesciuMoketojas.csv.

    VMI file contains multiple rows per company (one per registration/unit).
    We extract VAT code and registration date from the first valid entry.

    Args:
        data_dir: Directory containing data files
        country_code: Country code (default: LT)

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)
    filepath = loader.get_filepath('VMI_MokesciuMoketojas.csv')

    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return loader.stats

    logger.info(f"Loading VMI tax data from {filepath.name}")

    conn = get_connection()

    try:
        # Get company code to ID mapping
        code_to_id = get_code_to_id_map(conn, country_code)
        logger.info(f"Found {len(code_to_id)} companies in database")

        # Track companies we've already updated (to avoid duplicates)
        updated_companies = set()

        # Columns we need
        usecols = ['ja_kodas', 'pvm_kodas', 'pvm_iregistruota']

        for chunk in ChunkedCSVReader(filepath, usecols=usecols):
            updates = []

            for _, row in chunk.iterrows():
                company_code = str(row.get('ja_kodas', '')).strip()
                company_id = code_to_id.get(company_code)

                if not company_id:
                    loader.stats['skipped'] += 1
                    continue

                # Skip if we've already updated this company
                if company_id in updated_companies:
                    continue

                vat_code = str(row.get('pvm_kodas', '')).strip()
                if not vat_code or vat_code in ('nan', 'None', ''):
                    loader.stats['skipped'] += 1
                    continue

                # Format VAT code (should be like LT123456789)
                if not vat_code.startswith('LT'):
                    vat_code = f"LT{vat_code}"

                vat_date = _parse_date(row.get('pvm_iregistruota'))

                updates.append((vat_code, vat_date, company_id))
                updated_companies.add(company_id)
                loader.stats['processed'] += 1

            # Batch update
            if updates:
                with conn.cursor() as cur:
                    from psycopg2.extras import execute_batch
                    execute_batch(
                        cur,
                        """
                        UPDATE companies
                        SET vat_code = %s, vat_registered_date = %s
                        WHERE id = %s
                        """,
                        updates,
                        page_size=1000
                    )
                loader.stats['updated'] += len(updates)

            conn.commit()

        logger.info(f"Updated VAT info for {loader.stats['updated']} companies")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error updating VAT info: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("VMI VAT")
    return loader.stats
