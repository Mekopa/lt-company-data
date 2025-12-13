"""Loader for SODRA employment data (daily-*.csv)."""

import logging
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd

from .base import BaseLoader, ChunkedCSVReader, get_connection, upsert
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


def _parse_decimal(val) -> Decimal:
    """Parse decimal value."""
    if val is None or str(val).strip() in ('', 'nan', 'None'):
        return None
    try:
        return Decimal(str(val).replace(',', '.'))
    except (InvalidOperation, ValueError):
        return None


def _parse_int(val) -> int:
    """Parse integer value."""
    if val is None or str(val).strip() in ('', 'nan', 'None'):
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def load_employment(data_dir: Path = None, country_code: str = 'LT') -> dict:
    """
    Load SODRA employment data from daily-*.csv files.

    IMPORTANT: SODRA files contain multiple rows per company (daily snapshots).
    We deduplicate to keep only the latest snapshot per company.

    Args:
        data_dir: Directory containing data files
        country_code: Country code (default: LT)

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)

    # Find SODRA files (pattern: daily-*.csv)
    sodra_files = list(loader.data_dir.glob('daily-*.csv'))
    if not sodra_files:
        logger.warning("No SODRA files found (daily-*.csv)")
        return loader.stats

    # Use the most recent file
    filepath = sorted(sodra_files)[-1]
    logger.info(f"Loading SODRA employment data from {filepath.name}")

    conn = get_connection()

    try:
        # Get company code to ID mapping
        logger.info("Loading company ID mapping...")
        code_to_id = get_code_to_id_map(conn, country_code)
        logger.info(f"Found {len(code_to_id)} companies in database")

        # Column mapping (SODRA uses Lithuanian headers - note: no space before parentheses)
        col_mapping = {
            'Juridinių asmenų registro kodas (jarCode)': 'company_code',
            'Data (date)': 'date',
            'Apdraustųjų skaičius (numInsured)': 'employee_count',
            'Ekonominės veiklos rūšies kodas(ecoActCode)': 'activity_code',
            'Ekonominės veiklos rūšies pavadinimas(ecoActName)': 'activity_name',
            'Skola Sodrai(debt)': 'sodra_debt',
            'Atidėta skola Sodrai(deferredDebt)': 'sodra_deferred_debt',
            'Savivaldybė, kurioje registruota(municipality)': 'municipality',
        }

        # Read all data (need full file for deduplication)
        logger.info("Reading SODRA data (this may take a while for large files)...")
        all_data = []

        for chunk in ChunkedCSVReader(filepath):
            # Rename columns
            chunk = chunk.rename(columns={k: v for k, v in col_mapping.items() if k in chunk.columns})

            # Filter to only companies that exist in our database
            chunk['company_code'] = chunk['company_code'].astype(str).str.strip()
            chunk = chunk[chunk['company_code'].isin(code_to_id.keys())]

            if not chunk.empty:
                all_data.append(chunk)

        if not all_data:
            logger.warning("No matching companies found in SODRA data")
            return loader.stats

        # Combine all chunks
        df = pd.concat(all_data, ignore_index=True)
        logger.info(f"Total SODRA records before dedup: {len(df)}")

        # Parse dates
        df['date'] = pd.to_datetime(df['date'], errors='coerce')

        # Deduplicate: keep latest date per company
        df = df.sort_values('date').groupby('company_code').last().reset_index()
        logger.info(f"After deduplication: {len(df)} companies")

        # Prepare data for insertion
        data = []
        municipality_updates = []

        for _, row in df.iterrows():
            company_code = str(row['company_code']).strip()
            company_id = code_to_id.get(company_code)

            if not company_id:
                loader.stats['skipped'] += 1
                continue

            snapshot_date = row['date'].date() if pd.notna(row['date']) else None
            if not snapshot_date:
                loader.stats['skipped'] += 1
                continue

            activity_code = str(row.get('activity_code', '')).strip()
            if activity_code in ('0', '0.0', '', 'nan'):
                activity_code = None

            data.append((
                company_id,
                snapshot_date,
                _parse_int(row.get('employee_count')),
                activity_code,
                str(row.get('activity_name', '')).strip() or None,
                _parse_decimal(row.get('sodra_debt')),
                _parse_decimal(row.get('sodra_deferred_debt')),
            ))

            # Track municipality for company update
            municipality = str(row.get('municipality', '')).strip()
            if municipality and municipality not in ('', 'nan', 'Nenustatyta'):
                municipality_updates.append((municipality, company_id))

            loader.stats['processed'] += 1

        # Insert employment data
        if data:
            inserted = upsert(
                conn,
                'company_employment',
                [
                    'company_id', 'snapshot_date', 'employee_count',
                    'activity_code', 'activity_name', 'sodra_debt', 'sodra_deferred_debt'
                ],
                data,
                conflict_columns=['company_id', 'snapshot_date'],
            )
            loader.stats['inserted'] = inserted

        # Update municipalities on companies
        if municipality_updates:
            with conn.cursor() as cur:
                from psycopg2.extras import execute_batch
                execute_batch(
                    cur,
                    "UPDATE companies SET municipality = %s WHERE id = %s",
                    municipality_updates,
                    page_size=1000
                )
            logger.info(f"Updated municipality for {len(municipality_updates)} companies")

        conn.commit()
        logger.info(f"Loaded {loader.stats['inserted']} employment records")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error loading SODRA data: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("SODRA employment")
    return loader.stats
