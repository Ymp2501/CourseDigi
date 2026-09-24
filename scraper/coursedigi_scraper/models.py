"""Core data models: a stored raw HTTP response and a normalised job posting."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    """Naive UTC timestamp (DuckDB TIMESTAMP columns are stored as UTC, no tz)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class RawResponse(BaseModel):
    """One HTTP response exactly as received. Saved BEFORE any parsing happens."""

    id: str = ""
    source: str
    url: str
    fetched_at: datetime = Field(default_factory=utcnow)
    status: int
    content_type: str | None = None
    body: str
    content_hash: str = ""
    query: str | None = None
    city: str | None = None
    run_id: str | None = None

    def model_post_init(self, __context) -> None:
        # Content hash of the body; the row id also includes source+url so that two
        # different URLs returning an identical body (e.g. empty "[]") are both kept.
        if not self.content_hash:
            self.content_hash = sha256(self.body)
        if not self.id:
            self.id = sha256(f"{self.source}|{self.url}|{self.content_hash}")[:32]


class JobPosting(BaseModel):
    """A normalised posting. Field order == column order of the `postings` table."""

    id: str
    canonical_id: str | None = None
    source: str
    source_job_id: str | None = None
    source_url: str | None = None
    fetched_at: datetime
    first_seen_at: datetime | None = None
    posted_at: datetime | None = None
    title_raw: str
    title_normalised: str | None = None
    company: str | None = None
    city: str | None = None
    state: str | None = None
    locality: str | None = None
    location_raw: str | None = None
    remote_flag: bool = False
    experience_min: float | None = None
    experience_max: float | None = None
    experience_raw: str | None = None
    experience_unknown: bool = True
    salary_min: float | None = None
    salary_max: float | None = None
    salary_period: str | None = None  # month | year | day | hour | None
    salary_raw: str | None = None
    education_raw: str | None = None
    employment_type: str | None = None
    description_text: str | None = None
    language_detected: str | None = None  # en | hi | mixed | None
    role_family_guess: str | None = None
    raw_id: str
    raw_hash: str
    #: JSON list of skill tags shown on the posting (only some sources, e.g. firecrawl_jobs); tagged by `tag`.
    skills_listed: str | None = None

    @staticmethod
    def make_id(source: str, source_job_id: str | None, source_url: str | None, title: str = "") -> str:
        """Deterministic posting id: same job from the same source -> same id on every run."""
        key = source_job_id or source_url or title
        return sha256(f"{source}|{key}")[:24]


POSTING_COLUMNS: list[str] = list(JobPosting.model_fields)
