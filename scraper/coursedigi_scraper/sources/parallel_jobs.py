"""Parallel web-search JOB seed files (`source = parallel_jobs`) - import-only, never fetches.

Seed files of tool `parallel_web_search` (format `coursedigi.firecrawl_jobs.v1`) whose collector added an
`extracted` block are stored with source `parallel_jobs` by `import-firecrawl-seed`:

    "extracted": {"postings": [{"title", "company", "location", "experience_text", "salary_text",
                                "education_text", "skills_listed", "employment_type", "posted_text",
                                "job_url", "snippet", "source_domain"}, ...],
                  "portal_counts": [...]}

The postings were copied by the collector from the search-result excerpts (job-board listing pages), so they
are real job cards, not weak hits. They are normalised exactly like Firecrawl cards (`make_posting`,
PII scrub, city filter). Differences to `FirecrawlJobsAdapter._from_postings`:
  * `job_url` is `<listing page url>#<n>` (excerpts carry no per-job links). The fragment URL is kept as
    `source_url`, but it is never used as an identity: `source_job_id` = `<domain>:h:<hash(title, company,
    location, salary, experience)>`, so the same card copied twice from one portal (apna repeats cards in
    its FAQ blocks, or two searches hit the same listing page) is ONE posting, while different cards
    that only share a title stay separate. Cross-portal copies are left to `dedupe`.
  * Cards are de-duplicated within the file on that key before normalisation.
A `parallel_jobs` raw without `extracted.postings` falls back to the Firecrawl weak-hit behaviour.
"""
from __future__ import annotations

import json
from typing import Iterator

from ..models import JobPosting, RawResponse
from .base import PostingFields
from .firecrawl_jobs import (
    SEED_FORMAT, FirecrawlJobsAdapter, _domain_of, _hash, _registered_domain, _s, _str_list, scrub_pii,
)
from ..logging_setup import get_logger

log = get_logger(__name__)


class ParallelJobsAdapter(FirecrawlJobsAdapter):
    name = "parallel_jobs"
    query_based = True
    tos_restricted = True  # the listing pages belong to job boards whose ToS restrict automated collection

    def plan(self) -> list[tuple[str | None, str | None]]:
        return []  # seed import only; nothing is ever fetched by this adapter

    def search(self, query: str | None, city: str | None) -> Iterator[RawResponse]:
        return iter(())

    def run_summary(self) -> str | None:
        return "import-only source (coursedigi-scraper import-firecrawl-seed)"

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        try:
            payload = self.load_json(raw)
        except ValueError:
            return []
        if not isinstance(payload, dict) or payload.get("format") != SEED_FORMAT:
            return []
        ex = payload.get("extracted")
        items = ex.get("postings") if isinstance(ex, dict) else None
        if not isinstance(items, list):
            return super().parse(raw)  # old behaviour: weak search hits
        city_hint = _s(payload.get("city"))
        city_cfg = self.app_cfg.city(city_hint) if city_hint else None
        return self._from_extracted(raw, [x for x in items if isinstance(x, dict)], city_cfg.name if city_cfg else None)

    @staticmethod
    def card_key(it: dict, city_name: str | None) -> str:
        loc = _s(it.get("location")) or city_name
        return _hash(_s(it.get("title")), _s(it.get("company")), loc, _s(it.get("salary_text")),
                     _s(it.get("experience_text")))

    def _from_extracted(self, raw: RawResponse, items: list[dict], city_name: str | None) -> list[JobPosting]:
        out: list[JobPosting] = []
        seen: set[str] = set()
        for idx, it in enumerate(items):
            try:
                title = scrub_pii(_s(it.get("title")))
                if not title:
                    continue
                key = self.card_key(it, city_name)
                if key in seen:
                    continue
                seen.add(key)
                job_url = _s(it.get("job_url"))
                if job_url and not job_url.startswith("http"):
                    job_url = None
                domain = (_s(it.get("source_domain")) or _registered_domain(job_url) or _domain_of(job_url)
                          or "unknown").lower().removeprefix("www.")
                skills = [scrub_pii(x) for x in _str_list(it.get("skills_listed"))]
                snippet = scrub_pii(_s(it.get("snippet")))
                desc = "\n".join(x for x in (snippet, ("Skills: " + ", ".join(skills)) if skills else None) if x)
                f = PostingFields(
                    title=title,
                    source_job_id=f"{domain}:h:{key}",
                    source_url=job_url,
                    company=scrub_pii(_s(it.get("company"))),
                    locations=self._locations(scrub_pii(_s(it.get("location"))), city_name),
                    description=desc or None,
                    posted_at=_s(it.get("posted_text")),
                    salary_raw=scrub_pii(_s(it.get("salary_text"))),
                    experience_raw=scrub_pii(_s(it.get("experience_text"))),
                    experience_is_field=True,
                    education_raw=scrub_pii(_s(it.get("education_text"))),
                    employment_type=scrub_pii(_s(it.get("employment_type"))),
                )
                p = self.make_posting(raw, f)
                out.append(p.model_copy(update={"skills_listed": json.dumps(skills, ensure_ascii=False) if skills else None}))
            except Exception as exc:  # noqa: BLE001 - one bad card never kills the file
                log.warning("posting_parse_failed", extra={"source": self.name, "url": raw.url, "index": idx,
                                                           "error": repr(exc)})
        return out
