"""Ashby public job board API.

Docs: https://developers.ashbyhq.com/docs/public-job-posting-api  (public, no auth)
GET https://api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true
"""
from __future__ import annotations

from .. import parsing as P
from ..models import JobPosting, RawResponse
from .ats_common import BoardAdapter
from .base import PostingFields


def _ashby_salary(job: dict) -> tuple[P.SalaryParse | None, str | None]:
    comp = job.get("compensation") or {}
    summary = comp.get("scrapeableCompensationSalarySummary") or comp.get("compensationTierSummary")
    salary_components = [
        c for tier in comp.get("compensationTiers") or [] for c in tier.get("components") or []
        if (c.get("compensationType") or "").lower() == "salary"
    ]
    if len(salary_components) == 1:  # more than one tier -> ambiguous, keep only the raw summary
        c = salary_components[0]
        parsed = P.salary_from_structured(c.get("minValue"), c.get("maxValue"), c.get("interval"), c.get("currencyCode"))
        return parsed, summary or parsed.raw
    return None, summary


class AshbyAdapter(BoardAdapter):
    name = "ashby"
    url_template = "https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true"

    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        company = self.company_for_url(raw.url)

        def extract(job: dict) -> PostingFields | None:
            if job.get("isListed") is False:
                return None
            addr = ((job.get("address") or {}).get("postalAddress") or {})
            locations = [
                ", ".join(x for x in (addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")) if x),
                job.get("location"),
                *[s.get("location") for s in job.get("secondaryLocations") or []],
            ]
            salary, salary_raw = _ashby_salary(job)
            return PostingFields(
                title=job.get("title") or "",
                source_job_id=job.get("id") or job.get("jobUrl"),
                source_url=job.get("jobUrl"),
                company=company,
                locations=[x for x in locations if x],
                description=job.get("descriptionHtml") or job.get("descriptionPlain"),
                posted_at=job.get("publishedAt"),
                salary=salary,
                salary_raw=salary_raw,
                employment_type=job.get("employmentType"),
                remote=True if job.get("isRemote") else None,
            )

        return self.build_many(raw, self.load_json(raw).get("jobs", []), extract)
