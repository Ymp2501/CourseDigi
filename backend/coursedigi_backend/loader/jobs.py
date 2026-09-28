"""Load scraper/exports/job_listings.csv and job_post_counts.csv (CONTRACT §4b).

job_listings: only rows whose `source` is listable (config.listable_sources(): government NCS, employer career
pages / ATS APIs). A job-board row is skipped even if the export contains one; a file without a `source`
column is ignored entirely.
job_post_counts: (city, role, date, count) from all sources - counts only.

The export is a complete snapshot, so rows missing from the file are removed (`prune=True`). A missing
file is not an error: nothing changes and the report says "not found". Every row is re-checked here
(defence in depth, the scraper already did this): known city/role ids, a title, an http(s) URL with a
host and no credentials, and no e-mail address / phone number in any text column (such a row is skipped).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from ..config import listable_sources
from ..models import JobListing, JobPostCount
from .common import LoadReport, RowError, delete_missing, opt_date, record_load, upsert
from .demand import _int, _read_csv, _refs

JOB_COLS = ["listing_id", "city_id", "role_id", "title", "company", "locality", "salary_text", "experience_text",
            "employment_type", "posted_at", "seen_at", "url", "source_domain", "source"]
COUNT_COLS = ["city_id", "role_id", "date", "count"]
TEXT_COLS = ["title", "company", "locality", "salary_text", "experience_text", "employment_type"]
LISTING_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)|(?<!\d)1800[\s-]?\d{3}[\s-]?\d{4}(?!\d)")


def has_pii(text: str | None) -> bool:
    return bool(text) and bool(EMAIL_RE.search(text) or PHONE_RE.search(text) or "[redacted]" in text.lower())


def safe_url(url: str | None) -> str | None:
    """The URL when it is a plain http(s) link with a host (no credentials, whitespace or PII), else None."""
    url = (url or "").strip()
    if not url or len(url) > 2048 or any(ch.isspace() or ord(ch) < 32 for ch in url):
        return None
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not host or "." not in host:
        return None
    if "@" in parts.netloc or has_pii(url):
        return None
    return url


def _text(v: str | None, limit: int) -> str | None:
    v = re.sub(r"\s+", " ", v or "").strip()
    return v[:limit] if v else None


def load_job_listings(session: Session, path: Path, prune: bool = True) -> LoadReport:
    report = LoadReport("job_listings", str(path))
    data = _read_csv(path, report, JOB_COLS)
    if data is None:
        return report
    cities, roles, _ = _refs(session)
    allowed = listable_sources()
    rows: dict[str, dict[str, Any]] = {}
    for n, raw in enumerate(data, 2):  # line 1 = header
        report.rows_read += 1
        try:
            source = (raw["source"] or "").strip()
            if source not in allowed:
                raise RowError(f"source {source!r} is not listable (job boards are never shown)")
            lid = (raw["listing_id"] or "").strip()
            if not LISTING_ID_RE.match(lid):
                raise RowError(f"bad listing_id {lid!r}")
            city, role = (raw["city_id"] or "").strip(), (raw["role_id"] or "").strip()
            if city not in cities:
                raise RowError(f"unknown city_id {city!r}")
            if role not in roles:
                raise RowError(f"unknown role_id {role!r}")
            url = safe_url(raw["url"])
            if url is None:
                raise RowError("url is not a safe http(s) link")
            text = {c: _text(raw.get(c), 512 if c == "title" else 255) for c in TEXT_COLS}
            if not text["title"]:
                raise RowError("missing title")
            bad = [c for c, v in text.items() if has_pii(v)]
            if bad:
                raise RowError(f"contact details (e-mail/phone) in {bad}")
            posted = opt_date(raw.get("posted_at"), "posted_at")
            seen = opt_date(raw.get("seen_at"), "seen_at") or posted
            if seen is None:
                raise RowError("missing seen_at and posted_at")
            domain = _text(raw.get("source_domain"), 255) or (urlsplit(url).hostname or "").lower().removeprefix("www.")
        except (RowError, ValueError, KeyError) as e:
            report.skip(f"line {n}", str(e))
            continue
        if lid in rows:
            report.warn(f"line {n}: duplicate listing_id {lid!r}; last one wins")
        rows[lid] = dict(
            id=lid, city_id=city, role_id=role, **text, posted_on=posted, seen_on=seen, listed_on=posted or seen,
            url=url, source_domain=domain, source=source,
        )
    upsert(session, JobListing, list(rows.values()))
    if prune:
        report.details["pruned"] = delete_missing(session, JobListing, ["id"], {(k,) for k in rows})
    report.rows_loaded = len(rows)
    record_load(session, report)
    return report


def load_job_post_counts(session: Session, path: Path, prune: bool = True) -> LoadReport:
    """exports/job_post_counts.csv. Missing file -> nothing changes (report says "not found")."""
    report = LoadReport("job_post_counts", str(path))
    data = _read_csv(path, report, COUNT_COLS)
    if data is None:
        return report
    cities, roles, _ = _refs(session)
    rows: dict[tuple, dict[str, Any]] = {}
    for n, raw in enumerate(data, 2):
        report.rows_read += 1
        try:
            city, role = (raw["city_id"] or "").strip(), (raw["role_id"] or "").strip()
            if city not in cities:
                raise RowError(f"unknown city_id {city!r}")
            if role not in roles:
                raise RowError(f"unknown role_id {role!r}")
            day = opt_date(raw["date"], "date")
            if day is None:
                raise RowError("missing date")
            count = _int(raw["count"], "count")
        except (RowError, ValueError, KeyError) as e:
            report.skip(f"line {n}", str(e))
            continue
        key = (city, role, day)
        if key in rows:
            report.warn(f"line {n}: duplicate {city}/{role}/{day}; counts added")
            rows[key]["count"] += count
            continue
        rows[key] = dict(city_id=city, role_id=role, day=day, count=count)
    upsert(session, JobPostCount, list(rows.values()))
    if prune:
        report.details["pruned"] = delete_missing(session, JobPostCount, ["city_id", "role_id", "day"], set(rows))
    report.rows_loaded = len(rows)
    report.details["postings"] = sum(r["count"] for r in rows.values())
    record_load(session, report)
    return report
