"""Firecrawl course source (paid third-party API) - DISABLED by default, needs FIRECRAWL_API_KEY.

Flow (targeted, never whole sites):
  1. For each (provider domain, search term): POST https://api.firecrawl.dev/v2/search
        {"query": "site:<domain> <term>", "limit": search_limit, "sources": ["web"]}
     (no `scrapeOptions`: the search itself fetches no page content).
  2. From the results, take up to `scrape_per_search` (5) URLs on that domain that look like
     course pages, whose TARGET robots.txt allows our user agent (checked with the shared
     robots cache; unreachable robots.txt = disallow, as everywhere else), respecting the
     per-domain cap (`max_scrapes_per_domain`, 40) and the global call cap (`max_requests`, 300).
  3. For each: POST https://api.firecrawl.dev/v2/scrape
        {"url": ..., "formats": [{"type": "json", "schema": COURSE_SCHEMA, "prompt": ...}],
         "onlyMainContent": true, "proxy": "basic", "maxAge": ..., "blockAds": true, "timeout": ...}
     and map `data.json` through the normal course normalisation (`make_record`).

API shapes (from Firecrawl's v2 docs / OpenAPI; NOT verified live - api.firecrawl.dev is
blocked from the build sandbox):
    search -> {"success": true, "data": {"web": [{"url", "title", "description", "position"}]}, "creditsUsed": n?}
    scrape -> {"success": true, "data": {"json": {...}, "metadata": {"sourceURL", "statusCode", "error"?, ...}}, "creditsUsed": n?}
    errors -> HTTP 401 (bad key) / 402 (no credits) / 429 (rate limit) / 5xx with {"success": false, "error": "..."}

*** SAFETY / LEGAL ***
The owner's rule: nothing that could get them blocked or lead to legal action. So:
  * the request bodies are built from an explicit whitelist and checked by `assert_safe_body`:
    `proxy` is always "basic" (Firecrawl's v2 default is "auto", which may escalate to stealth
    proxies - so we must send "basic" explicitly); never "stealth"/"enhanced"/"auto"; never
    `actions`, `profile`, login/cookie headers, `location` spoofing;
  * no crawl / map / extract / agent / batch endpoints - only single search and single scrape;
  * the TARGET site's robots.txt is checked before asking Firecrawl to scrape a page;
  * a target domain is dropped for the run on the first Firecrawl-reported 401/403/429,
    captcha or "blocked" result; the whole source stops on an API-level 401/402/403/429;
  * calls to api.firecrawl.dev are paced (`min_delay_seconds`..`max_delay_seconds`, default 1-2 s),
    never retried, and capped per run. Firecrawl credits cost money: every call and the
    reported `creditsUsed` are logged and summarised at the end of the run.
Using Firecrawl does not remove the target sites' Terms of Service (Coursera, edX and Udemy
restrict automated access) - see DATA_NOTES.md. Firecrawl's own terms also apply.

Raw-first: every API response is stored in `course_raw_responses`. Search responses are
stored under a synthetic URL `https://api.firecrawl.dev/v2/search?q=<query>`, scrape
responses under the TARGET page URL; `query` holds JSON {"endpoint", "domain", "term"}.
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from typing import Any
from urllib.parse import quote_plus, urlsplit

from ..fetcher import FetchError
from ..logging_setup import get_logger
from ..models import RawResponse
from .base import CourseAdapter, CourseFields
from .models import Bilingual, CourseRecord, CourseRequest

log = get_logger(__name__)

API_BASE = "https://api.firecrawl.dev/v2"
SEARCH_URL = f"{API_BASE}/search"
SCRAPE_URL = f"{API_BASE}/scrape"
API_HOST = "api.firecrawl.dev"

DEFAULT_DOMAINS = [
    "coursera.org", "edx.org", "udemy.com", "swayam.gov.in", "onlinecourses.nptel.ac.in",
    "skillindiadigital.gov.in", "learn.microsoft.com", "skillsbuild.org",
]
#: Which result URLs count as course pages, per domain (search results also return blogs etc.).
DEFAULT_URL_PATTERNS = {
    "coursera.org": r"/(learn|specializations|professional-certificates)/",
    "edx.org": r"/(learn|course|certificates)/",
    "udemy.com": r"/course/",
    "swayam.gov.in": r"swayam|/preview|/nd\d|/course",
    "onlinecourses.nptel.ac.in": r"/noc\d|/preview",
    "skillindiadigital.gov.in": r"/courses?/",
    "learn.microsoft.com": r"/training/(modules|paths)/",
    "skillsbuild.org": r"/(course|learning|explore)",
}
PROVIDER_BY_DOMAIN = {
    "coursera.org": "Coursera", "edx.org": "edX", "udemy.com": "Udemy", "swayam.gov.in": "SWAYAM",
    "onlinecourses.nptel.ac.in": "NPTEL", "nptel.ac.in": "NPTEL", "skillindiadigital.gov.in": "Skill India Digital Hub",
    "learn.microsoft.com": "Microsoft Learn", "skillsbuild.org": "IBM SkillsBuild",
}

COURSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Course title exactly as shown"},
        "provider": {"type": "string", "description": "Organisation that offers/teaches the course"},
        "description": {"type": "string", "description": "Short course description from the page"},
        "price": {"type": ["number", "string", "null"], "description": "Price exactly as shown; null if not shown"},
        "currency": {"type": ["string", "null"], "description": "ISO currency code of the price, only if shown"},
        "is_free": {"type": ["boolean", "null"], "description": "true only if the page says the course is free"},
        "duration_text": {"type": ["string", "null"], "description": "Duration text exactly as shown"},
        "total_hours": {"type": ["number", "null"], "description": "Total hours ONLY if the page states it"},
        "weekly_hours": {"type": ["number", "null"], "description": "Hours per week ONLY if stated as one number"},
        "weeks": {"type": ["number", "null"], "description": "Number of weeks ONLY if stated"},
        "languages": {"type": "array", "items": {"type": "string"}, "description": "Languages the course is taught in, as stated"},
        "subtitles": {"type": "array", "items": {"type": "string"}, "description": "Subtitle/caption languages, as stated"},
        "level": {"type": ["string", "null"], "description": "Level as stated, e.g. Beginner"},
        "certificate": {"type": ["string", "null"], "description": "Certificate offered, as stated"},
        "skills": {"type": "array", "items": {"type": "string"}, "description": "Skills listed on the page"},
    },
    "required": ["title"],
}
EXTRACT_PROMPT = ("Extract details of the single course described on this page. Copy values exactly as written. "
                  "Use null or an empty list for anything the page does not state. Do not guess or convert.")

# Keys we are ever allowed to send. Everything else is refused by assert_safe_body.
_SEARCH_KEYS = {"query", "limit", "sources", "timeout"}
_SCRAPE_KEYS = {"url", "formats", "onlyMainContent", "proxy", "maxAge", "blockAds", "timeout", "removeBase64Images"}
FORBIDDEN_PROXIES = {"stealth", "enhanced", "auto"}
_TARGET_BLOCK_RE = re.compile(r"captcha|blocked|access denied|forbidden|cloudflare|bot detection|anti-bot", re.I)


class UnsafeRequest(ValueError):
    """A request body contained an option we never send."""


def assert_safe_body(endpoint: str, body: dict) -> None:
    allowed = _SEARCH_KEYS if endpoint == "search" else _SCRAPE_KEYS if endpoint == "scrape" else set()
    extra = set(body) - allowed
    if extra:
        raise UnsafeRequest(f"{endpoint}: forbidden keys {sorted(extra)}")
    if endpoint == "scrape" and body.get("proxy") != "basic":
        raise UnsafeRequest(f"scrape: proxy must be 'basic', got {body.get('proxy')!r}")
    if str(body.get("proxy", "")).lower() in FORBIDDEN_PROXIES:
        raise UnsafeRequest("forbidden proxy mode")
    text = json.dumps(body).lower()
    for bad in ('"actions"', '"profile"', '"headers"', '"cookie', '"location"', '"mobile"'):
        if bad in text:
            raise UnsafeRequest(f"{endpoint}: forbidden option {bad}")


def _domain_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def _on_domain(url: str, domain: str) -> bool:
    host = _domain_of(url)
    return host == domain or host.endswith("." + domain)


class FirecrawlAdapter(CourseAdapter):
    name = "firecrawl"
    default_provider = None
    expects_json = True
    hosts = (API_HOST,)
    fragility = "PAID third-party API (credits); needs FIRECRAWL_API_KEY; target sites' ToS still apply"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.calls: Counter = Counter()           # endpoint -> API calls made
        self.credits = 0.0                        # sum of reported creditsUsed
        self.credits_unknown = 0                  # calls whose response had no creditsUsed
        self.scrapes_per_domain: Counter = Counter()
        self.blocked_domains: dict[str, str] = {}
        self.skipped_robots: Counter = Counter()
        self._queued: set[str] = set()
        self.api_stop_reason: str | None = None

    # ---- config -------------------------------------------------------------------------
    @staticmethod
    def _key() -> str | None:
        return os.environ.get("FIRECRAWL_API_KEY") or None

    def ready(self) -> tuple[bool, str | None]:
        if not self._key():
            return False, "no credentials: set FIRECRAWL_API_KEY (Firecrawl API key; calls cost credits)"
        return True, None

    def max_requests(self) -> int:
        return int(self.cfg.get("max_requests", 300))  # global cap on API calls per run (~credits)

    def domains(self) -> list[dict]:
        out = []
        for d in self.cfg.get("domains", DEFAULT_DOMAINS) or []:
            spec = {"domain": d} if isinstance(d, str) else dict(d)
            spec["domain"] = spec["domain"].lower().removeprefix("www.")
            spec.setdefault("url_pattern", DEFAULT_URL_PATTERNS.get(spec["domain"], ""))
            out.append(spec)
        return out

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._key()}", "Content-Type": "application/json"}

    # ---- plan / follow --------------------------------------------------------------------
    def plan(self) -> list[CourseRequest]:
        if not self.ready()[0]:
            return []
        if self.fetcher is not None:  # pace API calls (config may only make it slower than 1 s)
            lo = max(float(self.cfg.get("min_delay_seconds", 1.0)), 1.0)
            hi = max(float(self.cfg.get("max_delay_seconds", 2.0)), lo)
            self.fetcher.limiter.per_host[API_HOST] = (lo, hi)
        limit = int(self.cfg.get("search_limit", 10))
        reqs = []
        for spec in self.domains():
            for term in self.search_terms():
                body = {"query": f"site:{spec['domain']} {term}", "limit": limit, "sources": ["web"]}
                reqs.append(CourseRequest(url=SEARCH_URL, query=term, kind="search",
                                          meta={"key": body["query"], "endpoint": "search", "domain": spec["domain"], "term": term,
                                                "body": body, "url_pattern": spec["url_pattern"]}))
        return reqs

    def follow(self, raw: RawResponse, req: CourseRequest) -> list[CourseRequest]:
        if req.meta.get("endpoint") != "search" or raw.status != 200:
            return []
        domain, term = req.meta["domain"], req.meta["term"]
        if domain in self.blocked_domains:
            return []
        per_search = int(self.cfg.get("scrape_per_search", 5))
        per_domain = int(self.cfg.get("max_scrapes_per_domain", 40))
        pattern = req.meta.get("url_pattern") or ""
        data = json.loads(raw.body).get("data") or {}
        results = data.get("web") if isinstance(data, dict) else data
        out: list[CourseRequest] = []
        for item in results or []:
            url = (item.get("url") or "").split("#")[0]
            if len(out) >= per_search or self.scrapes_per_domain[domain] >= per_domain:
                break
            if not url.startswith("http") or not _on_domain(url, domain) or url in self._queued:
                continue
            if pattern and not re.search(pattern, url):
                continue
            if not self._target_robots_allow(url, domain):
                continue
            self._queued.add(url)
            self.scrapes_per_domain[domain] += 1
            body = {
                "url": url,
                "formats": [{"type": "json", "schema": COURSE_SCHEMA, "prompt": EXTRACT_PROMPT}],
                "onlyMainContent": True,
                "proxy": "basic",
                "blockAds": True,
                "maxAge": int(self.cfg.get("max_age_ms", 172_800_000)),  # accept Firecrawl's cache up to 2 days
                "timeout": int(self.cfg.get("timeout_ms", 30_000)),
            }
            out.append(CourseRequest(url=SCRAPE_URL, query=term, kind="detail",
                                     meta={"key": url, "endpoint": "scrape", "domain": domain, "term": term, "body": body,
                                           "target": url}))
        return out

    def _target_robots_allow(self, url: str, domain: str) -> bool:
        """Target site's robots.txt for OUR user agent. Unreachable robots.txt = disallow."""
        try:
            ok = self.fetcher.robots.allowed(url)
        except FetchError as exc:
            self.skipped_robots[domain] += 1
            log.warning("firecrawl_target_robots_unreachable", extra={"domain": domain, "url": url, "error": str(exc)})
            return False
        if not ok:
            self.skipped_robots[domain] += 1
            log.info("firecrawl_target_robots_disallow", extra={"domain": domain, "url": url})
        return ok

    # ---- fetch ---------------------------------------------------------------------------
    def fetch(self, req: CourseRequest) -> RawResponse | None:
        if self.fetcher is None:
            raise RuntimeError("firecrawl: no fetcher configured")
        endpoint, domain = req.meta["endpoint"], req.meta["domain"]
        if domain in self.blocked_domains:
            log.info("firecrawl_domain_skipped", extra={"domain": domain, "reason": self.blocked_domains[domain]})
            return None
        body = req.meta["body"]
        assert_safe_body(endpoint, body)
        if endpoint == "search":
            record_url = f"{SEARCH_URL}?q={quote_plus(body['query'])}"
        else:
            record_url = req.meta["target"]
        meta = json.dumps({"endpoint": f"/v2/{endpoint}", "domain": domain, "term": req.meta.get("term")},
                          ensure_ascii=False)
        raw = self.fetcher.post_json(req.url, source=self.name, body=body, headers=self._headers(),
                                     record_url=record_url, query=meta)
        if raw is None:  # dry run
            return None
        self.calls[endpoint] += 1
        credits = None
        try:
            credits = (json.loads(raw.body) or {}).get("creditsUsed")
        except (ValueError, AttributeError):
            pass
        if isinstance(credits, (int, float)):
            self.credits += credits
        else:
            self.credits_unknown += 1
        log.info("firecrawl_call", extra={"endpoint": endpoint, "domain": domain, "status": raw.status,
                                          "credits_used": credits, "credits_total": self.credits,
                                          "calls_total": sum(self.calls.values())})
        return raw

    def is_blocked(self, raw: RawResponse) -> bool:
        """API-level refusal stops the whole source; a target-level block drops only that domain."""
        if raw.status in (401, 402, 403, 429):
            reason = {401: "invalid API key", 402: "out of Firecrawl credits", 403: "forbidden",
                      429: "Firecrawl rate limit"}[raw.status]
            self.api_stop_reason = f"Firecrawl API HTTP {raw.status} ({reason})"
            log.warning("firecrawl_api_refused", extra={"status": raw.status, "reason": reason,
                                                        "hint": "whole source stopped for this run"})
            return True
        if super().is_blocked(raw):  # e.g. an HTML challenge page instead of API JSON
            self.api_stop_reason = "non-JSON / challenge answer from the Firecrawl API"
            return True
        try:
            meta_q = json.loads(raw.query or "{}")
        except ValueError:
            meta_q = {}
        if meta_q.get("endpoint") == "/v2/scrape":
            reason = self._target_block_reason(raw)
            if reason:
                domain = meta_q.get("domain") or _domain_of(raw.url)
                self.blocked_domains[domain] = reason
                log.warning("firecrawl_target_blocked", extra={"domain": domain, "url": raw.url, "reason": reason,
                                                               "hint": "domain dropped for this run"})
        return False

    @staticmethod
    def _target_block_reason(raw: RawResponse) -> str | None:
        try:
            payload = json.loads(raw.body)
        except ValueError:
            return None
        data = payload.get("data") or {}
        meta = data.get("metadata") or {}
        code = meta.get("statusCode")
        if code in (401, 403, 407, 429):
            return f"target HTTP {code}"
        err = " ".join(str(x) for x in (payload.get("error"), meta.get("error")) if x)
        if err and _TARGET_BLOCK_RE.search(err):
            return f"target blocked: {err[:120]}"
        return None

    def run_summary(self) -> str | None:
        if not self.calls and not self.blocked_domains:
            return None
        credits = f"{self.credits:g}" + (f" (+{self.credits_unknown} calls without creditsUsed)" if self.credits_unknown else "")
        parts = [self.api_stop_reason] if self.api_stop_reason else []
        parts += [f"firecrawl calls: search={self.calls['search']} scrape={self.calls['scrape']}",
                 f"credits used: {credits}"]
        if self.skipped_robots:
            parts.append(f"skipped by target robots.txt: {dict(self.skipped_robots)}")
        if self.blocked_domains:
            parts.append(f"domains stopped: {self.blocked_domains}")
        return "; ".join(parts)

    # ---- parse ---------------------------------------------------------------------------
    def parse(self, raw: RawResponse) -> list[CourseRecord]:
        if raw.status != 200:
            return []
        try:
            meta_q = json.loads(raw.query or "{}")
        except ValueError:
            meta_q = {}
        if meta_q.get("endpoint") != "/v2/scrape":
            return []  # search responses hold no course data
        payload = self.load_json(raw)
        data = payload.get("data") or {}
        meta = data.get("metadata") or {}
        if meta.get("statusCode") not in (None, 200):
            return []
        info = data.get("json")
        if not isinstance(info, dict):
            return []
        url = meta.get("sourceURL") or meta.get("url") or raw.url
        domain = meta_q.get("domain") or _domain_of(url)
        recs = self.build_many(raw, [info], lambda j: self._fields(j, url, domain))
        return [r.model_copy(update={"search_term": meta_q.get("term")}) for r in recs]

    def _fields(self, j: dict, url: str, domain: str) -> CourseFields | None:
        title = j.get("title")
        if not isinstance(title, str) or not title.strip():
            return None
        platform = PROVIDER_BY_DOMAIN.get(domain, domain)
        provider = j.get("provider") if isinstance(j.get("provider"), str) and j.get("provider").strip() else None
        provider = f"{provider} ({platform})" if provider and platform.lower() not in provider.lower() else (provider or platform)

        def num(v):
            return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None

        total, weekly, weeks = num(j.get("total_hours")), num(j.get("weekly_hours")), num(j.get("weeks"))
        duration = j.get("duration_text") if isinstance(j.get("duration_text"), str) else None
        if total is not None:
            duration = f"{total:g} hours"
        elif weekly is not None and weeks is not None:
            duration = f"{weeks:g} weeks, {weekly:g} hours per week"
        skills = [s for s in j.get("skills") or [] if isinstance(s, str) and s.strip()]
        description = j.get("description") if isinstance(j.get("description"), str) else None
        if skills:  # listed skills help the tagger
            description = ((description or "").rstrip() + "\nSkills: " + ", ".join(skills)).strip()
        subs = [s for s in j.get("subtitles") or [] if isinstance(s, str)]
        cert = j.get("certificate") if isinstance(j.get("certificate"), str) and j.get("certificate").strip() else None
        path = urlsplit(url).path.strip("/")
        return CourseFields(
            title=title,
            source_course_id=f"{domain}/{path}" if path else domain,
            url=url,
            provider=provider,
            description=description,
            price=j.get("price"),
            currency=j.get("currency") if isinstance(j.get("currency"), str) else None,
            is_free=j.get("is_free") if isinstance(j.get("is_free"), bool) else None,
            duration=duration,
            languages=[x for x in j.get("languages") or [] if isinstance(x, str)] or None,
            level=j.get("level") if isinstance(j.get("level"), str) else None,
            credential=Bilingual.same(cert) if cert else None,
            notes=[f"domain={domain}", "extracted by Firecrawl LLM json mode"]
                  + ([f"subtitles: {', '.join(subs)}"] if subs else []),
        )
