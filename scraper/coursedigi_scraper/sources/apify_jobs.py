"""Apify job-board seed files (`seed/apify_jobs/`, format `coursedigi.apify_jobs.v1`) - import-only, never fetches.

One file per Apify actor run (Indeed / Naukri / National Career Service scrapers), written by a collector that keeps
only minimal, redacted fields:

    {"format": "coursedigi.apify_jobs.v1", "actor": "valig/naukri-jobs-scraper", "run_id": "...",
     "fetched_at": "ISO8601", "city": "pune", "source": "indeed" | "naukri" | "ncs",
     "query": "...", "roles": ["electrician", ...], "items": [
        {"source_job_id", "title", "company", "location", "salary_text", "experience_text",
         "employment_type", "posted_at", "job_url"}, ...]}

`import-apify-seed` stores each file as ONE raw response with source **`apify_jobs`**; `parse` (this adapter) turns
the items into postings whose `source` is the item's board: `indeed`, `naukri` or `ncs`. So the normal source rules
apply downstream (listable sources, backend source kinds: ncs -> official, indeed/naukri -> board) and posting ids are
`<board>|<board job id>`: the same ad fetched by two runs (two keyword groups) is one posting. Cross-board copies of
one ad are linked later by `dedupe` (same title + company + city, no description).

Rules at parse time:
  * `location` must name a configured city (collector writes the city name when the ad is inside the city,
    "(outside the city)" otherwise) - other ads are dropped by the normal `not_target_city` filter;
  * `posted_at` (ISO date/time, or relative text such as "3 days ago", resolved against `fetched_at`) older than
    `sources.apify_jobs.max_age_days` (default 30) before `fetched_at` -> dropped;
  * every text field is PII-scrubbed again (`scrub_pii`); no description is stored.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Iterator

from ..logging_setup import get_logger
from ..models import JobPosting, RawResponse
from .. import parsing as P
from .base import PostingFields, SourceAdapter
from .firecrawl_jobs import _s, scrub_pii

log = get_logger(__name__)

SEED_FORMAT = "coursedigi.apify_jobs.v1"
#: Boards an Apify seed file may carry; the posting source is the board name.
BOARD_SOURCES = ("indeed", "naukri", "ncs")
DEFAULT_MAX_AGE_DAYS = 30


class ApifyJobsAdapter(SourceAdapter):
    name = "apify_jobs"
    query_based = True
    tos_restricted = True  # Indeed / Naukri terms restrict automated collection (owner decision 2026-09-29)

    def plan(self) -> list[tuple[str | None, str | None]]:
        return []  # seed import only; nothing is ever fetched by this adapter

    def search(self, query: str | None, city: str | None) -> Iterator[RawResponse]:
        return iter(())

    def run_summary(self) -> str | None:
        return "import-only source (coursedigi-scraper import-apify-seed)"

    @property
    def max_age_days(self) -> int | None:
        v = self.cfg.get("max_age_days", DEFAULT_MAX_AGE_DAYS)
        return None if v is None else int(v)

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        try:
            env = self.load_json(raw)
        except ValueError:
            return []
        if not isinstance(env, dict) or env.get("format") != SEED_FORMAT:
            return []
        board = _s(env.get("source"))
        items = env.get("items")
        if board not in BOARD_SOURCES or not isinstance(items, list):
            return []
        max_age = self.max_age_days
        out: list[JobPosting] = []
        seen: set[str] = set()
        for idx, it in enumerate(items):
            if not isinstance(it, dict):
                continue
            try:
                p = self._posting(raw, board, it)
            except Exception as exc:  # noqa: BLE001 - one bad item never kills the file
                log.warning("posting_parse_failed", extra={"source": self.name, "url": raw.url, "index": idx,
                                                           "error": repr(exc)})
                continue
            if p is None or p.id in seen:
                continue
            if max_age is not None and p.posted_at is not None and p.posted_at < raw.fetched_at - timedelta(days=max_age):
                continue
            seen.add(p.id)
            out.append(p)
        return out

    def _posting(self, raw: RawResponse, board: str, it: dict) -> JobPosting | None:
        title = scrub_pii(_s(it.get("title")))
        if not title:
            return None
        url = _s(it.get("job_url"))
        if url and not url.startswith("http"):
            url = None
        job_id = _s(it.get("source_job_id"))
        f = PostingFields(
            title=title,
            source_job_id=job_id,
            source_url=url,
            company=scrub_pii(_s(it.get("company"))),
            locations=[x for x in (scrub_pii(_s(it.get("location"))),) if x],
            posted_at=_s(it.get("posted_at")),
            salary_raw=scrub_pii(_s(it.get("salary_text"))),
            experience_raw=scrub_pii(_s(it.get("experience_text"))),
            experience_is_field=True,
            employment_type=scrub_pii(_s(it.get("employment_type"))),
        )
        p = self.make_posting(raw, f)
        pid = JobPosting.make_id(board, job_id, url, title)
        # A posting from a board carries the board's name, so listing / source-kind rules apply to it.
        return p.model_copy(update={"id": pid, "canonical_id": pid, "source": board,
                                    "source_url": url or p.source_url,
                                    "title_raw": P.normalise_whitespace(title)})
