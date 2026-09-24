"""The shared source-adapter interface and the helper that turns source fields into a JobPosting.

Every adapter:
  * `plan()`           -> the (query, city) pairs to run `search` for
  * `search(q, city)`  -> yields RawResponse objects (the pipeline stores each one BEFORE parsing)
  * `parse(raw)`       -> list[JobPosting]; must work from the stored raw alone (re-runnable)
"""
from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, ClassVar, Iterable, Iterator

from ..config import AppConfig, SourceConfig
from ..fetcher import Fetcher
from ..logging_setup import get_logger
from ..models import JobPosting, RawResponse
from .. import parsing as P

log = get_logger(__name__)

_CAPTCHA_MARKERS = re.compile(
    r"captcha|cf-challenge|are you a robot|unusual traffic|verify you are human|access denied|request blocked", re.I
)


def looks_blocked(raw: RawResponse) -> bool:
    """403/401/407/429 responses, or an HTML challenge page served with 200."""
    if raw.status in (401, 403, 407, 429):
        return True
    if raw.status == 200 and "html" in (raw.content_type or "") and len(raw.body) < 20000:
        return bool(_CAPTCHA_MARKERS.search(raw.body))
    return False


@dataclass
class PostingFields:
    """What an adapter extracts from one job before common normalisation."""

    title: str
    source_job_id: str | None = None
    source_url: str | None = None
    company: str | None = None
    locations: list[str] = field(default_factory=list)  # free-text location strings, primary first
    description: str | None = None  # HTML or plain text
    posted_at: Any = None
    salary_raw: str | None = None
    salary: P.SalaryParse | None = None  # structured salary, if the API provides one
    experience_raw: str | None = None
    experience_is_field: bool = False  # True if experience_raw came from a dedicated field
    education_raw: str | None = None
    employment_type: str | None = None
    remote: bool | None = None


def _as_str(v: Any) -> str | None:
    if v is None or isinstance(v, (dict, list, bool)):
        return None
    s = str(v).strip()
    return s or None


class SourceAdapter(ABC):
    name: ClassVar[str]
    #: query-based sources are searched once per (search query x city);
    #: board-based sources (Greenhouse, Lever, ...) fetch whole boards once and filter at parse time.
    query_based: ClassVar[bool] = False
    #: True for sites whose Terms of Service restrict scraping (must be opted in explicitly).
    tos_restricted: ClassVar[bool] = False

    def __init__(self, app_cfg: AppConfig, source_cfg: SourceConfig | None = None, fetcher: Fetcher | None = None):
        self.app_cfg = app_cfg
        self.cfg = source_cfg or app_cfg.sources.get(self.name) or SourceConfig()
        self.fetcher = fetcher
        self._city_names = [n for c in app_cfg.cities for n in c.all_names]

    # ---- interface -------------------------------------------------------------------
    def plan(self) -> list[tuple[str | None, str | None]]:
        if not self.query_based:
            return [(None, None)]
        queries = [q for fam in self.app_cfg.role_families.values() for q in fam.search_queries]
        return [(q, c.name) for c in self.app_cfg.cities for q in queries]

    @abstractmethod
    def search(self, query: str | None, city: str | None) -> Iterator[RawResponse]:
        ...

    @abstractmethod
    def parse(self, raw: RawResponse) -> list[JobPosting]:
        ...

    # ---- helpers for subclasses --------------------------------------------------------
    def fetch(self, url: str, query: str | None = None, city: str | None = None, **kw) -> RawResponse | None:
        if self.fetcher is None:
            raise RuntimeError(f"{self.name}: no fetcher configured")
        return self.fetcher.get(url, source=self.name, query=query, city=city, **kw)

    @staticmethod
    def load_json(raw: RawResponse) -> Any:
        return json.loads(raw.body)

    def build_many(self, raw: RawResponse, items: Iterable[Any], extract: Callable[[Any], PostingFields | None]) -> list[JobPosting]:
        """Apply `extract` to each item; one bad item is logged and skipped, never fatal."""
        out: list[JobPosting] = []
        for i, item in enumerate(items):
            try:
                fields = extract(item)
                if fields is not None and fields.title:
                    out.append(self.make_posting(raw, fields))
            except Exception as exc:  # noqa: BLE001 - deliberately broad, see docstring
                log.warning("posting_parse_failed",
                            extra={"source": self.name, "url": raw.url, "index": i, "error": repr(exc)})
        return out

    def match_city(self, locations: list[str]) -> tuple[str | None, str | None, str | None, str | None]:
        """Return (city, state, locality, matched_location_string) for the first target city found.

        If several location strings mention that city, the first one that also names a
        locality ("Gomti Nagar, Lucknow") supplies the locality.
        """
        def mentions(loc: str, city) -> bool:
            return any(P.contains_keyword(loc, a) for a in city.all_names)

        # The first location string (primary location first) decides the city.
        city = next((c for loc in locations if loc for c in self.app_cfg.cities if mentions(loc, c)), None)
        if city is None:
            return None, None, None, None
        hits = [loc for loc in locations if loc and mentions(loc, city)]
        with_locality = [(loc, self._locality(loc, city)) for loc in hits]
        loc, locality = next(((l, lc) for l, lc in with_locality if lc), (hits[0], None))
        return city.name, city.state, locality, loc

    def _locality(self, loc: str, city) -> str | None:
        """'Malviya Nagar, Jaipur, Rajasthan' -> 'Malviya Nagar'."""
        skip = set(city.all_names) | {city.state.lower(), "india", "in", "remote", "hybrid"}
        parts = [p.strip() for p in re.split(r"[,|/]", loc) if p.strip()]
        rest = [p for p in parts if p.lower() not in skip and not any(P.contains_keyword(p, a) for a in city.all_names)]
        return rest[0] if rest else None

    def guess_role_family(self, title: str) -> str | None:
        for fam, fcfg in self.app_cfg.role_families.items():
            if any(P.contains_keyword(title, kw) for kw in fcfg.keywords):
                return fam
        return None

    def make_posting(self, raw: RawResponse, f: PostingFields) -> JobPosting:
        """Common normalisation shared by all sources."""
        # Embedded JSON is messy: coerce free-text fields to str (numbers) or None (dicts/lists).
        for attr in ("title", "company", "salary_raw", "experience_raw", "education_raw", "employment_type", "description"):
            setattr(f, attr, _as_str(getattr(f, attr)))
        f.title = f.title or ""
        f.locations = [x for x in (_as_str(v) for v in f.locations) if x]
        description = P.html_to_text(f.description)
        city, state, locality, _ = self.match_city(f.locations)
        loc_blob = " ".join(x for x in f.locations if x).lower()
        remote = f.remote if f.remote is not None else bool(
            re.search(r"\bremote\b|work from home|\bwfh\b|घर से काम", loc_blob + " " + f.title.lower())
        )

        salary = f.salary if f.salary and (f.salary.min or f.salary.max) else P.parse_salary(f.salary_raw)
        salary_raw = f.salary_raw or (f.salary.raw if f.salary else None)

        exp_raw = f.experience_raw
        exp = P.parse_experience(exp_raw, assume_years=f.experience_is_field) if exp_raw else P.ExperienceParse()
        if exp.unknown and description:  # fall back to a snippet from the description
            snippet = P.extract_experience_snippet(description)
            if snippet:
                parsed = P.parse_experience(snippet)
                if not parsed.unknown:
                    exp, exp_raw = parsed, snippet
        education = f.education_raw or P.extract_education_snippet(description)
        title_norm = P.normalise_title(f.title, self._city_names)
        posting_id = JobPosting.make_id(self.name, f.source_job_id, f.source_url, f.title)
        return JobPosting(
            id=posting_id,
            canonical_id=posting_id,
            source=self.name,
            source_job_id=str(f.source_job_id) if f.source_job_id is not None else None,
            source_url=f.source_url or raw.url,
            fetched_at=raw.fetched_at,
            first_seen_at=raw.fetched_at,
            posted_at=P.parse_posted_at(f.posted_at, raw.fetched_at),
            title_raw=P.normalise_whitespace(f.title),
            title_normalised=title_norm,
            company=P.normalise_whitespace(f.company) if f.company else None,
            city=city,
            state=state,
            locality=locality,
            location_raw=" | ".join(x for x in f.locations if x) or None,
            remote_flag=remote,
            experience_min=exp.min,
            experience_max=exp.max,
            experience_raw=exp_raw,
            experience_unknown=exp.unknown,
            salary_min=salary.min,
            salary_max=salary.max,
            salary_period=salary.period,
            salary_raw=salary_raw,
            education_raw=P.normalise_whitespace(education) if education else None,
            employment_type=f.employment_type,
            description_text=description,
            language_detected=P.detect_language(" ".join(x for x in (f.title, description) if x)),
            role_family_guess=self.guess_role_family(title_norm or f.title),
            raw_id=raw.id,
            raw_hash=raw.content_hash,
        )

