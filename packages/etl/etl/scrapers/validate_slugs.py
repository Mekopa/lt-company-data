"""
Validation scraper for rekvizitai.vz.lt slug generation.

Tests slug generation accuracy by scraping 100 random companies
from our database against rekvizitai.vz.lt.

Usage:
    python -m etl.scrapers.validate_slugs
"""

import re
import time
import requests
import logging
from typing import Dict, List, Any

from etl.loaders.base import get_connection

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Legal forms to remove from company names
LEGAL_FORMS = [
    # Common abbreviations
    'UAB', 'AB', 'MB', 'VšĮ', 'IĮ', 'TŪB', 'KŪB', 'ŽŪB',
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
    # English variants (some companies use these)
    'Private Limited Company',
    'Public Limited Company',
]

# Lithuanian character to ASCII mapping
LT_TO_ASCII = {
    'ą': 'a', 'č': 'c', 'ę': 'e', 'ė': 'e', 'į': 'i',
    'š': 's', 'ų': 'u', 'ū': 'u', 'ž': 'z',
    'Ą': 'a', 'Č': 'c', 'Ę': 'e', 'Ė': 'e', 'Į': 'i',
    'Š': 's', 'Ų': 'u', 'Ū': 'u', 'Ž': 'z',
}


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
    slug = name

    # Remove legal forms (case-insensitive, word boundaries)
    for lf in LEGAL_FORMS:
        # Use word boundary matching for abbreviations
        pattern = rf'\b{re.escape(lf)}\b'
        slug = re.sub(pattern, '', slug, flags=re.IGNORECASE)

    # Remove quotes, commas, periods, dashes, parentheses
    slug = re.sub(r'["\',\.\-\(\)\[\]\/\\&]', '', slug)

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


def test_slug(company_code: str, name: str, legal_form: str = None) -> Dict[str, Any]:
    """
    Test if generated slug works against rekvizitai.vz.lt.

    Returns dict with:
        - company_code, name, legal_form, slug, url
        - status (HTTP status code or None)
        - success (bool)
        - has_email, has_phone (if successful)
        - error (if exception)
    """
    slug = generate_slug(name)
    url = f"https://rekvizitai.vz.lt/en/company/{slug}/"

    try:
        resp = requests.get(
            url,
            timeout=10,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            }
        )

        is_success = resp.status_code == 200

        result = {
            'company_code': company_code,
            'name': name,
            'legal_form': legal_form,
            'slug': slug,
            'url': url,
            'status': resp.status_code,
            'success': is_success,
        }

        if is_success:
            # Check for contact info presence (JSON-LD format)
            result['has_email'] = '"email":' in resp.text or 'mailto:' in resp.text
            result['has_phone'] = 'tel:' in resp.text or '"telephone":' in resp.text
            result['has_website'] = '"url":' in resp.text or 'itemprop="url"' in resp.text

        return result

    except requests.exceptions.Timeout:
        return {
            'company_code': company_code,
            'name': name,
            'legal_form': legal_form,
            'slug': slug,
            'url': url,
            'status': None,
            'success': False,
            'error': 'timeout'
        }
    except requests.exceptions.RequestException as e:
        return {
            'company_code': company_code,
            'name': name,
            'legal_form': legal_form,
            'slug': slug,
            'url': url,
            'status': None,
            'success': False,
            'error': str(e)
        }


def get_random_companies(count: int = 100) -> List[tuple]:
    """Query random companies from the database."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT company_code, name, legal_form
        FROM company_overview
        WHERE name IS NOT NULL
          AND name != ''
        ORDER BY RANDOM()
        LIMIT %s
    """, (count,))

    companies = cur.fetchall()
    cur.close()
    conn.close()

    return companies


def run_validation(count: int = 100, delay: float = 0.5):
    """
    Run validation scraping on random companies.

    Args:
        count: Number of companies to test
        delay: Delay between requests in seconds
    """
    logger.info(f"Starting validation on {count} random companies...")

    # Get random companies
    companies = get_random_companies(count)
    logger.info(f"Selected {len(companies)} companies from database")

    results = []

    for i, (company_code, name, legal_form) in enumerate(companies, 1):
        result = test_slug(company_code, name, legal_form)
        results.append(result)

        # Print progress
        status = "\033[92m✓\033[0m" if result['success'] else "\033[91m✗\033[0m"
        print(f"[{i:3d}/{count}] {status} {result['slug'][:40]:<40} → {result['status']}")

        # Rate limiting - be polite
        if i < len(companies):
            time.sleep(delay)

    # Calculate statistics
    total = len(results)
    success_count = sum(1 for r in results if r['success'])
    with_email = sum(1 for r in results if r.get('has_email'))
    with_phone = sum(1 for r in results if r.get('has_phone'))
    with_website = sum(1 for r in results if r.get('has_website'))

    # Group failures by status code
    failures = [r for r in results if not r['success']]
    failure_by_status = {}
    for f in failures:
        status = f.get('status') or f.get('error', 'unknown')
        failure_by_status[status] = failure_by_status.get(status, 0) + 1

    # Print summary
    print("\n" + "=" * 60)
    print("VALIDATION RESULTS")
    print("=" * 60)
    print(f"Total tested:     {total}")
    print(f"Successful:       {success_count} ({success_count/total*100:.1f}%)")
    print(f"Failed:           {total - success_count} ({(total-success_count)/total*100:.1f}%)")
    print()
    print("Contact data availability (among successful):")
    if success_count > 0:
        print(f"  With email:     {with_email} ({with_email/success_count*100:.1f}%)")
        print(f"  With phone:     {with_phone} ({with_phone/success_count*100:.1f}%)")
        print(f"  With website:   {with_website} ({with_website/success_count*100:.1f}%)")

    if failure_by_status:
        print()
        print("Failure breakdown:")
        for status, count in sorted(failure_by_status.items(), key=lambda x: -x[1]):
            print(f"  {status}: {count}")

    # Show sample failures for analysis
    if failures:
        print()
        print("Sample failures (first 10):")
        print("-" * 60)
        for f in failures[:10]:
            legal = f.get('legal_form', '')[:10] if f.get('legal_form') else ''
            error = f.get('error', f.get('status', '?'))
            print(f"  [{legal:10}] {f['name'][:35]:<35}")
            print(f"             → {f['slug'][:35]} ({error})")

    return results


if __name__ == '__main__':
    run_validation(count=100, delay=0.5)
