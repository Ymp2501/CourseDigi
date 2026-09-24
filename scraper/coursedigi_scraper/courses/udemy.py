"""Udemy Affiliate API 2.0 - OPT-IN ONLY, and only with your own affiliate credentials.

*** LEGAL / ToS WARNING ***
udemy.com is Cloudflare-protected and its Terms of Use prohibit scraping. This adapter
NEVER fetches udemy.com HTML pages. It only calls the Affiliate API
(`https://www.udemy.com/api-2.0/courses/`) with the credentials Udemy issues to affiliates:

    export UDEMY_CLIENT_ID=...  UDEMY_CLIENT_SECRET=...

Without both variables it does NOTHING (status `skipped`, zero requests, not even
robots.txt). It is also disabled by default (`courses.sources.udemy.enabled: false`).
Udemy has announced changes to / retirement of its public Affiliate API; if your
credentials no longer work, the first 401/403 stops the source.

Note: udemy.com's robots.txt may disallow /api-2.0/. Because opt-in adapters always obey
robots.txt, the adapter will then refuse to run (`robots_disallowed`) even with valid
credentials. That is intended: ask Udemy for explicit permission instead.

Safety rules (opt_in): robots.txt must allow the path, no retries, stop on the first
401/403/429/Cloudflare challenge (an HTML answer where JSON was expected also counts),
>= 10 s between requests, request cap (default 50).

Normalisation: `is_paid: false` -> cost 0; a paid course only gets cost_inr when
`price_detail.currency` is INR; hours from `content_length_video` (seconds) or
`content_info` ("2.5 total hours").
"""
from __future__ import annotations

import base64
import os

from ..models import RawResponse
from .base import CourseAdapter, CourseFields
from .models import CourseRecord, CourseRequest

API_URL = "https://www.udemy.com/api-2.0/courses/"
FIELDS = "title,url,headline,is_paid,price,price_detail,locale,content_info,content_length_video,instructional_level,visible_instructors"


class UdemyAdapter(CourseAdapter):
    name = "udemy"
    default_provider = "Udemy"
    opt_in = True
    expects_json = True
    hosts = ("www.udemy.com",)
    fragility = "Affiliate API may be retired; Cloudflare-protected host; ToS prohibits scraping"

    @staticmethod
    def _creds() -> tuple[str | None, str | None]:
        return os.environ.get("UDEMY_CLIENT_ID") or None, os.environ.get("UDEMY_CLIENT_SECRET") or None

    def ready(self) -> tuple[bool, str | None]:
        cid, secret = self._creds()
        if not (cid and secret):
            return False, "no credentials: set UDEMY_CLIENT_ID and UDEMY_CLIENT_SECRET (Udemy affiliate API)"
        return True, None

    def plan(self) -> list[CourseRequest]:
        if not self.ready()[0]:
            return []
        cid, secret = self._creds()
        auth = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        headers = {"Authorization": f"Basic {auth}", "Accept": "application/json, text/plain, */*"}
        reqs = []
        for term in self.search_terms():
            for lang in self.cfg.get("languages", ["en", "hi"]):
                params = {"search": term, "language": lang, "instructional_level": "beginner",
                          "page_size": int(self.cfg.get("page_size", 20)), "fields[course]": FIELDS}
                if self.cfg.get("price_filter", "price-free"):
                    params["price"] = self.cfg.get("price_filter", "price-free")
                reqs.append(CourseRequest(url=API_URL, params=params, headers=headers, query=f"{term};{lang}"))
        return reqs

    def parse(self, raw: RawResponse) -> list[CourseRecord]:
        if raw.status != 200:
            return []
        data = self.load_json(raw)

        def extract(c: dict) -> CourseFields:
            pd = c.get("price_detail") or {}
            is_paid = c.get("is_paid")
            price = cur = None
            if is_paid:
                price, cur = pd.get("amount"), pd.get("currency")
                if price is None:
                    price = c.get("price")
            secs = c.get("content_length_video")
            instructors = [i.get("display_name") for i in c.get("visible_instructors") or [] if i.get("display_name")]
            return CourseFields(
                title=c.get("title") or "",
                source_course_id=c.get("id"),
                url=("https://www.udemy.com" + c["url"]) if str(c.get("url", "")).startswith("/") else c.get("url"),
                provider="Udemy",
                description=c.get("headline"),
                price=price,
                currency=cur,
                is_free=(is_paid is False) or None,
                duration=c.get("content_info"),
                duration_minutes=(secs / 60.0) if isinstance(secs, (int, float)) and secs else None,
                languages=(c.get("locale") or {}).get("locale"),
                level=c.get("instructional_level"),
                notes=[f"instructors: {', '.join(instructors)}"] if instructors else [],
            )

        return self.build_many(raw, data.get("results") or [], extract)
