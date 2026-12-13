"""
Job sources. Each source has a pure parse_* function (tested offline with fixtures)
and a fetch function that calls the board's public API or feed.

Only official APIs and public feeds are used. Sites whose terms forbid automated
access (LinkedIn, Indeed, Glassdoor, Bayt, GulfTalent, Naukrigulf...) are not
fetched: add those jobs by hand with `job_pipeline.py add` or `import`.
"""

import json
import re
import sys
import xml.etree.ElementTree as ET

from .geo import extract_places, is_worldwide_text
from .http import env
from .models import Job
from .text import html_to_text, parse_date

# ---------------------------------------------------------------- helpers


def _job_type(value) -> str:
    text = " ".join(value) if isinstance(value, (list, tuple)) else str(value or "")
    text = text.lower().replace("-", "_").replace(" ", "_")
    for key, words in (
        ("freelance", ("freelance", "freelancer")),
        ("contract", ("contract", "contractor")),
        ("internship", ("intern", "stage", "praktikum")),
        ("part_time", ("part_time", "parttime", "teilzeit")),
        ("temporary", ("temporary", "temp")),
        ("full_time", ("full_time", "fulltime", "permanent", "vollzeit", "cdi")),
    ):
        if any(w in text for w in words):
            return key
    return "other"


def _salary(lo, hi, currency="", period="") -> str:
    if not lo and not hi:
        return ""
    span = f"{lo or '?'}-{hi or '?'}" if lo != hi else f"{lo}"
    return " ".join(x for x in (span, currency or "", f"/{period}" if period else "") if x).strip()


def _places(location: str, description: str = "") -> list:
    return extract_places(location)


# ---------------------------------------------------------------- Remotive
# https://remotive.com/api/remote-jobs  Terms: link back to the Remotive URL and name
# Remotive as the source; no more than ~4 calls a day; do not resubmit to other boards.

def parse_remotive(payload: dict) -> list:
    jobs = []
    for item in payload.get("jobs", []):
        location = item.get("candidate_required_location") or ""
        jobs.append(Job(
            source="remotive",
            source_id=str(item.get("id", "")),
            title=item.get("title", ""),
            company=item.get("company_name", ""),
            url=item.get("url", ""),
            description=html_to_text(item.get("description", "")),
            location=location,
            places=_places(location),
            work_mode="remote",
            job_type=_job_type(item.get("job_type")),
            tags=list(item.get("tags") or []) + [item.get("category", "")],
            posted_at=parse_date(item.get("publication_date")),
            salary=item.get("salary") or "",
        ))
    return jobs


def fetch_remotive(http, cfg) -> list:
    payload = http.get_json(
        "https://remotive.com/api/remote-jobs",
        {"category": "software-development"},
        ttl_hours=6,  # keeps us at <= 4 calls a day
    )
    return parse_remotive(payload)


# ---------------------------------------------------------------- Remote OK
# https://remoteok.com/api  Terms (first item of the feed): link back to the job on
# Remote OK and mention Remote OK as the source.

def parse_remoteok(payload: list) -> list:
    jobs = []
    for item in payload:
        if not isinstance(item, dict) or not item.get("position"):
            continue  # first element is the legal notice
        location = item.get("location") or ""
        jobs.append(Job(
            source="remoteok",
            source_id=str(item.get("id", "")),
            title=item.get("position", ""),
            company=item.get("company", ""),
            url=item.get("url", ""),
            apply_url=item.get("apply_url", "") or "",
            description=html_to_text(item.get("description", "")),
            location=location,
            places=_places(location),
            work_mode="remote",
            job_type=_job_type(item.get("tags")),
            tags=list(item.get("tags") or []),
            posted_at=parse_date(item.get("epoch") or item.get("date")),
            salary=_salary(item.get("salary_min"), item.get("salary_max"), "USD", "year"),
        ))
    return jobs


def fetch_remoteok(http, cfg) -> list:
    return parse_remoteok(http.get_json("https://remoteok.com/api", ttl_hours=2))


# ---------------------------------------------------------------- We Work Remotely (RSS)

WWR_FEEDS = [
    "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-front-end-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
]


def parse_rss(xml_text: str, source: str = "rss") -> list:
    root = ET.fromstring(xml_text)
    jobs = []
    for item in root.iter("item"):
        def get(tag):
            el = item.find(tag)
            return (el.text or "").strip() if el is not None and el.text else ""

        title = get("title")
        company = ""
        if ": " in title:  # WWR titles read "Company: Role"
            company, title = title.split(": ", 1)
        location = get("region") or get("location")
        description = html_to_text(get("description"))
        link = get("link") or get("guid")
        jobs.append(Job(
            source=source,
            source_id=get("guid") or link,
            title=title,
            company=company,
            url=link,
            description=description,
            location=location,
            places=_places(location),
            work_mode="remote" if source == "weworkremotely" else ("remote" if "remote" in (title + location).lower() else "onsite"),
            job_type=_job_type(get("type") or get("category")),
            tags=[get("category")] if get("category") else [],
            posted_at=parse_date(get("pubDate")),
        ))
    return jobs


def fetch_weworkremotely(http, cfg) -> list:
    jobs = []
    for feed in WWR_FEEDS:
        jobs.extend(parse_rss(http.get_text(feed, ttl_hours=2), source="weworkremotely"))
    return jobs


def fetch_rss(http, cfg) -> list:
    """User-configured RSS feeds (filters file: "rss_feeds"). Only add feeds whose site allows it."""
    jobs = []
    for feed in cfg.rss_feeds:
        jobs.extend(parse_rss(http.get_text(feed, ttl_hours=2), source="rss"))
    return jobs


# ---------------------------------------------------------------- Jobicy
# https://jobicy.com/api/jobs  Terms: keep Jobicy as the source and its canonical URL;
# no automated polling more often than once an hour.

def parse_jobicy(payload: dict) -> list:
    jobs = []
    for item in payload.get("jobs", []):
        location = item.get("jobGeo") or ""
        jobs.append(Job(
            source="jobicy",
            source_id=str(item.get("id", "")),
            title=html_to_text(item.get("jobTitle", "")),
            company=item.get("companyName", ""),
            url=item.get("url", ""),
            description=html_to_text(item.get("jobDescription") or item.get("jobExcerpt") or ""),
            location=location,
            places=_places(location),
            work_mode="remote",
            job_type=_job_type(item.get("jobType")),
            tags=list(item.get("jobIndustry") or []) + ([item["jobLevel"]] if item.get("jobLevel") else []),
            posted_at=parse_date(item.get("pubDate")),
            salary=_salary(item.get("salaryMin") or item.get("annualSalaryMin"),
                           item.get("salaryMax") or item.get("annualSalaryMax"),
                           item.get("salaryCurrency", ""), item.get("salaryPeriod", "")),
        ))
    return jobs


def fetch_jobicy(http, cfg) -> list:
    return parse_jobicy(http.get_json("https://jobicy.com/api/jobs", {"count": 200, "industry": "engineering"}, ttl_hours=1))


# ---------------------------------------------------------------- Himalayas
# https://himalayas.app/jobs/api/search  Terms: use applicationLink unchanged for applying,
# credit Himalayas with a link, don't pass jobs on to third parties, cache responses.

HIMALAYAS_TYPES = {"full_time": "Full Time", "part_time": "Part Time", "contract": "Contractor",
                   "freelance": "Contractor", "internship": "Intern", "temporary": "Temporary"}


def parse_himalayas(payload: dict) -> list:
    jobs = []
    for item in payload.get("jobs", []):
        restrictions = item.get("locationRestrictions") or []
        location = ", ".join(r if isinstance(r, str) else r.get("name", "") for r in restrictions) or "Worldwide"
        jobs.append(Job(
            source="himalayas",
            source_id=item.get("guid") or item.get("applicationLink", ""),
            title=item.get("title", ""),
            company=item.get("companyName", ""),
            url=item.get("guid") or item.get("applicationLink", ""),
            apply_url=item.get("applicationLink", "") or "",
            description=html_to_text(item.get("description") or item.get("excerpt") or ""),
            location=location,
            places=extract_places(location) if restrictions else [],
            work_mode="remote",
            job_type=_job_type(item.get("employmentType")),
            tags=list(item.get("categories") or []) + list(item.get("seniority") or []),
            posted_at=parse_date(item.get("pubDate")),
            salary=_salary(item.get("minSalary"), item.get("maxSalary"), item.get("currency", ""), item.get("salaryPeriod", "")),
        ))
    return jobs


def fetch_himalayas(http, cfg) -> list:
    jobs = []
    headers = {"Authorization": f"Bearer {env('HIMALAYAS_API_KEY')}"} if env("HIMALAYAS_API_KEY") else None
    params = {"seniority": "Entry-level,Mid-level", "sort": "recent"}
    types = [HIMALAYAS_TYPES[t] for t in cfg.job_types if t in HIMALAYAS_TYPES]
    if types:
        params["employment_type"] = ",".join(sorted(set(types)))
    if cfg.locations == ["worldwide"]:
        params["worldwide"] = "true"
    for keyword in cfg.keywords[:6]:
        for page in (1, 2):
            payload = http.get_json("https://himalayas.app/jobs/api/search",
                                    {**params, "q": keyword, "page": page}, ttl_hours=1, headers=headers)
            batch = parse_himalayas(payload)
            jobs.extend(batch)
            if len(batch) < 20:
                break
    return jobs


# ---------------------------------------------------------------- Arbeitnow (Europe, mostly Germany)
# https://www.arbeitnow.com/api/job-board-api  Free public API.

def parse_arbeitnow(payload: dict) -> list:
    jobs = []
    for item in payload.get("data", []):
        location = item.get("location") or ""
        remote = bool(item.get("remote"))
        jobs.append(Job(
            source="arbeitnow",
            source_id=item.get("slug", ""),
            title=item.get("title", ""),
            company=item.get("company_name", ""),
            url=item.get("url", ""),
            description=html_to_text(item.get("description", "")),
            location=location,
            places=extract_places(location) or (["germany"] if not remote else []),
            work_mode="remote" if remote else "onsite",
            job_type=_job_type(item.get("job_types")),
            tags=list(item.get("tags") or []),
            posted_at=parse_date(item.get("created_at")),
        ))
    return jobs


def fetch_arbeitnow(http, cfg) -> list:
    jobs = []
    for page in (1, 2, 3):
        jobs.extend(parse_arbeitnow(http.get_json("https://www.arbeitnow.com/api/job-board-api", {"page": page}, ttl_hours=2)))
    return jobs


# ---------------------------------------------------------------- Freelancer.com (freelance projects)
# Public project search of the official API. Bidding stays the candidate's own step
# on freelancer.com, under its terms.

def parse_freelancer(payload: dict) -> list:
    jobs = []
    for item in (payload.get("result") or {}).get("projects", []):
        budget = item.get("budget") or {}
        currency = (item.get("currency") or {}).get("code", "")
        kind = "hourly" if item.get("type") == "hourly" else "fixed"
        jobs.append(Job(
            source="freelancer",
            source_id=str(item.get("id", "")),
            title=item.get("title", ""),
            company="Freelancer.com client",
            url=f"https://www.freelancer.com/projects/{item.get('seo_url', '')}",
            description=item.get("description") or item.get("preview_description") or "",
            location="Worldwide",
            places=[],
            work_mode="remote",
            job_type="freelance",
            tags=[j.get("name", "") for j in item.get("jobs") or []],
            posted_at=parse_date(item.get("time_submitted")),
            salary=_salary(budget.get("minimum"), budget.get("maximum"), currency, "hour" if kind == "hourly" else "fixed"),
        ))
    return jobs


def fetch_freelancer(http, cfg) -> list:
    jobs = []
    for keyword in cfg.keywords[:6]:
        payload = http.get_json(
            "https://www.freelancer.com/api/projects/0.1/projects/active/",
            {"query": keyword, "limit": 50, "full_description": "true", "job_details": "true", "compact": "true"},
            ttl_hours=1,
        )
        jobs.extend(parse_freelancer(payload))
    return jobs


# ---------------------------------------------------------------- Adzuna (on-site / hybrid in many countries)
# https://developer.adzuna.com  Needs a free app id + key (ADZUNA_APP_ID / ADZUNA_APP_KEY).
# Covers UK, France, USA and others; no Gulf countries.

ADZUNA_COUNTRIES = {"uk": "gb", "usa": "us", "france": "fr", "germany": "de", "canada": "ca", "netherlands": "nl",
                    "belgium": "be", "switzerland": "ch", "spain": "es", "italy": "it", "poland": "pl",
                    "australia": "au", "india": "in", "singapore": "sg", "south africa": "za", "brazil": "br",
                    "mexico": "mx", "new zealand": "nz"}


def parse_adzuna(payload: dict, country: str) -> list:
    jobs = []
    for item in payload.get("results", []):
        location = (item.get("location") or {}).get("display_name", "") or country
        text = f"{item.get('title', '')} {item.get('description', '')}".lower()
        mode = "remote" if re.search(r"\b(remote|télétravail|full remote)\b", text) else (
            "hybrid" if "hybrid" in text or "hybride" in text else "onsite")
        jobs.append(Job(
            source="adzuna",
            source_id=str(item.get("id", "")),
            title=html_to_text(item.get("title", "")),
            company=(item.get("company") or {}).get("display_name", ""),
            url=item.get("redirect_url", ""),
            description=html_to_text(item.get("description", "")),
            location=location,
            places=[country],
            work_mode=mode,
            job_type=_job_type(f"{item.get('contract_time', '')} {item.get('contract_type', '')}"),
            tags=[(item.get("category") or {}).get("label", "")],
            posted_at=parse_date(item.get("created")),
            salary=_salary(item.get("salary_min"), item.get("salary_max")),
        ))
    return jobs


def fetch_adzuna(http, cfg) -> list:
    app_id, app_key = env("ADZUNA_APP_ID"), env("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        print("  adzuna: skipped (set ADZUNA_APP_ID and ADZUNA_APP_KEY to use it)", file=sys.stderr)
        return []
    wanted = [c for c in cfg.locations if c in ADZUNA_COUNTRIES] or (["uk", "france", "usa"] if "all" in cfg.locations else [])
    jobs = []
    for country in wanted:
        payload = http.get_json(
            f"https://api.adzuna.com/v1/api/jobs/{ADZUNA_COUNTRIES[country]}/search/1",
            {"app_id": app_id, "app_key": app_key, "results_per_page": 50, "what_or": " ".join(cfg.keywords[:8]),
             "max_days_old": cfg.max_age_days, "content-type": "application/json"},
            ttl_hours=1,
        )
        jobs.extend(parse_adzuna(payload, country))
    return jobs


# ---------------------------------------------------------------- manual import

def parse_manual(records: list) -> list:
    """Jobs the candidate found themselves (LinkedIn, Bayt, a company site...)."""
    jobs = []
    for i, rec in enumerate(records):
        if not rec.get("url") or not rec.get("title"):
            raise ValueError(f"record {i + 1}: 'url' and 'title' are required")
        location = rec.get("location", "")
        mode = (rec.get("work_mode") or ("remote" if "remote" in location.lower() else "onsite")).lower()
        jobs.append(Job(
            source=rec.get("source", "manual"),
            source_id=rec["url"],
            title=rec["title"],
            company=rec.get("company", ""),
            url=rec["url"],
            description=rec.get("description", ""),
            location=location,
            places=extract_places(location) if not is_worldwide_text(location) else [],
            work_mode=mode,
            job_type=_job_type(rec.get("job_type", "")),
            tags=rec.get("tags", []),
            posted_at=parse_date(rec.get("posted_at")) or "",
            salary=rec.get("salary", ""),
            recruiter_name=rec.get("recruiter_name", ""),
            recruiter_email=rec.get("recruiter_email", ""),
        ))
    return jobs


SOURCES = {
    "remotive": fetch_remotive,
    "remoteok": fetch_remoteok,
    "weworkremotely": fetch_weworkremotely,
    "jobicy": fetch_jobicy,
    "himalayas": fetch_himalayas,
    "arbeitnow": fetch_arbeitnow,
    "freelancer": fetch_freelancer,
    "adzuna": fetch_adzuna,
    "rss": fetch_rss,
}

# Where each source's own terms ask for credit; shown in reports and the README.
ATTRIBUTION = {
    "remotive": "Remotive (remotive.com)",
    "remoteok": "Remote OK (remoteok.com)",
    "weworkremotely": "We Work Remotely (weworkremotely.com)",
    "jobicy": "Jobicy (jobicy.com)",
    "himalayas": "Himalayas (himalayas.app)",
    "arbeitnow": "Arbeitnow (arbeitnow.com)",
    "freelancer": "Freelancer.com",
    "adzuna": "Adzuna (adzuna.com)",
}


def load_manual_file(path) -> list:
    """Reads a JSON list or a CSV with at least url,title columns."""
    import csv
    from pathlib import Path

    path = Path(path)
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as fh:
            records = list(csv.DictReader(fh))
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        records = data if isinstance(data, list) else [data]
    return parse_manual(records)
