"""Course data models: a planned request and a normalised CourseRecord (CONTRACT.md §3)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..models import sha256


class Bilingual(BaseModel):
    """User-facing text: {en, hi}. `hi` may equal `en` when no Hindi text exists."""

    en: str
    hi: str

    @classmethod
    def same(cls, text: str) -> "Bilingual":
        return cls(en=text, hi=text)


@dataclass
class CourseRequest:
    """One request an adapter wants made. The pipeline fetches it politely and stores the raw."""

    url: str
    params: dict[str, Any] | None = None
    headers: dict[str, str] | None = None   # sent, never stored or logged (may carry credentials)
    query: str | None = None                # search term / filter label, stored with the raw
    kind: str = "search"                    # search | page | detail | next
    meta: dict[str, Any] = field(default_factory=dict)


Recognition = Literal["government", "industry", "university", "completion"]


class CourseRecord(BaseModel):
    """A normalised scraped course. Keys mirror CONTRACT.md §3 (snake_case of web `Course`).

    Unknown values are None - never guessed. `skills`, `fields` and `skills_confidence`
    are filled at export time from the tagger tables (course_skills / course_fields).
    """

    id: str                                   # "<source>_<source_course_id>" (snake_case ASCII)
    title: Bilingual
    provider: str | None = None
    url: str
    cost_inr: int | None = None               # 0 = free; None = unknown
    cost_note: Bilingual | None = None
    total_hours: float | None = None
    languages: list[str] | None = None        # subset of en|hi; [] = known but neither; None = unknown
    device: Literal["phone", "computer"] | None = None
    credential: Bilingual | None = None
    recognition: Recognition | None = None
    prerequisites: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    fields: list[str] = Field(default_factory=list)
    free_alternative_id: str | None = None
    why_paid: Bilingual | None = None
    level: int | None = None                  # 1..3
    # provenance
    source: str
    source_url: str
    verified: bool = False
    verified_at: date | None = None
    notes: str = ""
    description: str | None = None
    fetched_at: datetime
    raw_hash: str
    # scraper-internal extras (stored in DuckDB, not required by the contract)
    source_course_id: str | None = None
    raw_id: str | None = None
    first_seen_at: datetime | None = None
    search_term: str | None = None
    price_raw: str | None = None
    duration_raw: str | None = None
    language_raw: str | None = None
    level_raw: str | None = None

    @staticmethod
    def make_id(source: str, source_course_id: str | None, url: str) -> str:
        """Stable id "<source>_<slug>". Non-ASCII / very long ids fall back to a hash."""
        key = (source_course_id or "").strip()
        slug = re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_")
        if not slug or not key.isascii():
            slug = sha256(key or url)[:16]
        elif len(slug) > 60:
            slug = slug[:48].rstrip("_") + "_" + sha256(key)[:8]
        return f"{source}_{slug}"


#: Columns of the `courses` table (skills/fields/confidence live in the tagger tables).
COURSE_DB_COLUMNS: list[str] = [
    c for c in CourseRecord.model_fields if c not in ("skills", "fields")
]
#: Columns stored as JSON text.
COURSE_JSON_COLUMNS = {"title", "cost_note", "languages", "credential", "prerequisites", "why_paid"}
