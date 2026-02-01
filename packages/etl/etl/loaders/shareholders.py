"""Loader for JADIS_Dalyviai.csv - Shareholder count information."""

import logging
from pathlib import Path

from .base import BaseLoader, ChunkedCSVReader, get_connection, bulk_insert
from .reference import get_uuid_to_code_map, get_code_to_id_map

logger = logging.getLogger(__name__)


def _parse_int(val) -> int:
    """Parse integer value."""
    if val is None or str(val).strip() in ('', 'nan', 'None'):
        return 0
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0


def load_shareholders(data_dir: Path = None, country_code: str = 'LT') -> dict:
    """
    Load shareholder count data from JADIS_Dalyviai.csv.

    This file provides counts of shareholders by type, not individual names.
    Uses UUID to identify companies.

    Args:
        data_dir: Directory containing data files
        country_code: Country code (default: LT)

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)
    filepath = loader.get_filepath('JADIS_Dalyviai.csv')

    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return loader.stats

    logger.info(f"Loading shareholder data from {filepath.name}")

    conn = get_connection()

    try:
        # Get mappings
        uuid_to_code = get_uuid_to_code_map(conn)
        code_to_id = get_code_to_id_map(conn, country_code)
        logger.info(f"Found {len(uuid_to_code)} UUID mappings, {len(code_to_id)} companies")

        # Track processed companies
        processed = set()
        data = []

        usecols = [
            'juridinis_asmuo._id',
            'lr_fiziniai', 'lr_juridiniai',
            'uzsienio_fiziniai', 'uzsienio_juridiniai'
        ]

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

                # Skip duplicates
                if company_id in processed:
                    continue
                processed.add(company_id)

                lt_individuals = _parse_int(row.get('lr_fiziniai'))
                lt_legal = _parse_int(row.get('lr_juridiniai'))
                foreign_individuals = _parse_int(row.get('uzsienio_fiziniai'))
                foreign_legal = _parse_int(row.get('uzsienio_juridiniai'))

                data.append((
                    company_id,
                    lt_individuals,
                    lt_legal,
                    foreign_individuals,
                    foreign_legal,
                ))
                loader.stats['processed'] += 1

        if data:
            # Clear existing and insert fresh
            with conn.cursor() as cur:
                cur.execute("TRUNCATE TABLE company_shareholders CASCADE")

            inserted = bulk_insert(
                conn,
                'company_shareholders',
                [
                    'company_id',
                    'lt_individuals', 'lt_legal_entities',
                    'foreign_individuals', 'foreign_legal_entities'
                ],
                data,
            )
            loader.stats['inserted'] = inserted
            conn.commit()

        logger.info(f"Loaded {loader.stats['inserted']} shareholder records")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error loading shareholder data: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("Shareholders")
    return loader.stats
