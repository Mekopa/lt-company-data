#!/usr/bin/env python3
"""Generate an API key and store it in the database."""

import hashlib
import secrets
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg2
from dotenv import load_dotenv

load_dotenv()


def hash_api_key(key: str) -> str:
    """Hash an API key for storage."""
    return hashlib.sha256(key.encode()).hexdigest()


def generate_api_key(tier: str = "standard") -> tuple[str, str, str]:
    """Generate a new API key."""
    raw_key = secrets.token_urlsafe(32)
    key = f"sk_{tier}_{raw_key}"
    key_hash = hash_api_key(key)
    key_prefix = key[:12]
    return key, key_hash, key_prefix


def main():
    tier = sys.argv[1] if len(sys.argv) > 1 else "standard"
    name = sys.argv[2] if len(sys.argv) > 2 else "Test Key"

    # Generate key
    key, key_hash, key_prefix = generate_api_key(tier)

    # Connect to database
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5433"),
        dbname=os.getenv("DB_NAME", "companies"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
    )

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO api_keys (key_hash, key_prefix, name, tier, owner_email)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (key_hash, key_prefix, name, tier, "admin@localhost"),
            )
            key_id = cur.fetchone()[0]
            conn.commit()

        print(f"\n{'='*60}")
        print("API KEY GENERATED SUCCESSFULLY")
        print(f"{'='*60}")
        print(f"\nKey ID:    {key_id}")
        print(f"Tier:      {tier}")
        print(f"Name:      {name}")
        print(f"\nAPI Key:   {key}")
        print(f"\n{'='*60}")
        print("IMPORTANT: Save this key securely. It cannot be retrieved later.")
        print(f"{'='*60}\n")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
