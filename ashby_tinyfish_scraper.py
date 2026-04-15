"""
ashby_tinyfish_scraper.py
--------------------------
Uses TinyFish web agents to find Ashby company identifiers via
Google dorks on jobs.ashbyhq.com.

Usage:
    python ashby_tinyfish_scraper.py
    python ashby_tinyfish_scraper.py --output companies.csv

Requirements:
    pip install tinyfish python-dotenv
    Set TINYFISH_API_KEY in a .env file
"""

import csv
import argparse
import time
import json
import re
from urllib.parse import urlparse

from tinyfish import TinyFish, EventType, RunStatus
from dotenv import load_dotenv
import os

load_dotenv()

ASHBY_API_BASE = "https://api.ashbyhq.com/posting-api/job-board"
ASHBY_JOBS_BASE = "https://jobs.ashbyhq.com"
TARGET_DOMAIN = "jobs.ashbyhq.com"

DORK_QUERIES = [
    "site:jobs.ashbyhq.com engineering",
    "site:jobs.ashbyhq.com software",
    "site:jobs.ashbyhq.com data",
]


def extract_identifier(url: str) -> str | None:
    try:
        parsed = urlparse(url)
        if TARGET_DOMAIN not in parsed.netloc:
            return None
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            return parts[0].lower()
    except Exception:
        pass
    return None


def run_agent(client: TinyFish, query: str) -> set[str]:
    identifiers = set()
    try:
        with client.agent.stream(
            url=f"https://www.google.com/search?q={query.replace(' ', '+')}",
            goal=(
                "Extract all result URLs that are on the domain jobs.ashbyhq.com. "
                "Return them as a JSON object with a key 'urls' containing a list of strings."
            ),
            browser_profile="stealth",
            proxy_config={"enabled": True, "country_code": "US"},
        ) as stream:
            for event in stream:
                if event.type == EventType.COMPLETE:
                    if event.status != RunStatus.COMPLETED:
                        print(f"  Agent ended with status {event.status}", end=" ")
                        break
                    result = event.result_json or {}
                    if "urls" not in result:
                        raw = result.get("result") or getattr(event, "result", "") or ""
                        match = re.search(r"```json\s*(.*?)\s*```", raw, flags=re.DOTALL)
                        try:
                            result = json.loads(match.group(1) if match else raw)
                        except Exception:
                            result = {}
                    for url in result.get("urls", []):
                        ident = extract_identifier(url)
                        if ident:
                            identifiers.add(ident)
    except Exception as e:
        print(f"  Error: {e}", end=" ")
    return identifiers


def load_existing(path: str) -> set[str]:
    existing = set()
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                u = row.get("company_url", "").strip()
                if u:
                    existing.add(u)
    except FileNotFoundError:
        pass
    return existing


def save_csv(identifiers: list[str], path: str) -> None:
    existing = load_existing(path)
    all_urls = sorted(existing | {f"{ASHBY_JOBS_BASE}/{i}" for i in identifiers}, key=str.lower)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["company_url"])
        for url in all_urls:
            writer.writerow([url])


def main():
    parser = argparse.ArgumentParser(
        description="Extract Ashby company identifiers via TinyFish agents."
    )
    parser.add_argument(
        "--output",
        default="companies_results.csv",
        help="Output CSV file path (default: companies_results.csv)",
    )
    args = parser.parse_args()

    if not os.getenv("TINYFISH_API_KEY"):
        raise SystemExit("TINYFISH_API_KEY not set. Add it to your .env file.")

    client = TinyFish()
    all_ids: set[str] = set()

    for i, query in enumerate(DORK_QUERIES):
        if i > 0:
            time.sleep(15)
        print(f"  Agent: {query!r} ...", end=" ", flush=True)
        ids = run_agent(client, query)
        new = ids - all_ids
        all_ids |= ids
        print(f"{len(ids)} found ({len(new)} new) | total: {len(all_ids)}")

    sorted_ids = sorted(all_ids, key=str.lower)
    print(f"\nFound {len(sorted_ids)} unique company identifiers.")
    save_csv(sorted_ids, args.output)
    print(f"Saved to {args.output}")


if __name__ == "__main__":
    main()
