"""The course-source adapter interface (mirrors sources/base.py for jobs).

Every course adapter:
  * `plan()`             -> list[CourseRequest]: what to fetch, driven by `courses.search_terms`
                            and the adapter's own topic filters in config (never a whole catalogue)
  * `follow(raw, req)`   -> optional follow-up requests (next page, detail pages); default none
  * `parse(raw)`         -> list[CourseRecord]; must work from the stored raw alone (re-runnable)

The pipeline (courses/pipeline.py) fetches each request with the shared polite Fetcher,
stores the response in `course_raw_responses` BEFORE parsing, and stops a source on the
first block (401/403/407/429, captcha or Cloudflare challenge page).

Opt-in adapters (`opt_in = True`, ToS-sensitive sites) additionally get: robots.txt always
checked (even if `http.respect_robots` is false), no retries (a 429 is final), a slower
per-host spacing (>= `courses.opt_in_min_delay_seconds`, default 10 s) and a request cap
(`max_requests`, default `courses.opt_in_max_requests` = 50).
"""
from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, ClassVar, Iterable
from urllib.parse import urlsplit

from .. import parsing as P
from ..config import AppConfig, SourceConfig
from ..fetcher import Fetcher
from ..logging_setup import get_logger
from ..models import RawResponse
from ..sources.base import looks_blocked
from . import normalise as N
from .models import Bilingual, CourseRecord, CourseRequest

log = get_logger(__name__)

# Challenge-page markers that do not appear on normal pages (checked on HTML of any size).
# NOT included on purpose: "/cdn-cgi/challenge-platform/" - Cloudflare injects that beacon
# script into ordinary pages too. Generic words ("captcha", "access denied") are only
# checked on small pages by the job pipeline's `looks_blocked`.
_CHALLENGE_RE = re.compile(
    r"window\._cf_chl_opt|cf_chl_opt|cf-chl-widget|cf-browser-verification|<title>\s*just a moment\.\.\.\s*</title>|"
    r"attention required! \| cloudflare|_incapsula_resource|px-captcha|perimeterx|datadome",
    re.I,
)


def looks_challenged(raw: RawResponse, expect_json: bool = False) -> bool:
    """Blocked / challenged? Superset of the job pipeline's `looks_blocked`.

    Adds Cloudflare / Incapsula / PerimeterX / DataDome challenge markers on HTML bodies of
    any size, and - for JSON APIs (`expect_json`) - an HTML body where JSON was expected
    (APIs behind a bot manager answer with an HTML challenge page).
    """
    if looks_blocked(raw):
        return True
    head = raw.body.lstrip()[:15].lower()
    is_html = "html" in (raw.content_type or "").lower() or head.startswith(("<!doctype", "<html"))
    if is_html and _CHALLENGE_RE.search(raw.body[:300000]):
        return True
    if expect_json and raw.status == 200 and is_html:
        return True
    return False


class SourceStop(Exception):
    """Raised by an adapter to stop its source for this run (e.g. OAuth token refused).

    `status` becomes the source_runs status (blocked | failed | skipped).
    """

    def __init__(self, message: str, status: str = "failed"):
        super().__init__(message)
        self.status = status


@dataclass
class CourseFields:
    """What an adapter extracts from one course before common normalisation."""

    title: str
    source_course_id: str | None = None
    url: str | None = None
    provider: str | None = None
    description: str | None = None          # HTML or text
    # cost
    price: Any = None                       # "₹1,499", "Free", 1499, "USD 49" ...
    currency: str | None = None
    is_free: bool | None = None
    audit_free: bool = False                # an explicit free audit track exists
    cost_note: Bilingual | None = None      # overrides the computed note
    # duration
    duration: Any = None                    # free text or ISO 8601
    duration_minutes: Any = None            # explicit minutes from an API
    # other
    languages: Any = None                   # metadata values (codes / names)
    level: Any = None
    credential: Bilingual | None = None
    device: str | None = None               # only when the source STATES it
    notes: list[str] = field(default_factory=list)


def _id_key(source_course_id: Any, url: str) -> str:
    """Source id as text; a URL used as id is reduced to its path (host/query/fragment dropped)."""
    key = str(source_course_id).strip() if source_course_id not in (None, "") else url
    if re.match(r"https?://", key):
        key = urlsplit(key).path.strip("/") or key
    return key


class CourseAdapter(ABC):
    name: ClassVar[str]
    #: Human-readable provider used when a record has none.
    default_provider: ClassVar[str | None] = None
    #: True for ToS-sensitive sources: disabled by default and run with the extra safety rules.
    opt_in: ClassVar[bool] = False
    #: True when the adapter talks to a JSON API (an HTML answer is treated as a challenge).
    expects_json: ClassVar[bool] = False
    #: When the price is missing: the platform's own published policy that learning is free.
    #: Used only for platforms where EVERY course is free to learn (documented in DATA_NOTES).
    free_platform_note: ClassVar[Bilingual | None] = None
    #: Hosts this adapter fetches from (used to apply the opt-in delay floor).
    hosts: ClassVar[tuple[str, ...]] = ()
    #: Short note on how reliable the adapter is (shown by `courses sources`).
    fragility: ClassVar[str] = ""

    def __init__(self, app_cfg: AppConfig, source_cfg: SourceConfig | None = None, fetcher: Fetcher | None = None):
        self.app_cfg = app_cfg
        self.cfg = source_cfg or app_cfg.courses.sources.get(self.name) or SourceConfig()
        self.fetcher = fetcher

    # ---- interface -------------------------------------------------------------------
    @abstractmethod
    def plan(self) -> list[CourseRequest]:
        ...

    def follow(self, raw: RawResponse, req: CourseRequest) -> list[CourseRequest]:
        return []

    @abstractmethod
    def parse(self, raw: RawResponse) -> list[CourseRecord]:
        ...

    def ready(self) -> tuple[bool, str | None]:
        """(can run?, reason if not). Credential-based adapters override this."""
        return True, None

    def run_summary(self) -> str | None:
        """Optional one-line summary appended to the run's message (e.g. API credits used)."""
        return None

    # ---- config helpers ---------------------------------------------------------------
    def search_terms(self) -> list[str]:
        """The source's own `search_terms` override, else the global list; `max_terms` caps it."""
        terms = self.cfg.get("search_terms") or self.app_cfg.courses.search_terms
        max_terms = self.cfg.get("max_terms")
        return list(terms)[: int(max_terms)] if max_terms else list(terms)

    def max_requests(self) -> int:
        c = self.app_cfg.courses
        default = c.opt_in_max_requests if self.opt_in else c.default_max_requests
        return int(self.cfg.get("max_requests", default))

    # ---- fetching ----------------------------------------------------------------------
    def fetch(self, req: CourseRequest) -> RawResponse | None:
        if self.fetcher is None:
            raise RuntimeError(f"{self.name}: no fetcher configured")
        kw: dict[str, Any] = {}
        if self.opt_in:
            kw = {"force_robots": True, "max_retries": 0, "retry_on_429": False}
        return self.fetcher.get(req.url, source=self.name, query=req.query, params=req.params,
                                headers=req.headers, **kw)

    def is_blocked(self, raw: RawResponse) -> bool:
        return looks_challenged(raw, expect_json=self.expects_json)

    # ---- parse helpers ----------------------------------------------------------------
    @staticmethod
    def load_json(raw: RawResponse) -> Any:
        return json.loads(raw.body)

    def build_many(self, raw: RawResponse, items: Iterable[Any],
                   extract: Callable[[Any], CourseFields | None]) -> list[CourseRecord]:
        """Apply `extract` to each item; a bad item is logged and skipped, never fatal."""
        out: dict[str, CourseRecord] = {}
        for i, item in enumerate(items):
            try:
                f = extract(item)
                if f is not None and f.title and f.title.strip():
                    rec = self.make_record(raw, f)
                    out.setdefault(rec.id, rec)
            except Exception as exc:  # noqa: BLE001
                log.warning("course_parse_failed", extra={"source": self.name, "url": raw.url, "index": i, "error": repr(exc)})
        return list(out.values())

    def make_record(self, raw: RawResponse, f: CourseFields) -> CourseRecord:
        """Common normalisation shared by all course sources."""
        title = P.normalise_whitespace(str(f.title))
        url = (f.url or raw.url).strip()
        provider = P.normalise_whitespace(str(f.provider)) if f.provider else self.default_provider
        description = P.html_to_text(str(f.description)) if f.description else None

        cost, note = N.parse_cost(f.price, f.currency, f.is_free, f.audit_free)
        if cost is None and note is None and f.price in (None, "") and self.free_platform_note is not None:
            cost, note = 0, self.free_platform_note
        if f.cost_note is not None:
            note = f.cost_note
        hours = N.parse_hours(f.duration, f.duration_minutes)
        languages = N.parse_languages(f.languages)
        c = self.app_cfg.courses
        recognition = N.recognition_for(provider, self.name, c.recognition_by_provider, c.default_recognition)
        device = f.device if f.device in ("phone", "computer") else None

        def raw_str(v: Any) -> str | None:
            if v is None or v == "":
                return None
            return json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v)

        return CourseRecord(
            id=CourseRecord.make_id(self.name, _id_key(f.source_course_id, url), url),
            title=Bilingual.same(title),
            provider=provider,
            url=url,
            cost_inr=cost,
            cost_note=note,
            total_hours=hours,
            languages=languages,
            device=device,
            credential=f.credential,
            recognition=recognition,
            level=N.parse_level(f.level),
            source=self.name,
            source_url=raw.url,
            notes="; ".join(f.notes),
            description=description,
            fetched_at=raw.fetched_at,
            first_seen_at=raw.fetched_at,
            raw_hash=raw.content_hash,
            raw_id=raw.id,
            source_course_id=str(f.source_course_id) if f.source_course_id is not None else None,
            search_term=raw.query,
            price_raw=raw_str(f.price if f.currency is None else f"{f.price} {f.currency}"),
            duration_raw=raw_str(f.duration if f.duration_minutes is None else f"{f.duration_minutes} min"),
            language_raw=raw_str(f.languages),
            level_raw=raw_str(f.level),
        )
