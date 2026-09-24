"""Naukri.com adapter - DISABLED BY DEFAULT.

!!! TERMS-OF-SERVICE WARNING !!!
Naukri's Terms of Use prohibit automated access/scraping of its content without written
permission, and its robots.txt restricts crawlers. This adapter exists only so the project
can be evaluated WITH PERMISSION. It runs only if `sources.naukri.enabled: true` is set.

Naukri's search page is rendered from an internal JSON endpoint (`/jobapi/v3/search`),
which is what we parse. The endpoint and field names are undocumented and may change.
"""
from __future__ import annotations

from typing import Iterator

from ..models import JobPosting, RawResponse
from .base import PostingFields, SourceAdapter
from .embedded import pick
from .schema_org import extract_jobpostings, jsonld_to_fields

SEARCH_URL = "https://www.naukri.com/jobapi/v3/search"


class NaukriAdapter(SourceAdapter):
    name = "naukri"
    query_based = True
    tos_restricted = True

    def search(self, query, city) -> Iterator[RawResponse]:
        for page in range(1, int(self.cfg.get("max_pages", 2)) + 1):
            params = {"noOfResults": 20, "urlType": "search_by_key_loc", "searchType": "adv",
                      "keyword": query, "location": city, "experience": 0, "pageNo": page}
            raw = self.fetch(SEARCH_URL, query=query, city=city, params=params,
                             headers={"appid": "109", "systemid": "109", "Accept": "application/json"})
            if raw is None:
                return
            yield raw
            if raw.status != 200 or not (raw.body.strip().startswith("{") and self.load_json(raw).get("jobDetails")):
                return

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        if not raw.body.lstrip().startswith("{"):  # an HTML page: try JSON-LD
            return self.build_many(raw, extract_jobpostings(raw.body), lambda j: jsonld_to_fields(j, raw.url))

        def extract(job: dict) -> PostingFields:
            ph = {p.get("type"): p.get("label") for p in job.get("placeholders") or []}
            url = job.get("jdURL")
            if url and url.startswith("/"):
                url = "https://www.naukri.com" + url
            return PostingFields(
                title=job.get("title") or "",
                source_job_id=job.get("jobId"),
                source_url=url,
                company=job.get("companyName"),
                locations=[x for x in (ph.get("location"), raw.city) if x][:1],
                description=job.get("jobDescription"),
                posted_at=job.get("createdDate") or job.get("footerPlaceholderLabel"),
                salary_raw=ph.get("salary"),
                experience_raw=ph.get("experience") or job.get("experienceText"),
                experience_is_field=True,
                education_raw=pick(job, "education", "educationText"),
            )

        return self.build_many(raw, self.load_json(raw).get("jobDetails") or [], extract)
