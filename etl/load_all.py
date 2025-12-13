#!/usr/bin/env python3
"""
ETL Pipeline Orchestrator for Lithuanian Company Data.

Usage:
    python -m etl.load_all                    # Run full ETL
    python -m etl.load_all --step reference   # Run specific step
    python -m etl.load_all --refresh-view     # Only refresh materialized view

Steps (in order):
    1. reference  - EVRK codes + UUID mapping
    2. companies  - Master company registry (JAR)
    3. employment - SODRA employment data
    4. vat        - VMI VAT information
    5. financials - Profit/Loss + Balance sheets
    6. capital    - Share capital
    7. shareholders - Shareholder counts
    8. views      - Refresh materialized view
"""

import argparse
import logging
import sys
import time
from pathlib import Path

from .config import Config
from .loaders import (
    load_evrk_codes,
    load_uuid_mapping,
    load_companies,
    load_employment,
    update_vat_info,
    load_financial_statements,
    load_capital,
    load_shareholders,
    get_connection,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logger = logging.getLogger(__name__)


def refresh_materialized_view():
    """Refresh the company_overview materialized view."""
    logger.info("Refreshing materialized view...")
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT refresh_company_overview()")
        conn.commit()
        logger.info("Materialized view refreshed successfully")
    except Exception as e:
        conn.rollback()
        logger.error(f"Error refreshing view: {e}")
        raise
    finally:
        conn.close()


def run_step(step: str, data_dir: Path) -> dict:
    """Run a single ETL step."""
    steps = {
        'reference': lambda: {
            'evrk': load_evrk_codes(data_dir),
            'uuid_mapping': load_uuid_mapping(data_dir),
        },
        'companies': lambda: load_companies(data_dir),
        'employment': lambda: load_employment(data_dir),
        'vat': lambda: update_vat_info(data_dir),
        'financials': lambda: load_financial_statements(data_dir),
        'capital': lambda: load_capital(data_dir),
        'shareholders': lambda: load_shareholders(data_dir),
        'views': lambda: refresh_materialized_view(),
    }

    if step not in steps:
        raise ValueError(f"Unknown step: {step}. Valid steps: {list(steps.keys())}")

    logger.info(f"Running step: {step}")
    start = time.time()
    result = steps[step]()
    elapsed = time.time() - start
    logger.info(f"Step {step} completed in {elapsed:.1f}s")
    return result


def run_full_pipeline(data_dir: Path) -> dict:
    """Run the complete ETL pipeline in order."""
    results = {}
    steps = ['reference', 'companies', 'employment', 'vat', 'financials', 'capital', 'shareholders', 'views']

    total_start = time.time()

    for step in steps:
        try:
            results[step] = run_step(step, data_dir)
        except Exception as e:
            logger.error(f"Step {step} failed: {e}")
            results[step] = {'error': str(e)}
            # Continue with next steps or abort?
            # For now, continue to load as much as possible
            continue

    total_elapsed = time.time() - total_start
    logger.info(f"Full pipeline completed in {total_elapsed:.1f}s")

    return results


def print_statistics():
    """Print current database statistics."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM data_statistics")
            row = cur.fetchone()
            if row:
                cols = [desc[0] for desc in cur.description]
                print("\n=== Database Statistics ===")
                for col, val in zip(cols, row):
                    print(f"  {col}: {val}")
    except Exception as e:
        logger.warning(f"Could not get statistics: {e}")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description='Lithuanian Company Data ETL Pipeline')
    parser.add_argument(
        '--step', '-s',
        choices=['reference', 'companies', 'employment', 'vat', 'financials', 'capital', 'shareholders', 'views'],
        help='Run a specific step only'
    )
    parser.add_argument(
        '--data-dir', '-d',
        type=Path,
        default=Config.DATA_DIR,
        help=f'Directory containing data files (default: {Config.DATA_DIR})'
    )
    parser.add_argument(
        '--refresh-view',
        action='store_true',
        help='Only refresh the materialized view'
    )
    parser.add_argument(
        '--stats',
        action='store_true',
        help='Print database statistics and exit'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Validate data directory
    if not args.data_dir.exists():
        logger.error(f"Data directory not found: {args.data_dir}")
        sys.exit(1)

    logger.info(f"Data directory: {args.data_dir}")
    logger.info(f"Database: {Config.DB_HOST}:{Config.DB_PORT}/{Config.DB_NAME}")

    try:
        if args.stats:
            print_statistics()
        elif args.refresh_view:
            refresh_materialized_view()
            print_statistics()
        elif args.step:
            run_step(args.step, args.data_dir)
            print_statistics()
        else:
            run_full_pipeline(args.data_dir)
            print_statistics()

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
