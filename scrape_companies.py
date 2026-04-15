"""
scrape_companies.py
-------------------
Uses TinyFish agents to find company job board URLs for Lever and Greenhouse
via Google dorks, then appends new entries to companies_results.csv.

Usage:
    python scrape_companies.py
    python scrape_companies.py --output companies_results.csv
"""

import csv
import time
import argparse
import json
import re
from urllib.parse import urlparse, unquote

from tinyfish import TinyFish, EventType, RunStatus
from dotenv import load_dotenv
import os

load_dotenv()

OUTPUT_FILE = "companies_results.csv"

PLATFORMS = {
    "lever": {
        "domain": "jobs.lever.co",
        "dorks": [
            "site:jobs.lever.co engineering",
            "site:jobs.lever.co software",
            "site:jobs.lever.co data",
        ],
    },
    "greenhouse": {
        "domain": "boards.greenhouse.io",
        "dorks": [
            "site:boards.greenhouse.io engineering",
            "site:boards.greenhouse.io software",
            "site:boards.greenhouse.io data",
        ],
    },
}


def extract_company_url(url: str, domain: str) -> str | None:
    try:
        parsed = urlparse(url)
        if domain not in parsed.netloc:
            return None
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            slug = unquote(parts[0]).lower().strip()
            if slug:
                return f"https://{domain}/{slug}"
    except Exception:
        pass
    return None


def run_agent(client: TinyFish, query: str, domain: str) -> set[str]:
    urls = set()
    try:
        with client.agent.stream(
            url=f"https://www.google.com/search?q={query.replace(' ', '+')}",
            goal=(
                "Extract all result URLs that are on the domain "
                f"{domain}. "
                "Return them as a JSON object with a key 'urls' containing a list of strings."
            ),
            browser_profile="stealth",
        ) as stream:
            for event in stream:
                if event.type == EventType.COMPLETE:
                    if event.status != RunStatus.COMPLETED:
                        print(f"  Status: {event.status}", end=" ")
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
                        company_url = extract_company_url(url, domain)
                        if company_url:
                            urls.add(company_url)
    except Exception as e:
        print(f"  Error: {e}", end=" ")
    return urls


def load_existing(path: str) -> set[str]:
    existing = set()
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                u = row.get("company_url", "").strip().lower()
                if u:
                    existing.add(u)
    except FileNotFoundError:
        pass
    return existing


def append_to_csv(new_urls: set[str], existing: set[str], path: str) -> int:
    all_urls = sorted(existing | {u.lower() for u in new_urls}, key=str.lower)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["company_url"])
        for u in all_urls:
            writer.writerow([u])
    added = len(new_urls - existing)
    return added


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=OUTPUT_FILE)
    args = parser.parse_args()

    if not os.getenv("TINYFISH_API_KEY"):
        raise SystemExit("TINYFISH_API_KEY not set in .env")

    client = TinyFish()
    existing = load_existing(args.output)
    print(f"Existing companies: {len(existing)}\n")

    all_new: set[str] = set()

    for platform, config in PLATFORMS.items():
        domain = config["domain"]
        print(f"=== {platform.upper()} ({domain}) ===")
        for i, query in enumerate(config["dorks"]):
            if i > 0:
                time.sleep(15)
            print(f"  Query: {query!r} ...", end=" ", flush=True)
            urls = run_agent(client, query, domain)
            new = urls - existing - all_new
            all_new |= urls
            print(f"{len(urls)} found ({len(new)} new)")
        print()

    added = append_to_csv(all_new, existing, args.output)
    total = len(existing) + added
    print(f"Added {added} new companies. Total: {total} -> {args.output}")


if __name__ == "__main__":
    main()
