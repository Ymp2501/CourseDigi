"""Indeed India adapter - DISABLED BY DEFAULT.

!!! TERMS-OF-SERVICE WARNING !!!
Indeed's Terms of Service forbid scraping, and its robots.txt disallows most crawling of
search pages. With `respect_robots: true` this adapter will usually be refused anyway.
It runs only if `sources.indeed.enabled: true` is set, and only with permission.

Parses the job cards JSON embedded in search result pages
(`window.mosaic.providerData["mosaic-provider-jobcards"] = {...}`). Undocumented; may change.
"""
from __future__ import annotations

from typing import Iterator
from urllib.parse import quote_plus

from .. import parsing as P
from ..models import JobPosting, RawResponse
from .base import PostingFields, SourceAdapter
from .embedded import js_assignment, pick
from .schema_org import extract_jobpostings, jsonld_to_fields

MARKER = 'window.mosaic.providerData["mosaic-provider-jobcards"]='
_TYPE_TO_PERIOD = {"hourly": "hour", "daily": "day", "weekly": None, "monthly": "month", "yearly": "year"}


class IndeedAdapter(SourceAdapter):
    name = "indeed"
    query_based = True
    tos_restricted = True

    def search(self, query, city) -> Iterator[RawResponse]:
        for page in range(int(self.cfg.get("max_pages", 2))):
            url = f"https://in.indeed.com/jobs?q={quote_plus(query or '')}&l={quote_plus(city or '')}&fromage=14&start={page * 10}"
            raw = self.fetch(url, query=query, city=city)
            if raw is None:
                return
            yield raw
            if raw.status != 200:
                return

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        data = js_assignment(raw.body, MARKER)
        results = pick(data or {}, "metaData.mosaicProviderJobCardsModel.results") or []
        if not results:
            return self.build_many(raw, extract_jobpostings(raw.body), lambda j: jsonld_to_fields(j, raw.url))

        def extract(job: dict) -> PostingFields:
            snippet = (job.get("salarySnippet") or {}).get("text")
            ext = job.get("extractedSalary") or {}
            salary = None
            if ext and not snippet:
                salary = P.salary_from_structured(ext.get("min"), ext.get("max"), _TYPE_TO_PERIOD.get(ext.get("type")) or ext.get("type"))
            return PostingFields(
                title=job.get("displayTitle") or job.get("title") or "",
                source_job_id=job.get("jobkey"),
                source_url=f"https://in.indeed.com/viewjob?jk={job.get('jobkey')}" if job.get("jobkey") else None,
                company=job.get("company"),
                locations=[x for x in (job.get("formattedLocation"), job.get("jobLocationCity")) if x],
                description=job.get("snippet"),
                posted_at=job.get("pubDate") or job.get("formattedRelativeTime"),
                salary_raw=snippet,
                salary=salary,
                employment_type=", ".join(job.get("jobTypes") or []) or None,
                remote=True if job.get("remoteLocation") else None,
            )

        return self.build_many(raw, results, extract)
