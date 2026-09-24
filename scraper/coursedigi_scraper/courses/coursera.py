"""Coursera public catalog API (courses.v1) - OPT-IN ONLY.

    GET https://api.coursera.org/api/courses.v1?q=search&query=excel&includes=partnerIds
        &fields=name,slug,description,primaryLanguages,subtitleLanguages,workload,partnerIds&limit=20

*** LEGAL / ToS WARNING ***
Coursera's Terms of Use restrict automated access to its services, and this catalog
endpoint is a legacy API that Coursera no longer documents for third parties. This adapter
is DISABLED by default (`courses.sources.coursera.enabled: false`). Enable it only after you
have read Coursera's current Terms of Use and robots.txt yourself, or have written
permission (e.g. through the Coursera affiliate / partner programme). Never scrape
coursera.org HTML - this adapter only calls the JSON API.

Safety rules applied automatically because `opt_in = True` (see courses/base.py):
robots.txt must allow the API path (checked even if http.respect_robots is false); no
retries; the source stops on the first 401/403/407/429, captcha or challenge page (or HTML
where JSON was expected); >= 10 s between requests; at most `max_requests` (default 50).

Cost is left null: the API does not state prices (many courses can be audited for free,
but that is not in the data, so we do not assume it). Languages come from
`primaryLanguages` (subtitles are recorded in `notes` only).
"""
from __future__ import annotations

from ..models import RawResponse
from .base import CourseAdapter, CourseFields
from .models import CourseRecord, CourseRequest

API_URL = "https://api.coursera.org/api/courses.v1"
FIELDS = "name,slug,description,primaryLanguages,subtitleLanguages,workload,partnerIds,domainTypes"


class CourseraAdapter(CourseAdapter):
    name = "coursera"
    default_provider = "Coursera"
    opt_in = True
    expects_json = True
    hosts = ("api.coursera.org",)
    fragility = "legacy undocumented API; ToS restricts automated access"

    def plan(self) -> list[CourseRequest]:
        limit = int(self.cfg.get("page_size", 20))
        return [
            CourseRequest(url=API_URL, params={"q": "search", "query": term, "includes": "partnerIds",
                                               "fields": FIELDS, "limit": limit},
                          query=term)
            for term in self.search_terms()
        ]

    def follow(self, raw: RawResponse, req: CourseRequest) -> list[CourseRequest]:
        page = int(req.meta.get("page", 1))
        if raw.status != 200 or page >= int(self.cfg.get("max_pages", 1)):
            return []
        nxt = (self.load_json(raw).get("paging") or {}).get("next")
        if not nxt:
            return []
        return [CourseRequest(url=req.url, params={**(req.params or {}), "start": nxt}, query=req.query,
                              kind="next", meta={"page": page + 1})]

    def parse(self, raw: RawResponse) -> list[CourseRecord]:
        if raw.status != 200:
            return []
        data = self.load_json(raw)
        partners = {str(p.get("id")): p.get("name") for p in (data.get("linked") or {}).get("partners.v1", [])}

        def extract(el: dict) -> CourseFields:
            names = [partners.get(str(pid)) for pid in el.get("partnerIds") or []]
            names = [n for n in names if n]
            subs = el.get("subtitleLanguages") or []
            return CourseFields(
                title=el.get("name") or "",
                source_course_id=el.get("slug") or el.get("id"),
                url=f"https://www.coursera.org/learn/{el['slug']}" if el.get("slug") else None,
                provider=f"{', '.join(names)} (Coursera)" if names else "Coursera",
                description=el.get("description"),
                duration=el.get("workload"),
                languages=el.get("primaryLanguages"),
                notes=[f"subtitles: {','.join(subs)}"] if subs else [],
            )

        return self.build_many(raw, data.get("elements") or [], extract)
