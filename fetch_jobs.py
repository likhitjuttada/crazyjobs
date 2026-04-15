import requests
from datetime import date, datetime


def fetch_jobs(company_url: str) -> list[tuple]:
    """Returns (title, location, employment_type, published_at, job_url) tuples."""
    url = company_url.rstrip("/")
    if "ashbyhq.com" in url:
        return _fetch_ashby(url)
    elif "lever.co" in url:
        return _fetch_lever(url)
    elif "greenhouse.io" in url:
        return _fetch_greenhouse(url)
    else:
        raise ValueError(f"Unknown ATS for URL: {url}")


def _fetch_ashby(company_url: str) -> list[tuple]:
    slug = company_url.split("/")[-1]
    r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", timeout=15)
    r.raise_for_status()
    return [
        (
            job.get("title", ""),
            job.get("location", ""),
            job.get("employmentType", ""),
            date.fromisoformat(job["publishedAt"].split("T")[0]) if job.get("publishedAt") else None,
            job.get("jobUrl", ""),
        )
        for job in r.json().get("jobs", [])
    ]


def _fetch_lever(company_url: str) -> list[tuple]:
    slug = company_url.split("/")[-1]
    r = requests.get(f"https://api.lever.co/v0/postings/{slug}?mode=json", timeout=15)
    r.raise_for_status()
    jobs = r.json() if isinstance(r.json(), list) else []
    return [
        (
            job.get("text", ""),
            job.get("categories", {}).get("location", ""),
            job.get("categories", {}).get("commitment", ""),
            datetime.fromtimestamp(job["createdAt"] / 1000).date() if job.get("createdAt") else None,
            job.get("hostedUrl", ""),
        )
        for job in jobs
    ]


def _fetch_greenhouse(company_url: str) -> list[tuple]:
    slug = company_url.split("/")[-1]
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", timeout=15)
    r.raise_for_status()
    return [
        (
            job.get("title", ""),
            job.get("location", {}).get("name", ""),
            "",
            date.fromisoformat(job["updated_at"].split("T")[0]) if job.get("updated_at") else None,
            job.get("absolute_url", ""),
        )
        for job in r.json().get("jobs", [])
    ]


if __name__ == "__main__":
    for job in fetch_jobs("https://jobs.ashbyhq.com/voxel"):
        print(job)
