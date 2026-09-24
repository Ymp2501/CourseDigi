"""Greenhouse public job board API.

Docs: https://developers.greenhouse.io/job-board.html  (public, no auth, meant for embedding)
GET https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true
"""
from __future__ import annotations

from ..models import JobPosting, RawResponse
from .ats_common import BoardAdapter
from .base import PostingFields


class GreenhouseAdapter(BoardAdapter):
    name = "greenhouse"
    url_template = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        company = self.company_for_url(raw.url)

        def extract(job: dict) -> PostingFields:
            locations = [(job.get("location") or {}).get("name")]
            for office in job.get("offices") or []:
                locations += [office.get("location"), office.get("name")]
            return PostingFields(
                title=job.get("title") or "",
                source_job_id=str(job.get("id")) if job.get("id") is not None else None,
                source_url=job.get("absolute_url"),
                company=job.get("company_name") or company,
                locations=[x for x in locations if x],
                description=job.get("content"),
                posted_at=job.get("first_published") or job.get("updated_at"),
            )

        return self.build_many(raw, self.load_json(raw).get("jobs", []), extract)
