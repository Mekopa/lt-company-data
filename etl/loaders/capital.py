"""Loader for JAR_Kapitalas.csv - Share capital information."""

import logging
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation

from .base import BaseLoader, ChunkedCSVReader, get_connection, upsert
from .reference import get_uuid_to_code_map, get_code_to_id_map

logger = logging.getLogger(__name__)


def _parse_date(date_str) -> datetime.date:
    """Parse date string to date object."""
    if not date_str or str(date_str).strip() in ('', 'nan', 'None', 'NaT'):
        return None
    try:
        return datetime.strptime(str(date_str).strip()[:10], '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None


def _parse_decimal(val) -> Decimal:
    """Parse decimal value."""
    if val is None or str(val).strip() in ('', 'nan', 'None'):
        return None
    try:
        return Decimal(str(val).replace(',', '.'))
    except (InvalidOperation, ValueError):
        return None


def load_capital(data_dir: Path = None, country_code: str = 'LT') -> dict:
    """
    Load share capital data from JAR_Kapitalas.csv.

    This file uses UUID to identify companies, so we need the uuid_mapping.

    Args:
        data_dir: Directory containing data files
        country_code: Country code (default: LT)

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)
    filepath = loader.get_filepath('JAR_Kapitalas.csv')

    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return loader.stats

    logger.info(f"Loading capital data from {filepath.name}")

    conn = get_connection()

    try:
        # Get mappings
        uuid_to_code = get_uuid_to_code_map(conn)
        code_to_id = get_code_to_id_map(conn, country_code)
        logger.info(f"Found {len(uuid_to_code)} UUID mappings, {len(code_to_id)} companies")

        # Track companies we've already processed (keep latest)
        processed_companies = {}

        usecols = ['juridinis_asmuo._id', 'data_nuo', 'reiksme', 'valiuta']

        for chunk in ChunkedCSVReader(filepath, usecols=usecols):
            for _, row in chunk.iterrows():
                uuid = str(row.get('juridinis_asmuo._id', '')).strip()
                company_code = uuid_to_code.get(uuid)

                if not company_code:
                    loader.stats['skipped'] += 1
                    continue

                company_id = code_to_id.get(company_code)
                if not company_id:
                    loader.stats['skipped'] += 1
                    continue

                effective_date = _parse_date(row.get('data_nuo'))
                amount = _parse_decimal(row.get('reiksme'))
                currency = str(row.get('valiuta', 'EUR')).strip().upper()

                if amount is None:
                    loader.stats['skipped'] += 1
                    continue

                # Keep the record with the latest date
                existing = processed_companies.get(company_id)
                if existing:
                    if effective_date and existing[1] and effective_date > existing[1]:
                        processed_companies[company_id] = (company_id, effective_date, amount, currency)
                else:
                    processed_companies[company_id] = (company_id, effective_date, amount, currency)

                loader.stats['processed'] += 1

        # Prepare data for insertion
        data = [
            (company_id, amount, currency, effective_date)
            for company_id, effective_date, amount, currency in processed_companies.values()
        ]

        if data:
            # Clear existing and insert fresh
            with conn.cursor() as cur:
                cur.execute("TRUNCATE TABLE company_capital CASCADE")

            from .base import bulk_insert
            inserted = bulk_insert(
                conn,
                'company_capital',
                ['company_id', 'amount', 'currency', 'effective_date'],
                data,
            )
            loader.stats['inserted'] = inserted
            conn.commit()

        logger.info(f"Loaded {loader.stats['inserted']} capital records")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error loading capital data: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("Capital")
    return loader.stats
