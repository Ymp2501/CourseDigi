"""edX Course Discovery API - OPT-IN ONLY, and only with your own API credentials.

*** LEGAL / ToS WARNING ***
edX's Terms of Service prohibit scraping edx.org. This adapter NEVER fetches edx.org HTML.
It only calls the Discovery (catalog) API, which requires OAuth2 client credentials that
edX issues to partners/affiliates. Set them in the environment:

    export EDX_CLIENT_ID=...  EDX_CLIENT_SECRET=...

Without both variables the adapter does nothing (status `skipped`, zero requests). It is
also disabled by default (`courses.sources.edx.enabled: false`). The endpoints below
(`token_url`, `search_url`) are configurable because edX has moved them over time; they
are unverified from the build environment.

Token exchange: POST token_url  grant_type=client_credentials&client_id=..&client_secret=..&token_type=jwt
Search:         GET  search_url (default https://discovery.edx.org/api/v1/courses/?q={query}&page_size=20)
                with "Authorization: JWT <token>". The token and secrets are never stored or logged.

Safety rules (opt_in): robots.txt must allow the path, no retries, stop on the first
401/403/429/challenge, >= 10 s between requests, request cap (default 50).

Normalisation: an audit seat at price 0 -> cost 0 with "free to audit" note; otherwise an
INR seat price is used; USD prices -> cost null (never converted). Hours = weeks_to_complete
x effort only when min_effort == max_effort (a single explicit number).
"""
from __future__ import annotations

import os
from urllib.parse import quote_plus

from ..models import RawResponse
from .base import CourseAdapter, CourseFields, SourceStop
from .models import CourseRecord, CourseRequest

TOKEN_URL = "https://api.edx.org/oauth2/v1/access_token"
SEARCH_URL = "https://discovery.edx.org/api/v1/courses/?q={query}&page_size=20"


class EdxAdapter(CourseAdapter):
    name = "edx"
    default_provider = "edX"
    opt_in = True
    expects_json = True
    hosts = ("api.edx.org", "discovery.edx.org")
    fragility = "needs partner OAuth credentials; endpoints unverified"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._token: str | None = None

    @staticmethod
    def _creds() -> tuple[str | None, str | None]:
        return os.environ.get("EDX_CLIENT_ID") or None, os.environ.get("EDX_CLIENT_SECRET") or None

    def ready(self) -> tuple[bool, str | None]:
        cid, secret = self._creds()
        if not (cid and secret):
            return False, "no credentials: set EDX_CLIENT_ID and EDX_CLIENT_SECRET (edX partner API access)"
        return True, None

    def plan(self) -> list[CourseRequest]:
        if not self.ready()[0]:
            return []
        template = self.cfg.get("search_url", SEARCH_URL)
        return [CourseRequest(url=template.format(query=quote_plus(t)), query=t) for t in self.search_terms()]

    def _get_token(self) -> str:
        cid, secret = self._creds()
        resp = self.fetcher.post_form(
            self.cfg.get("token_url", TOKEN_URL), source=self.name,
            data={"grant_type": "client_credentials", "client_id": cid, "client_secret": secret, "token_type": "jwt"},
        )
        if resp is None:  # dry run
            return "dry-run"
        if resp.status_code in (401, 403, 407, 429):
            raise SourceStop(f"token request refused: HTTP {resp.status_code}", status="blocked")
        if resp.status_code != 200:
            raise SourceStop(f"token request failed: HTTP {resp.status_code}")
        try:
            token = resp.json()["access_token"]
        except (ValueError, KeyError) as exc:
            raise SourceStop("token response had no access_token (challenge page?)", status="blocked") from exc
        return token

    def fetch(self, req: CourseRequest) -> RawResponse | None:
        if self._token is None:
            self._token = self._get_token()
        req.headers = {**(req.headers or {}), "Authorization": f"JWT {self._token}", "Accept": "application/json"}
        return super().fetch(req)

    def parse(self, raw: RawResponse) -> list[CourseRecord]:
        if raw.status != 200:
            return []
        data = self.load_json(raw)

        def extract(c: dict) -> CourseFields:
            runs = c.get("course_runs") or []
            run = runs[0] if runs else {}
            seats = run.get("seats") or c.get("seats") or []
            audit = any(s.get("type") == "audit" and str(s.get("price")) in ("0", "0.0", "0.00") for s in seats)
            paid = [s for s in seats if s.get("type") in ("verified", "professional", "no-id-professional")]
            price = cur = None
            if not audit and len(paid) == 1:
                price, cur = paid[0].get("price"), paid[0].get("currency")
            weeks, lo, hi = run.get("weeks_to_complete"), run.get("min_effort"), run.get("max_effort")
            duration = None
            if weeks and lo and hi:
                effort = f"{lo}" if lo == hi else f"{lo}-{hi}"
                duration = f"{weeks} weeks, {effort} hours per week"
            owners = [o.get("name") for o in c.get("owners") or [] if o.get("name")]
            notes = []
            if audit and paid:
                notes.append("certificate: " + ", ".join(f"{s.get('type')} {s.get('currency')} {s.get('price')}" for s in paid))
            return CourseFields(
                title=c.get("title") or "",
                source_course_id=c.get("key") or c.get("uuid"),
                url=c.get("marketing_url") or run.get("marketing_url"),
                provider=f"{', '.join(owners)} (edX)" if owners else "edX",
                description=c.get("short_description") or c.get("full_description"),
                price=price,
                currency=cur,
                audit_free=audit,
                duration=duration,
                languages=run.get("content_language") or c.get("language"),
                level=run.get("level_type") or c.get("level_type"),
                notes=notes,
            )

        return self.build_many(raw, data.get("results") or [], extract)
