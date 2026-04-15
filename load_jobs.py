"""
load_jobs.py
------------
Reads companies_results.csv, fetches jobs from the appropriate ATS API
(Ashby, Lever, Greenhouse), and upserts them into jobs.db.

Usage:
    python load_jobs.py
    python load_jobs.py --input companies_results.csv --db jobs.db
"""

import csv
import sqlite3
import time
import argparse

from fetch_jobs import fetch_jobs


def detect_ats(company_url: str) -> str:
    if "ashbyhq.com" in company_url:
        return "ashby"
    elif "lever.co" in company_url:
        return "lever"
    elif "greenhouse.io" in company_url:
        return "greenhouse"
    return "unknown"


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            job_url         TEXT PRIMARY KEY,
            ats             TEXT,
            company         TEXT NOT NULL,
            title           TEXT,
            location        TEXT,
            employment_type TEXT,
            published_at    TEXT
        )
    """)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(jobs)")]
    if "ats" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN ats TEXT")
        conn.execute("UPDATE jobs SET ats = 'ashby' WHERE ats IS NULL")
    if "first_seen" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN first_seen TEXT")
    conn.commit()


def upsert_jobs(conn: sqlite3.Connection, ats: str, company: str, jobs: list[tuple]) -> int:
    conn.executemany("""
        INSERT INTO jobs (job_url, ats, company, title, location, employment_type, published_at, first_seen)
        VALUES (?, ?, ?, ?, ?, ?, ?, date('now', 'localtime'))
        ON CONFLICT(job_url) DO UPDATE SET
            ats=excluded.ats,
            company=excluded.company,
            title=excluded.title,
            location=excluded.location,
            employment_type=excluded.employment_type,
            published_at=excluded.published_at
    """, [(url, ats, company, title, loc, emp, str(pub)) for title, loc, emp, pub, url in jobs])
    conn.commit()
    return len(jobs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="companies_results.csv")
    parser.add_argument("--db", default="jobs.db")
    args = parser.parse_args()

    with open(args.input, newline="", encoding="utf-8") as f:
        companies = [row["company_url"].strip() for row in csv.DictReader(f) if row["company_url"].strip()]

    print(f"Loading jobs for {len(companies)} companies into {args.db}...\n")

    conn = sqlite3.connect(args.db)
    init_db(conn)

    total = 0
    errors = 0
    for company_url in companies:
        slug = company_url.rstrip("/").split("/")[-1]
        ats = detect_ats(company_url)
        print(f"  [{ats}] {slug} ...", end=" ", flush=True)
        try:
            jobs = fetch_jobs(company_url)
            upserted = upsert_jobs(conn, ats, slug, jobs)
            total += upserted
            print(f"{upserted} jobs | total: {total}")
        except Exception as e:
            print(f"ERROR: {e}")
            errors += 1
        time.sleep(0.2)

    conn.close()
    print(f"\nDone. {total} jobs loaded, {errors} companies failed.")
    print(f"Database: {args.db}")


if __name__ == "__main__":
    main()
