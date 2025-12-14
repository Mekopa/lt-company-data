"""
Production scraper for rekvizitai.vz.lt contact data.

Features:
- Parallel workers for faster scraping
- Resume capability (tracks progress in database)
- Extracts: email, phone, website, socials, manager, rating, description
- Flags failed scrapes for later review

Usage:
    # Run with default settings (5 workers)
    python -m etl.scrapers.rekvizitai_scraper

    # Run with custom settings
    python -m etl.scrapers.rekvizitai_scraper --workers 10 --delay 0.2

    # Check progress
    python -m etl.scrapers.rekvizitai_scraper --status
"""

import argparse
import json
import logging
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

from etl.loaders.base import get_connection

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURATION
# ============================================================

BASE_URL = "https://rekvizitai.vz.lt/en/company"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# Legal forms to remove from company names when generating slugs
LEGAL_FORMS = [
    # Abbreviations
    'UAB', 'AB', 'MB', 'VšĮ', 'IĮ', 'TŪB', 'KŪB', 'ŽŪB', 'SB', 'BĮ',
    # Full names
    'Individuali įmonė',
    'Uždaroji akcinė bendrovė',
    'Akcinė bendrovė',
    'Mažoji bendrija',
    'Viešoji įstaiga',
    'Tikroji ūkinė bendrija',
    'Komanditinė ūkinė bendrija',
    'Žemės ūkio bendrovė',
    'Kooperatinė bendrovė',
    'Labdaros ir paramos fondas',
    'Asociacija',
    'Profesinė sąjunga',
    'Biudžetinė įstaiga',
    'Sodininkų bendrija',
    'Daugiabučio namo savininkų bendrija',
    'Garažų eksploatavimo bendrija',
    'Garažų bendrija',
    'Bendrija',
]

# Lithuanian character to ASCII mapping
LT_TO_ASCII = {
    'ą': 'a', 'č': 'c', 'ę': 'e', 'ė': 'e', 'į': 'i',
    'š': 's', 'ų': 'u', 'ū': 'u', 'ž': 'z',
    'Ą': 'a', 'Č': 'c', 'Ę': 'e', 'Ė': 'e', 'Į': 'i',
    'Š': 's', 'Ų': 'u', 'Ū': 'u', 'Ž': 'z',
}


# ============================================================
# DATA CLASSES
# ============================================================

@dataclass
class ScrapedContact:
    """Represents scraped contact data from a company page."""
    company_id: int
    company_code: str
    source_url: str

    # Contact info
    email: Optional[str] = None
    website: Optional[str] = None
    phones: Optional[List[str]] = None

    # Social media
    facebook: Optional[str] = None
    linkedin: Optional[str] = None
    instagram: Optional[str] = None
    twitter: Optional[str] = None
    youtube: Optional[str] = None

    # Additional data
    manager_name: Optional[str] = None
    rating: Optional[float] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None


# ============================================================
# SLUG GENERATION
# ============================================================

def generate_slug(name: str) -> str:
    """
    Convert company name to rekvizitai.vz.lt URL slug.

    Transformation rules:
    1. Remove legal forms (UAB, AB, etc.)
    2. Remove quotes and punctuation
    3. Convert Lithuanian characters to ASCII
    4. Lowercase everything
    5. Replace spaces with underscores
    6. Clean up multiple underscores
    """
    if not name:
        return ""

    slug = name

    # Remove legal forms (case-insensitive, word boundaries)
    for lf in sorted(LEGAL_FORMS, key=len, reverse=True):  # Longest first
        pattern = rf'\b{re.escape(lf)}\b'
        slug = re.sub(pattern, '', slug, flags=re.IGNORECASE)

    # Remove quotes, commas, periods, dashes, parentheses, etc.
    slug = re.sub(r'["\',\.\-\(\)\[\]\/\\&:;!?#@]', '', slug)

    # Convert Lithuanian characters to ASCII
    for lt_char, ascii_char in LT_TO_ASCII.items():
        slug = slug.replace(lt_char, ascii_char)

    # Lowercase
    slug = slug.lower()

    # Replace spaces and multiple spaces with single underscore
    slug = re.sub(r'\s+', '_', slug)

    # Remove any remaining non-alphanumeric characters except underscore
    slug = re.sub(r'[^a-z0-9_]', '', slug)

    # Clean up multiple underscores
    slug = re.sub(r'_+', '_', slug)

    # Trim leading/trailing underscores
    slug = slug.strip('_')

    return slug


# ============================================================
# PAGE PARSING
# ============================================================

def parse_company_page(html: str, company_id: int, company_code: str, url: str) -> ScrapedContact:
    """
    Parse company page HTML and extract all contact data.
    """
    soup = BeautifulSoup(html, 'html.parser')
    contact = ScrapedContact(
        company_id=company_id,
        company_code=company_code,
        source_url=url
    )

    # 1. Extract JSON-LD structured data
    for script in soup.find_all('script', type='application/ld+json'):
        try:
            data = json.loads(script.string)
            contact.email = data.get('email')
            contact.website = data.get('url')
            contact.logo_url = data.get('logo')

            # Employees from structured data
            emp = data.get('numberOfEmployees')
            if isinstance(emp, dict):
                pass  # We don't need employees, we have it in DB

            # Rating
            rating = data.get('aggregateRating')
            if isinstance(rating, dict):
                try:
                    contact.rating = float(rating.get('ratingValue', 0))
                except (ValueError, TypeError):
                    pass
            break
        except (json.JSONDecodeError, TypeError):
            pass

    # 2. Extract phone numbers from tel: links
    phones = []
    for a in soup.find_all('a', href=re.compile(r'^tel:')):
        phone = a.get('href', '').replace('tel:', '').strip()
        if phone and phone not in phones:
            phones.append(phone)
    if phones:
        contact.phones = phones

    # 3. Extract social media links
    for a in soup.find_all('a', href=re.compile(r'facebook\.com|linkedin\.com|instagram\.com|twitter\.com|youtube\.com', re.I)):
        href = a.get('href', '')
        if 'facebook.com' in href.lower() and not contact.facebook:
            contact.facebook = href
        elif 'linkedin.com' in href.lower() and not contact.linkedin:
            contact.linkedin = href
        elif 'instagram.com' in href.lower() and not contact.instagram:
            contact.instagram = href
        elif 'twitter.com' in href.lower() and not contact.twitter:
            contact.twitter = href
        elif 'youtube.com' in href.lower() and not contact.youtube:
            contact.youtube = href

    # 4. Extract manager name
    text = soup.get_text()
    manager_match = re.search(
        r'Manager\s*:?\s*([A-ZĖŲŪĮŠŽČĄĘ][a-zėųūįšžčąę]+\s+[A-ZĖŲŪĮŠŽČĄĘ][a-zėųūįšžčąę]+)',
        text
    )
    if manager_match:
        contact.manager_name = manager_match.group(1).strip()

    # 5. Extract meta description (summary paragraph)
    meta = soup.find('meta', attrs={'name': 'description'})
    if meta:
        contact.description = meta.get('content', '')[:1000]

    return contact


# ============================================================
# SCRAPING FUNCTIONS
# ============================================================

def scrape_company(
    queue_id: int,
    company_id: int,
    company_code: str,
    company_name: str,
    delay: float = 0.3
) -> Tuple[bool, Optional[ScrapedContact], int, Optional[str]]:
    """
    Scrape a single company from rekvizitai.vz.lt.

    Returns:
        (success, contact_data, http_status, error_message)
    """
    slug = generate_slug(company_name)

    if not slug:
        return False, None, 0, "empty_slug"

    url = f"{BASE_URL}/{slug}/"

    try:
        resp = requests.get(
            url,
            timeout=15,
            headers={
                'User-Agent': USER_AGENT,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            }
        )

        # Rate limiting - wait after request
        time.sleep(delay)

        if resp.status_code == 200:
            contact = parse_company_page(resp.text, company_id, company_code, url)
            return True, contact, 200, None
        elif resp.status_code == 500:
            # Company not found on rekvizitai (they return 500 for missing pages)
            return False, None, 500, "not_found"
        else:
            return False, None, resp.status_code, f"http_{resp.status_code}"

    except requests.exceptions.Timeout:
        return False, None, 0, "timeout"
    except requests.exceptions.RequestException as e:
        return False, None, 0, str(e)[:200]


def save_contact(conn, contact: ScrapedContact):
    """Save scraped contact to database."""
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO company_contacts (
            company_id, company_code, source_url,
            email, website, phones,
            facebook, linkedin, instagram, twitter, youtube,
            manager_name, rekvizitai_rating, logo_url, description
        ) VALUES (
            %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        ON CONFLICT (company_id) DO UPDATE SET
            email = EXCLUDED.email,
            website = EXCLUDED.website,
            phones = EXCLUDED.phones,
            facebook = EXCLUDED.facebook,
            linkedin = EXCLUDED.linkedin,
            instagram = EXCLUDED.instagram,
            twitter = EXCLUDED.twitter,
            youtube = EXCLUDED.youtube,
            manager_name = EXCLUDED.manager_name,
            rekvizitai_rating = EXCLUDED.rekvizitai_rating,
            logo_url = EXCLUDED.logo_url,
            description = EXCLUDED.description,
            updated_at = NOW()
    """, (
        contact.company_id, contact.company_code, contact.source_url,
        contact.email, contact.website, contact.phones,
        contact.facebook, contact.linkedin, contact.instagram, contact.twitter, contact.youtube,
        contact.manager_name, contact.rating, contact.logo_url, contact.description
    ))

    conn.commit()
    cur.close()


def update_queue_status(conn, queue_id: int, status: str, http_status: int, error: str, slug: str):
    """Update scrape queue status."""
    cur = conn.cursor()
    cur.execute("""
        UPDATE scrape_queue
        SET status = %s,
            attempts = attempts + 1,
            last_attempt_at = NOW(),
            last_http_status = %s,
            last_error = %s,
            generated_slug = %s,
            completed_at = CASE WHEN %s IN ('success', 'skipped') THEN NOW() ELSE completed_at END
        WHERE id = %s
    """, (status, http_status, error, slug, status, queue_id))
    conn.commit()
    cur.close()


# ============================================================
# WORKER FUNCTION
# ============================================================

def worker(batch: List[Tuple], delay: float, worker_id: int) -> Dict:
    """
    Worker function that processes a batch of companies.
    """
    conn = get_connection()
    stats = {'success': 0, 'failed': 0, 'skipped': 0}

    for queue_id, company_id, company_code, company_name in batch:
        slug = generate_slug(company_name)
        success, contact, http_status, error = scrape_company(
            queue_id, company_id, company_code, company_name, delay
        )

        if success and contact:
            save_contact(conn, contact)
            update_queue_status(conn, queue_id, 'success', http_status, None, slug)
            stats['success'] += 1
        elif http_status == 500:
            # Company not on rekvizitai - mark as skipped (won't retry)
            update_queue_status(conn, queue_id, 'skipped', http_status, error, slug)
            stats['skipped'] += 1
        else:
            # Other errors - mark as failed (can retry)
            update_queue_status(conn, queue_id, 'failed', http_status, error, slug)
            stats['failed'] += 1

    conn.close()
    return stats


# ============================================================
# MAIN SCRAPER
# ============================================================

def get_pending_batch(conn, batch_size: int) -> List[Tuple]:
    """Get next batch of companies to scrape."""
    cur = conn.cursor()
    cur.execute("""
        SELECT id, company_id, company_code, company_name
        FROM scrape_queue
        WHERE status = 'pending'
          AND attempts < 3
        ORDER BY id
        LIMIT %s
    """, (batch_size,))
    batch = cur.fetchall()
    cur.close()
    return batch


def get_progress(conn) -> Dict:
    """Get current scraping progress."""
    cur = conn.cursor()
    cur.execute("""
        SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE status = 'pending') AS pending,
            COUNT(*) FILTER (WHERE status = 'success') AS success,
            COUNT(*) FILTER (WHERE status = 'failed') AS failed,
            COUNT(*) FILTER (WHERE status = 'skipped') AS skipped
        FROM scrape_queue
    """)
    row = cur.fetchone()
    cur.close()

    total, pending, success, failed, skipped = row
    done = success + failed + skipped

    return {
        'total': total,
        'pending': pending,
        'success': success,
        'failed': failed,
        'skipped': skipped,
        'done': done,
        'progress_pct': round(100 * done / total, 2) if total > 0 else 0,
        'success_rate': round(100 * success / (success + skipped), 2) if (success + skipped) > 0 else 0,
    }


def populate_queue():
    """Populate scrape queue from companies table."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO scrape_queue (company_id, company_code, company_name)
        SELECT c.id, c.company_code, c.name
        FROM companies c
        WHERE c.name IS NOT NULL
          AND c.name != ''
          AND NOT EXISTS (
              SELECT 1 FROM scrape_queue sq WHERE sq.company_id = c.id
          )
        ON CONFLICT (company_id) DO NOTHING
    """)

    inserted = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()

    return inserted


def run_scraper(workers: int = 5, delay: float = 0.3, batch_size: int = 100):
    """
    Run the scraper with parallel workers.
    """
    logger.info(f"Starting scraper with {workers} workers, {delay}s delay")

    conn = get_connection()
    progress = get_progress(conn)

    if progress['total'] == 0:
        logger.info("Queue is empty, populating from companies table...")
        inserted = populate_queue()
        logger.info(f"Added {inserted} companies to queue")
        progress = get_progress(conn)

    logger.info(f"Queue status: {progress['done']}/{progress['total']} done ({progress['progress_pct']}%)")
    logger.info(f"Success: {progress['success']}, Skipped: {progress['skipped']}, Failed: {progress['failed']}")

    if progress['pending'] == 0:
        logger.info("No pending companies to scrape!")
        conn.close()
        return

    # Process in batches
    total_stats = {'success': 0, 'failed': 0, 'skipped': 0}
    batch_num = 0

    while True:
        # Get next batch
        batch = get_pending_batch(conn, batch_size * workers)
        if not batch:
            break

        batch_num += 1
        logger.info(f"Processing batch {batch_num} ({len(batch)} companies)...")

        # Split batch among workers
        chunks = [batch[i::workers] for i in range(workers)]
        chunks = [c for c in chunks if c]  # Remove empty chunks

        # Run workers in parallel
        with ThreadPoolExecutor(max_workers=len(chunks)) as executor:
            futures = [
                executor.submit(worker, chunk, delay, i)
                for i, chunk in enumerate(chunks)
            ]

            for future in as_completed(futures):
                stats = future.result()
                total_stats['success'] += stats['success']
                total_stats['failed'] += stats['failed']
                total_stats['skipped'] += stats['skipped']

        # Log progress
        progress = get_progress(conn)
        logger.info(
            f"Progress: {progress['done']}/{progress['total']} ({progress['progress_pct']}%) | "
            f"Success: {progress['success']} | Skipped: {progress['skipped']} | Failed: {progress['failed']}"
        )

    conn.close()
    logger.info(f"Scraping complete! Final stats: {total_stats}")


def show_status():
    """Show current scraping status."""
    conn = get_connection()
    progress = get_progress(conn)

    print("\n" + "=" * 60)
    print("REKVIZITAI.VZ.LT SCRAPER STATUS")
    print("=" * 60)
    print(f"Total in queue:    {progress['total']:,}")
    print(f"Pending:           {progress['pending']:,}")
    print(f"Completed:         {progress['done']:,} ({progress['progress_pct']}%)")
    print()
    print("Results breakdown:")
    print(f"  Success:         {progress['success']:,}")
    print(f"  Skipped (404):   {progress['skipped']:,}")
    print(f"  Failed:          {progress['failed']:,}")
    print()
    if progress['success'] + progress['skipped'] > 0:
        print(f"Success rate:      {progress['success_rate']}% (of found companies)")

    # Estimate time remaining
    if progress['pending'] > 0 and progress['done'] > 0:
        # Rough estimate based on progress
        print()
        print(f"Remaining:         {progress['pending']:,} companies")

    conn.close()


# ============================================================
# CLI
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='Scrape contact data from rekvizitai.vz.lt')
    parser.add_argument('--workers', type=int, default=5, help='Number of parallel workers (default: 5)')
    parser.add_argument('--delay', type=float, default=0.3, help='Delay between requests in seconds (default: 0.3)')
    parser.add_argument('--batch-size', type=int, default=100, help='Batch size per worker (default: 100)')
    parser.add_argument('--status', action='store_true', help='Show current status and exit')
    parser.add_argument('--populate', action='store_true', help='Populate queue and exit')

    args = parser.parse_args()

    if args.status:
        show_status()
    elif args.populate:
        inserted = populate_queue()
        print(f"Added {inserted} companies to scrape queue")
    else:
        run_scraper(
            workers=args.workers,
            delay=args.delay,
            batch_size=args.batch_size
        )


if __name__ == '__main__':
    main()
