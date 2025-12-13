"""Base loader utilities for ETL pipeline."""

import logging
from pathlib import Path
from typing import Iterator, Optional, Dict, Any

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from ..config import Config, FILE_CONFIGS

logger = logging.getLogger(__name__)


def get_connection():
    """Get a new database connection."""
    return psycopg2.connect(**Config.get_db_params())


class ChunkedCSVReader:
    """Memory-efficient CSV reader for large files."""

    def __init__(
        self,
        filepath: Path,
        chunk_size: int = None,
        usecols: Optional[list] = None,
        dtype: Optional[Dict[str, Any]] = None,
    ):
        self.filepath = Path(filepath)
        self.chunk_size = chunk_size or Config.CHUNK_SIZE

        # Get file-specific config
        config = FILE_CONFIGS.get(self.filepath.name, {})
        self.delimiter = config.get('delimiter', ',')
        self.encoding = config.get('encoding', 'utf-8')

        self.usecols = usecols
        self.dtype = dtype or {}

    def __iter__(self) -> Iterator[pd.DataFrame]:
        """Iterate over chunks of the CSV file."""
        logger.info(f"Reading {self.filepath.name} (delimiter='{self.delimiter}', encoding={self.encoding})")

        reader = pd.read_csv(
            self.filepath,
            delimiter=self.delimiter,
            encoding=self.encoding,
            dtype=self.dtype,
            usecols=self.usecols,
            chunksize=self.chunk_size,
            low_memory=True,
            on_bad_lines='warn',
        )

        for i, chunk in enumerate(reader):
            logger.debug(f"  Chunk {i+1}: {len(chunk)} rows")
            yield chunk

    def read_all(self) -> pd.DataFrame:
        """Read entire file into memory (use with caution for large files)."""
        config = FILE_CONFIGS.get(self.filepath.name, {})
        return pd.read_csv(
            self.filepath,
            delimiter=config.get('delimiter', ','),
            encoding=config.get('encoding', 'utf-8'),
            dtype=self.dtype,
            usecols=self.usecols,
            low_memory=True,
            on_bad_lines='warn',
        )


class BaseLoader:
    """Base class for all data loaders."""

    def __init__(self, data_dir: Path = None):
        self.data_dir = Path(data_dir or Config.DATA_DIR)
        self.stats = {
            'processed': 0,
            'inserted': 0,
            'updated': 0,
            'skipped': 0,
            'errors': 0,
        }

    def get_filepath(self, filename: str) -> Path:
        """Get full path to a data file."""
        return self.data_dir / filename

    def log_stats(self, operation: str):
        """Log operation statistics."""
        logger.info(
            f"{operation}: processed={self.stats['processed']}, "
            f"inserted={self.stats['inserted']}, updated={self.stats['updated']}, "
            f"skipped={self.stats['skipped']}, errors={self.stats['errors']}"
        )


def bulk_insert(conn, table: str, columns: list, data: list, on_conflict: str = None):
    """
    Bulk insert data using execute_values for efficiency.

    Args:
        conn: Database connection
        table: Table name
        columns: List of column names
        data: List of tuples with values
        on_conflict: Optional ON CONFLICT clause (e.g., "DO NOTHING" or "DO UPDATE SET ...")
    """
    if not data:
        return 0

    cols_str = ', '.join(columns)
    query = f"INSERT INTO {table} ({cols_str}) VALUES %s"

    if on_conflict:
        query += f" {on_conflict}"

    with conn.cursor() as cur:
        execute_values(cur, query, data, page_size=1000)

    return len(data)


def upsert(conn, table: str, columns: list, data: list, conflict_columns: list, update_columns: list = None):
    """
    Upsert data (insert or update on conflict).

    Args:
        conn: Database connection
        table: Table name
        columns: List of all column names
        data: List of tuples with values
        conflict_columns: Columns that define uniqueness
        update_columns: Columns to update on conflict (defaults to all non-conflict columns)
    """
    if not data:
        return 0

    if update_columns is None:
        update_columns = [c for c in columns if c not in conflict_columns]

    cols_str = ', '.join(columns)
    conflict_str = ', '.join(conflict_columns)

    if update_columns:
        update_str = ', '.join(f"{c} = EXCLUDED.{c}" for c in update_columns)
        on_conflict = f"ON CONFLICT ({conflict_str}) DO UPDATE SET {update_str}"
    else:
        on_conflict = f"ON CONFLICT ({conflict_str}) DO NOTHING"

    query = f"INSERT INTO {table} ({cols_str}) VALUES %s {on_conflict}"

    with conn.cursor() as cur:
        execute_values(cur, query, data, page_size=1000)

    return len(data)
