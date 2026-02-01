"""Loaders for reference/lookup tables."""

import logging
from pathlib import Path

from .base import BaseLoader, ChunkedCSVReader, get_connection, bulk_insert

logger = logging.getLogger(__name__)


def load_evrk_codes(data_dir: Path = None) -> dict:
    """
    Load EVRK (economic activity) codes into activity_codes table.

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)
    filepath = loader.get_filepath('EVRK_klasifikatorius.csv')

    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return loader.stats

    logger.info(f"Loading EVRK codes from {filepath.name}")

    df = ChunkedCSVReader(filepath).read_all()

    # Prepare data
    data = []
    for _, row in df.iterrows():
        code = str(row.get('kodas', '')).strip()
        if not code:
            loader.stats['skipped'] += 1
            continue

        data.append((
            code,
            row.get('pavadinimas_lt', ''),
            row.get('pavadinimas_en', ''),
            int(row.get('lygmuo', 0)) if str(row.get('lygmuo', '')).isdigit() else None,
            None,  # parent_code - could be derived from code structure
            row.get('pastabos_lt', ''),
        ))
        loader.stats['processed'] += 1

    # Insert into database
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # Clear existing data
            cur.execute("TRUNCATE TABLE activity_codes CASCADE")

        inserted = bulk_insert(
            conn,
            'activity_codes',
            ['code', 'name', 'name_en', 'level', 'parent_code', 'notes'],
            data,
        )
        conn.commit()
        loader.stats['inserted'] = inserted
        logger.info(f"Loaded {inserted} EVRK codes")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error loading EVRK codes: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("EVRK codes")
    return loader.stats


def load_uuid_mapping(data_dir: Path = None) -> dict:
    """
    Load UUID to ja_kodas mapping into uuid_mapping table.

    This is CRITICAL for linking financial data to companies.

    Returns:
        dict with statistics
    """
    loader = BaseLoader(data_dir)
    filepath = loader.get_filepath('JuridinisAsmuo_mapping.csv')

    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return loader.stats

    logger.info(f"Loading UUID mapping from {filepath.name}")

    conn = get_connection()

    try:
        # Clear existing data
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE uuid_mapping CASCADE")

        # Process in chunks for memory efficiency
        for chunk in ChunkedCSVReader(filepath):
            data = []
            for _, row in chunk.iterrows():
                uuid_val = str(row.get('_id', '')).strip()
                company_code = str(row.get('ja_kodas', '')).strip()

                if not uuid_val or not company_code:
                    loader.stats['skipped'] += 1
                    continue

                # Validate UUID format (basic check)
                if len(uuid_val) != 36 or uuid_val.count('-') != 4:
                    loader.stats['skipped'] += 1
                    continue

                data.append((
                    uuid_val,
                    company_code,
                    row.get('ja_pavadinimas', ''),
                ))
                loader.stats['processed'] += 1

            if data:
                inserted = bulk_insert(
                    conn,
                    'uuid_mapping',
                    ['uuid', 'company_code', 'company_name'],
                    data,
                    on_conflict="ON CONFLICT (uuid) DO NOTHING"
                )
                loader.stats['inserted'] += inserted

        conn.commit()
        logger.info(f"Loaded {loader.stats['inserted']} UUID mappings")

    except Exception as e:
        conn.rollback()
        loader.stats['errors'] += 1
        logger.error(f"Error loading UUID mapping: {e}")
        raise
    finally:
        conn.close()

    loader.log_stats("UUID mapping")
    return loader.stats


def get_uuid_to_code_map(conn) -> dict:
    """
    Get UUID to company_code mapping from database.

    Returns:
        dict mapping UUID string to company_code string
    """
    with conn.cursor() as cur:
        cur.execute("SELECT uuid::text, company_code FROM uuid_mapping")
        return {row[0]: row[1] for row in cur.fetchall()}


def get_code_to_id_map(conn, country_code: str = 'LT') -> dict:
    """
    Get company_code to company id mapping from database.

    Returns:
        dict mapping company_code to internal id
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT company_code, id FROM companies WHERE country_code = %s",
            (country_code,)
        )
        return {row[0]: row[1] for row in cur.fetchall()}
