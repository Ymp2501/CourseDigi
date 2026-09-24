"""Lever public postings API.

Docs: https://github.com/lever/postings-api  (public, no auth)
GET https://api.lever.co/v0/postings/{company}?mode=json
"""
from __future__ import annotations

from .. import parsing as P
from ..models import JobPosting, RawResponse
from .ats_common import BoardAdapter
from .base import PostingFields


class LeverAdapter(BoardAdapter):
    name = "lever"
    boards_key = "companies"
    url_template = "https://api.lever.co/v0/postings/{token}?mode=json"

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        company = self.company_for_url(raw.url)

        def extract(job: dict) -> PostingFields:
            cats = job.get("categories") or {}
            locations = [cats.get("location"), *(cats.get("allLocations") or [])]
            # Lever splits the ad into description + titled lists + "additional".
            parts = [job.get("description") or job.get("descriptionPlain") or ""]
            for lst in job.get("lists") or []:
                parts.append(f"<h3>{lst.get('text', '')}</h3><ul>{lst.get('content', '')}</ul>")
            parts.append(job.get("additional") or "")
            sal = job.get("salaryRange") or {}
            salary = P.salary_from_structured(sal.get("min"), sal.get("max"), sal.get("interval"), sal.get("currency")) if sal else None
            workplace = (job.get("workplaceType") or "").lower()
            return PostingFields(
                title=job.get("text") or "",
                source_job_id=job.get("id"),
                source_url=job.get("hostedUrl"),
                company=company,
                locations=[x for x in locations if x],
                description="\n".join(parts),
                posted_at=job.get("createdAt"),
                salary=salary,
                salary_raw=job.get("salaryDescriptionPlain") or (salary.raw if salary else None),
                employment_type=cats.get("commitment"),
                remote=True if workplace == "remote" else None,
            )

        data = self.load_json(raw)
        return self.build_many(raw, data if isinstance(data, list) else [], extract)
