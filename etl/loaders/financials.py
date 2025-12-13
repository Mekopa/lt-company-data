"""Loader for financial statements (PelnoAtaskaita.csv, BalansoAtaskaita.csv)."""

import logging
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation
from collections import defaultdict
import json

import pandas as pd

from .base import BaseLoader, ChunkedCSVReader, get_connection, upsert
from .reference import get_uuid_to_code_map, get_code_to_id_map

logger = logging.getLogger(__name__)


# Mapping of line_name to database column
# These are the key financial metrics we extract
INCOME_STATEMENT_MAPPING = {
    'PARDAVIMO PAJAMOS': 'revenue',
    'PARDUOTŲ PREKIŲ IR SUTEIKTŲ PASLAUGŲ SAVIKAINA': 'cost_of_sales',
    'BENDRASIS PELNAS (NUOSTOLIAI)': 'gross_profit',
    'TIPINĖS VEIKLOS PELNAS (NUOSTOLIAI)': 'operating_profit',
    'GRYNASIS PELNAS (NUOSTOLIAI)': 'net_profit',
    # Alternative names that appear in some reports
    'I. PARDAVIMO PAJAMOS': 'revenue',
    'GRYNASIS ATASKAITINIŲ METŲ PELNAS (NUOSTOLIAI)': 'net_profit',
}

BALANCE_SHEET_MAPPING = {
    'TURTAS': 'total_assets',
    'TURTAS, IŠ VISO': 'total_assets',
    'A. ILGALAIKIS TURTAS': 'non_current_assets',
    'ILGALAIKIS TURTAS': 'non_current_assets',
    'B. TRUMPALAIKIS TURTAS': 'current_assets',
    'TRUMPALAIKIS TURTAS': 'current_assets',
    'NUOSAVAS KAPITALAS IR ĮSIPAREIGOJIMAI': 'total_equity',  # This is total, not just equity
    'C. NUOSAVAS KAPITALAS': 'total_equity',
    'NUOSAVAS KAPITALAS': 'total_equity',
    'D. MOKĖTINOS SUMOS IR ĮSIPAREIGOJIMAI': 'total_liabilities',
    'MOKĖTINOS SUMOS IR ĮSIPAREIGOJIMAI': 'total_liabilities',
}


def _parse_decimal(val) -> Decimal:
    """Parse decimal value."""
    if val is None or str(val).strip() in ('', 'nan', 'None'):
        return None
    try:
        return Decimal(str(val).replace(',', '.'))
    except (InvalidOperation, ValueError):
        return None


def _parse_date(date_str) -> datetime.date:
    """Parse date string to date object."""
    if not date_str or str(date_str).strip() in ('', 'nan', 'None', 'NaT'):
        return None
    try:
        return datetime.strptime(str(date_str).strip()[:10], '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None


def load_financial_statements(data_dir: Path = None, country_code: str = 'LT') -> dict:
    """
    Load financial statements from PelnoAtaskaita.csv and BalansoAtaskaita.csv.

    These files are in VERTICAL format (one row per line item).
    We pivot them to horizontal format (one row per company per year).

    Args:
        data_dir: Directory containing data files
        country_code: Country code (default: LT)

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)

    # Check files exist
    pelno_path = loader.get_filepath('PelnoAtaskaita.csv')
    balanso_path = loader.get_filepath('BalansoAtaskaita.csv')

    if not pelno_path.exists() and not balanso_path.exists():
        logger.warning("No financial statement files found")
        return loader.stats

    conn = get_connection()

    try:
        # Get mappings
        logger.info("Loading mappings...")
        uuid_to_code = get_uuid_to_code_map(conn)
        code_to_id = get_code_to_id_map(conn, country_code)
        logger.info(f"Found {len(uuid_to_code)} UUID mappings, {len(code_to_id)} companies")

        # Accumulator: {(company_id, year): {field: value, raw_income: [], raw_balance: []}}
        financials = defaultdict(lambda: {
            'period_start': None,
            'period_end': None,
            'raw_income': [],
            'raw_balance': [],
        })

        # Process income statement (PelnoAtaskaita)
        if pelno_path.exists():
            logger.info(f"Processing {pelno_path.name}...")
            _process_financial_file(
                pelno_path, uuid_to_code, code_to_id,
                INCOME_STATEMENT_MAPPING, financials, 'raw_income', loader
            )

        # Process balance sheet (BalansoAtaskaita)
        if balanso_path.exists():
            logger.info(f"Processing {balanso_path.name}...")
            _process_financial_file(
                balanso_path, uuid_to_code, code_to_id,
                BALANCE_SHEET_MAPPING, financials, 'raw_balance', loader
            )

        logger.info(f"Collected financial data for {len(financials)} company-years")

        # Insert/update financial statements
        data = []
        for (company_id, fiscal_year), values in financials.items():
            data.append((
                company_id,
                fiscal_year,
                values.get('period_start'),
                values.get('period_end'),
                values.get('revenue'),
                values.get('cost_of_sales'),
                values.get('gross_profit'),
                values.get('operating_profit'),
                values.get('net_profit'),
                values.get('total_assets'),
                values.get('non_current_assets'),
                values.get('current_assets'),
                values.get('total_equity'),
                values.get('total_liabilities'),
                json.dumps(values.get('raw_income', []), ensure_ascii=False) if values.get('raw_income') else None,
                json.dumps(values.get('raw_balance', []), ensure_ascii=False) if values.get('raw_balance') else None,
            ))

        # Insert in batches
        batch_size = 5000
        for i in range(0, len(data), batch_size):
            batch = data[i:i + batch_size]
            inserted = upsert(
                conn,
                'financial_statements',
                [
                    'company_id', 'fiscal_year', 'period_start', 'period_end',
                    'revenue', 'cost_of_sales', 'gross_profit', 'operating_profit', 'net_profit',
                    'total_assets', 'non_current_assets', 'current_assets',
                    'total_equity', 'total_liabilities',
                    'raw_income', 'raw_balance'
                ],
                batch,
                conflict_columns=['company_id', 'fiscal_year'],
            )
            loader.stats['inserted'] += inserted
            conn.commit()
            logger.info(f"Inserted batch {i // batch_size + 1}: {inserted} records")

        logger.info(f"Loaded {loader.stats['inserted']} financial statements")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error loading financial statements: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("Financial statements")
    return loader.stats


def _process_financial_file(
    filepath: Path,
    uuid_to_code: dict,
    code_to_id: dict,
    line_mapping: dict,
    financials: dict,
    raw_key: str,
    loader: BaseLoader
):
    """
    Process a financial statement file and accumulate data.

    Args:
        filepath: Path to CSV file
        uuid_to_code: UUID to company_code mapping
        code_to_id: company_code to ID mapping
        line_mapping: Line name to column name mapping
        financials: Accumulator dict
        raw_key: Key for raw data ('raw_income' or 'raw_balance')
        loader: Loader instance for stats
    """
    usecols = ['juridinis_asmuo._id', 'line_name', 'reiksme', 'laikotarpis_nuo', 'laikotarpis_iki']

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

            # Extract fiscal year from period end
            period_end = _parse_date(row.get('laikotarpis_iki'))
            if not period_end:
                loader.stats['skipped'] += 1
                continue

            fiscal_year = period_end.year

            line_name = str(row.get('line_name', '')).strip()
            value = _parse_decimal(row.get('reiksme'))

            key = (company_id, fiscal_year)

            # Store period dates
            if not financials[key].get('period_end'):
                financials[key]['period_start'] = _parse_date(row.get('laikotarpis_nuo'))
                financials[key]['period_end'] = period_end

            # Map to column if applicable
            if line_name in line_mapping and value is not None:
                col = line_mapping[line_name]
                # Only store if not already set (first match wins)
                if col not in financials[key]:
                    financials[key][col] = value

            # Store raw data
            if value is not None:
                financials[key][raw_key].append({
                    'line': line_name,
                    'value': float(value) if value else None,
                })

            loader.stats['processed'] += 1
