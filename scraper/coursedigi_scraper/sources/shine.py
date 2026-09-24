"""Shine.com adapter - DISABLED BY DEFAULT.

!!! TERMS-OF-SERVICE WARNING !!!
Shine's Terms of Use restrict automated collection of its content. This adapter runs only
if `sources.shine.enabled: true` is set, and should only be used with permission.

Shine's search pages are Next.js; the job list lives in the `__NEXT_DATA__` JSON. The field
names below (jJT = title, jCName = company, ...) were written from observed pages and are
matched tolerantly with alternatives; verify against a live page before relying on them.
"""
from __future__ import annotations

from typing import Iterator
from urllib.parse import quote

from ..models import JobPosting, RawResponse
from .base import PostingFields, SourceAdapter
from .embedded import as_text_list, find_job_lists, next_data, pick
from .schema_org import extract_jobpostings, jsonld_to_fields

TITLE_KEYS = ("jJT", "jobTitle", "title")


def _slug(s: str) -> str:
    return quote("-".join((s or "").lower().split()))


class ShineAdapter(SourceAdapter):
    name = "shine"
    query_based = True
    tos_restricted = True

    def search(self, query, city) -> Iterator[RawResponse]:
        for page in range(1, int(self.cfg.get("max_pages", 2)) + 1):
            url = f"https://www.shine.com/job-search/{_slug(query)}-jobs-in-{_slug(city)}"
            if page > 1:
                url += f"-{page}"
            raw = self.fetch(url, query=query, city=city)
            if raw is None:
                return
            yield raw
            if raw.status != 200:
                return

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        data = next_data(raw.body)
        jobs = next(find_job_lists(data, TITLE_KEYS), []) if data else []
        if not jobs:
            return self.build_many(raw, extract_jobpostings(raw.body), lambda j: jsonld_to_fields(j, raw.url))

        def extract(job: dict) -> PostingFields:
            slug = pick(job, "jSlug", "slug")
            job_id = pick(job, "id", "jobId", "jId")
            return PostingFields(
                title=pick(job, *TITLE_KEYS) or "",
                source_job_id=str(job_id) if job_id is not None else None,
                source_url=f"https://www.shine.com/jobs/{slug}/{job_id}" if slug and job_id else pick(job, "url"),
                company=pick(job, "jCName", "companyName", "company.name"),
                locations=as_text_list(pick(job, "jLoc", "location", "locations")),
                description=pick(job, "jJD", "jobDescription", "description"),
                posted_at=pick(job, "jPDate", "postedDate", "createdAt"),
                salary_raw=pick(job, "jSal", "salary"),
                experience_raw=pick(job, "jExp", "experience"),
                experience_is_field=True,
                education_raw=", ".join(as_text_list(pick(job, "jEdu", "education", "qualification"))) or None,
                employment_type=pick(job, "jJobType", "jobType"),
            )

        return self.build_many(raw, jobs, extract)
