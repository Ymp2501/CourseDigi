"""Apna.co adapter - DISABLED BY DEFAULT.

!!! TERMS-OF-SERVICE WARNING !!!
Apna's Terms of Service restrict automated access to its platform. This adapter runs only
if `sources.apna.enabled: true` is set, and should only be used with permission.

Apna's public job listing pages are Next.js; jobs are read from `__NEXT_DATA__` with
tolerant key matching. Field names are best-effort and must be verified on a live page.
"""
from __future__ import annotations

from typing import Iterator
from urllib.parse import quote_plus

from .. import parsing as P
from ..models import JobPosting, RawResponse
from .base import PostingFields, SourceAdapter
from .embedded import as_text_list, find_job_lists, next_data, pick
from .schema_org import extract_jobpostings, jsonld_to_fields

TITLE_KEYS = ("title", "job_title", "jobTitle")


class ApnaAdapter(SourceAdapter):
    name = "apna"
    query_based = True
    tos_restricted = True

    def search(self, query, city) -> Iterator[RawResponse]:
        for page in range(1, int(self.cfg.get("max_pages", 2)) + 1):
            url = f"https://apna.co/jobs/jobs-in-{(city or '').lower()}?search=true&text={quote_plus(query or '')}&page={page}"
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
        jobs = []
        if data:
            # Prefer lists whose items also have an id - avoids e.g. breadcrumb lists with "title".
            jobs = next((lst for lst in find_job_lists(data, TITLE_KEYS) if any("id" in j for j in lst)), [])
        if not jobs:
            return self.build_many(raw, extract_jobpostings(raw.body), lambda j: jsonld_to_fields(j, raw.url))

        def extract(job: dict) -> PostingFields:
            lo, hi = pick(job, "min_salary", "minSalary"), pick(job, "max_salary", "maxSalary")
            salary = P.salary_from_structured(lo, hi, pick(job, "salary_type", "salaryPeriod")) if lo or hi else None
            job_id = pick(job, "id", "jobId")
            edu = pick(job, "education.label", "min_education.label", "min_education", "education")
            loc = [", ".join(x for x in (pick(job, "address.area", "area"), pick(job, "address.city", "city")) if x)]
            return PostingFields(
                title=pick(job, *TITLE_KEYS) or "",
                source_job_id=str(job_id) if job_id is not None else None,
                source_url=pick(job, "public_url", "url", "share_url"),
                company=pick(job, "organization.name", "company_name", "companyName"),
                locations=[x for x in loc if x] + as_text_list(pick(job, "location", "locations")),
                description=pick(job, "description", "job_description"),
                posted_at=pick(job, "created_on", "createdAt", "posted_on"),
                salary=salary,
                salary_raw=pick(job, "salary_text", "salaryText") or (salary.raw if salary else None),
                experience_raw=pick(job, "experience_text", "experience", "min_experience_text"),
                experience_is_field=True,
                education_raw=edu if isinstance(edu, str) else None,
                employment_type=pick(job, "job_type", "employmentType"),
                remote=True if pick(job, "is_wfh", "isWfh") else None,
            )

        return self.build_many(raw, jobs, extract)
