"""
ashby_scraper.py
----------------
Queries Common Crawl indexes to find unique Ashby company identifiers
from jobs.ashbyhq.com, then saves results as a CSV.

Usage:
    python ashby_scraper.py
    python ashby_scraper.py --indexes 5 --output companies.csv
    python ashby_scraper.py --output my_list.csv

Requirements:
    pip install requests
"""

import csv
import json
import time
import argparse
from urllib.parse import urlparse, unquote

import requests

COMMONCRAWL_COLLINFO = "https://index.commoncrawl.org/collinfo.json"
TARGET_DOMAIN = "jobs.ashbyhq.com"
ASHBY_API_BASE = "https://api.ashbyhq.com/posting-api/job-board"
ASHBY_JOBS_BASE = "https://jobs.ashbyhq.com"


def get_crawl_indexes(n: int) -> list[str]:
    r = requests.get(COMMONCRAWL_COLLINFO, timeout=15)
    r.raise_for_status()
    return [entry["id"] for entry in r.json()[:n]]


def fetch_index(index_id: str, limit: int = 500) -> set[str]:
    ids = set()
    for attempt in range(3):
        try:
            r = requests.get(
                f"https://index.commoncrawl.org/{index_id}",
                params={"url": f"{TARGET_DOMAIN}/*", "output": "json", "limit": limit},
                timeout=90,
            )
            if r.status_code == 200:
                for line in r.text.strip().splitlines():
                    try:
                        url = json.loads(line).get("url", "")
                        parsed = urlparse(url)
                        parts = [p for p in parsed.path.split("/") if p]
                        if parts:
                            ids.add(unquote(parts[0]))
                    except Exception:
                        pass
                return ids
            print(f"  HTTP {r.status_code} from {index_id}")
            return ids
        except Exception as e:
            print(f"  Attempt {attempt + 1} error: {e}")
            time.sleep(3)
    return ids


def scrape_identifiers(num_indexes: int = 6) -> list[str]:
    print("Fetching available Common Crawl indexes...")
    indexes = get_crawl_indexes(num_indexes)
    print(f"Using {len(indexes)} indexes: {', '.join(indexes)}\n")

    all_ids: set[str] = set()
    for idx in indexes:
        print(f"  {idx}...", end=" ", flush=True)
        ids = fetch_index(idx)
        new = ids - all_ids
        all_ids |= ids
        print(f"{len(ids)} found ({len(new)} new) | running total: {len(all_ids)}")
        time.sleep(1)

    return sorted(all_ids, key=str.lower)


def save_csv(identifiers: list[str], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["identifier", "jobs_url", "api_url"])
        for ident in identifiers:
            writer.writerow([
                ident,
                f"{ASHBY_JOBS_BASE}/{ident}",
                f"{ASHBY_API_BASE}/{ident}",
            ])


def main():
    parser = argparse.ArgumentParser(
        description="Extract Ashby company identifiers via Common Crawl."
    )
    parser.add_argument(
        "--indexes",
        type=int,
        default=6,
        help="Number of recent Common Crawl indexes to query (default: 6)",
    )
    parser.add_argument(
        "--output",
        default="companies.csv",
        help="Output CSV file path (default: companies.csv)",
    )
    args = parser.parse_args()

    identifiers = scrape_identifiers(num_indexes=args.indexes)

    print(f"\nFound {len(identifiers)} unique company identifiers.")
    save_csv(identifiers, args.output)
    print(f"Saved to {args.output}")


if __name__ == "__main__":
    main()
