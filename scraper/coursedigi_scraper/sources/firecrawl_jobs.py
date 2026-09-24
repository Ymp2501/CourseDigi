"""Firecrawl JOB source (paid third-party API) - DISABLED by default, needs FIRECRAWL_API_KEY.

!!! TERMS-OF-SERVICE WARNING !!!
Job boards (Naukri, Indeed, Apna, WorkIndia, Shine, TimesJobs, foundit, Internshala, NCS)
restrict automated collection in their Terms of Service. Having a third party (Firecrawl)
fetch the pages does NOT remove those terms. Enabling this source is the owner's choice and
responsibility; keep volumes small. See DATA_NOTES.md.

Listing-page-first flow (never whole sites, never crawls):
  1. For each (keyword x city x domain): POST https://api.firecrawl.dev/v2/search
        {"query": "site:<domain> <keyword> jobs in <city>", "limit": search_limit, "sources": ["web"]}
  2. From the results, take up to `scrape_per_search` URLs on that domain that look like
     LISTING pages (`url_pattern`), whose TARGET robots.txt allows our user agent, within the
     per-domain cap (`max_scrapes_per_domain`, 35) and the global call cap (`max_requests`, 220).
  3. For each: POST https://api.firecrawl.dev/v2/scrape
        {"url", "formats": [{"type": "json", "schema": LISTING_SCHEMA, "prompt"}], "onlyMainContent": true,
         "proxy": "basic", "blockAds": true, "maxAge", "timeout", "redactPII": true, "location": {"country": "IN"}}
     `data.json.postings[]` become postings through the common normalisation (`make_posting`).

Safety machinery is shared with the course adapter (`courses/firecrawl.py`): whitelisted
request bodies (`assert_safe_job_body`), proxy always "basic", no actions/profile/headers/
cookies/mobile, `redactPII` always true, `location` only {"country": "IN"}; no crawl/map/
extract/agent/batch endpoints; paced (>= 1 s), never retried, capped; a target domain is
dropped on the first blocked/captcha/401/403/429 scrape; the whole source stops on an
API-level 401/402/403/429. Every call and the reported `creditsUsed` are logged.

PII: besides Firecrawl's `redactPII`, e-mail addresses and phone numbers are removed from
every text value of a response before it is stored (`redact_pii_json`), and again from
every posting field at parse time (`scrub_pii`). URL-valued fields are left untouched.

The same `parse` handles (a) live API responses stored by `search()` and (b) seed files
imported with `coursedigi-scraper import-firecrawl-seed` (format `coursedigi.firecrawl_jobs.v1`,
see `firecrawl_seed.py`).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote_plus, urljoin, urlsplit

import yaml

from ..courses.firecrawl import (
    API_HOST, SCRAPE_URL, SEARCH_URL, UnsafeRequest, _SCRAPE_KEYS, _SEARCH_KEYS, _TARGET_BLOCK_RE, assert_safe_body,
)
from ..fetcher import FetchError
from ..logging_setup import get_logger
from ..models import JobPosting, RawResponse
from .base import PostingFields, SourceAdapter

log = get_logger(__name__)

SEED_FORMAT = "coursedigi.firecrawl_jobs.v1"
SEED_TOOLS = ("firecrawl_scrape", "firecrawl_search", "parallel_web_search")

DEFAULT_DOMAINS = ["naukri.com", "in.indeed.com", "apna.co", "workindia.in", "shine.com", "timesjobs.com",
                   "foundit.in", "internshala.com", "ncs.gov.in"]
#: Search-result URLs that look like LISTING pages (what we scrape). Overridable per domain.
DEFAULT_LISTING_PATTERNS = {
    "naukri.com": r"-jobs(-in-|$|\?|/)",
    "in.indeed.com": r"/q-.*-jobs|/jobs\?|-jobs\.html|/m/jobs",
    "apna.co": r"/jobs(/|\?|$)|-jobs-in-",
    "workindia.in": r"-jobs(-in-|/|$)|/jobs",
    "shine.com": r"/job-search/",
    "timesjobs.com": r"jobs-in-|/job-search|searchjobs|/candidate/job-search",
    "foundit.in": r"/srp/|-jobs-in-|/search/",
    "internshala.com": r"/jobs/",
    "ncs.gov.in": r"",
}
#: URLs that look like a SINGLE job ad (used to accept search hits as weak posting candidates).
JOB_URL_PATTERNS = {
    "naukri.com": r"/job-listings-",
    "in.indeed.com": r"/viewjob|/rc/clk|[?&]jk=",
    "apna.co": r"/job/",
    "workindia.in": r"/job-detail|/jobs/[^/]+/\d+|/jd/",
    "shine.com": r"/jobs/[^/]+/[^/]+/\d+",
    "timesjobs.com": r"/job-detail/",
    "foundit.in": r"/job/",
    "internshala.com": r"/job/detail/|/internship/detail/",
    "ncs.gov.in": r"jobdetail|JobDetail|/job-detail",
}
_BRANDS = r"naukri(\.com)?|indeed(\.com)?|apna(\.co)?|workindia(\.in)?|shine(\.com)?|timesjobs(\.com)?|foundit(\.in)?" \
          r"|monster(\.com)?|internshala(\.com)?|ncs|national career service"
_BRAND_SUFFIX = re.compile(r"\s*[-|–—:]\s*(" + _BRANDS + r")\s*$", re.I)
_LISTING_TITLE = re.compile(
    r"\b\d[\d,+]*\s*\+?\s*(jobs|vacancies|openings|job openings)\b|\bjobs?\s+in\b|\bvacanc(y|ies)\s+in\b|\bjob openings\b"
    r"|\bjobs?\s+(for|near)\b|\bjobs?,?\s+(apply|search)\b|\bnaukri\s+in\b|\blatest\b.*\bjobs\b", re.I)

LISTING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "postings": {
            "type": "array",
            "description": "Every individual job posting card shown on this listing page",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Job title exactly as shown"},
                    "company": {"type": ["string", "null"], "description": "Hiring company as shown"},
                    "location": {"type": ["string", "null"], "description": "Location text as shown"},
                    "experience_text": {"type": ["string", "null"], "description": "Experience text exactly as shown"},
                    "salary_text": {"type": ["string", "null"], "description": "Salary text exactly as shown"},
                    "education_text": {"type": ["string", "null"], "description": "Education requirement as shown"},
                    "skills_listed": {"type": "array", "items": {"type": "string"},
                                      "description": "Skills / tags listed on the card"},
                    "employment_type": {"type": ["string", "null"], "description": "Full time / part time etc."},
                    "posted_text": {"type": ["string", "null"], "description": "Posted date text, e.g. '2 days ago'"},
                    "job_url": {"type": ["string", "null"], "description": "Link to the individual job page"},
                    "snippet": {"type": ["string", "null"], "description": "Short description text on the card"},
                },
                "required": ["title"],
            },
        }
    },
    "required": ["postings"],
}
EXTRACT_PROMPT = ("Extract every job posting card listed on this page. Copy values exactly as written, in the "
                  "original language. Use null or an empty list for anything the card does not show. Do not guess, "
                  "translate or convert. Do not include phone numbers or e-mail addresses.")

_JOB_SCRAPE_KEYS = _SCRAPE_KEYS | {"redactPII", "location"}
ALLOWED_LOCATION = {"country": "IN"}


def assert_safe_job_body(endpoint: str, body: dict) -> None:
    """Course-adapter rules, plus: scrape MUST carry redactPII=true; `location` only {"country": "IN"}."""
    if endpoint == "search":
        assert_safe_body("search", body)
        return
    if endpoint != "scrape":
        raise UnsafeRequest(f"unknown endpoint {endpoint!r}")
    extra = set(body) - _JOB_SCRAPE_KEYS
    if extra:
        raise UnsafeRequest(f"scrape: forbidden keys {sorted(extra)}")
    if body.get("redactPII") is not True:
        raise UnsafeRequest("scrape: redactPII must be true")
    if "location" in body and body["location"] != ALLOWED_LOCATION:
        raise UnsafeRequest(f"scrape: location must be {ALLOWED_LOCATION}, got {body['location']!r}")
    formats = body.get("formats", [])
    if not isinstance(formats, list):
        raise UnsafeRequest("scrape: formats must be a list")
    for f in formats:
        if isinstance(f, dict):
            if set(f) - {"type", "schema", "prompt"} or f.get("type") not in ("json", "markdown"):
                raise UnsafeRequest(f"scrape: forbidden format {f!r}")
        elif f not in ("json", "markdown"):
            raise UnsafeRequest(f"scrape: forbidden format {f!r}")
    # The extraction schema legitimately names a "location" FIELD, so the forbidden-word scan
    # runs on everything except `formats` (checked structurally above) and the allowed extras.
    rest = {k: v for k, v in body.items() if k not in ("redactPII", "location", "formats")}
    assert_safe_body("scrape", rest)  # proxy == basic, no actions/profile/headers/cookies/mobile


# ------------------------------------------------------------------------ PII ----

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_PHONES = [
    re.compile(r"(?<![\w+])(?:\+?91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)"),      # mobiles
    re.compile(r"(?<!\d)\+91[\s.-]?\d{2,4}[\s.-]?\d{6,8}(?!\d)"),                  # +91 landlines
    re.compile(r"(?<![\d.,])0\d{2,4}[\s-]\d{6,8}(?!\d)"),                           # 0141-2345678
    re.compile(r"(?<![\d.,])1800[\s-]?\d{3}[\s-]?\d{4}(?!\d)"),                     # toll-free
]
REDACTED = "[redacted]"


def scrub_pii(text: str | None) -> str | None:
    if not text:
        return text
    text = _EMAIL.sub(REDACTED, text)
    for rx in _PHONES:
        text = rx.sub(REDACTED, text)
    return text


def has_pii(text: str | None) -> bool:
    return bool(text) and (text != scrub_pii(text))


def _is_url_key(key: str) -> bool:
    k = key.lower()
    return "url" in k or "link" in k or "href" in k


def redact_pii_json(obj: Any, key: str = "") -> Any:
    """Scrub e-mails/phones from every string in a JSON value, except URL-valued fields."""
    if isinstance(obj, dict):
        return {k: redact_pii_json(v, str(k)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_pii_json(v, key) for v in obj]
    if isinstance(obj, str):
        if _is_url_key(key) or obj.startswith(("http://", "https://")):
            return obj
        return scrub_pii(obj)
    return obj


# -------------------------------------------------------------------- helpers ----


def _domain_of(url: str | None) -> str:
    return (urlsplit(url or "").hostname or "").lower().removeprefix("www.")


def _on_domain(url: str, domain: str) -> bool:
    host = _domain_of(url)
    return host == domain or host.endswith("." + domain)


def _registered_domain(url: str | None) -> str:
    """Map a URL's host onto one of the known domains when possible (m.naukri.com -> naukri.com)."""
    host = _domain_of(url)
    for d in DEFAULT_DOMAINS:
        if host == d or host.endswith("." + d):
            return d
    return host


def _s(v: Any) -> str | None:
    if v is None or isinstance(v, (dict, list, bool)):
        return None
    s = re.sub(r"\s+", " ", str(v)).strip()
    return s or None


def _str_list(v: Any) -> list[str]:
    if isinstance(v, str):
        v = re.split(r"[,|•·;]", v)
    if not isinstance(v, list):
        return []
    out = []
    for x in v:
        s = _s(x)
        if s and s not in out:
            out.append(s)
    return out


def _maybe_json(v: Any) -> Any:
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return None
    return v


def _hash(*parts: str | None) -> str:
    key = "|".join(re.sub(r"\s+", " ", (p or "")).strip().casefold() for p in parts)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]


def extract_postings_list(response: Any) -> list[dict] | None:
    """Tolerant: response.json.postings | response.data.json.postings | response.postings (| lists)."""
    response = _maybe_json(response)
    if not isinstance(response, dict):
        return None
    candidates = []
    data = _maybe_json(response.get("data"))
    for container in (response, data if isinstance(data, dict) else None):
        if not isinstance(container, dict):
            continue
        j = _maybe_json(container.get("json"))
        if isinstance(j, dict):
            candidates.append(j.get("postings"))
        elif isinstance(j, list):
            candidates.append(j)
        candidates.append(container.get("postings"))
    for c in candidates:
        if isinstance(c, list):
            return [x for x in c if isinstance(x, dict)]
    return None


def extract_search_hits(response: Any) -> list[dict]:
    """response.web[] | response.data.web[] | response.data[] | response.results[] (title/url/description)."""
    response = _maybe_json(response)
    if isinstance(response, list):
        items = response
    elif isinstance(response, dict):
        data = _maybe_json(response.get("data"))
        items = None
        for c in (response.get("web"), data.get("web") if isinstance(data, dict) else None,
                  data if isinstance(data, list) else None, response.get("results")):
            if isinstance(c, list):
                items = c
                break
        items = items or []
    else:
        items = []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        desc = it.get("description") or it.get("snippet") or it.get("content")
        if not desc and isinstance(it.get("excerpts"), list):
            desc = " ".join(str(x) for x in it["excerpts"] if isinstance(x, str))
        out.append({"title": _s(it.get("title")), "url": _s(it.get("url")), "description": _s(desc)})
    return out


def response_metadata_status(response: Any) -> int | None:
    response = _maybe_json(response)
    if not isinstance(response, dict):
        return None
    for c in (response, _maybe_json(response.get("data"))):
        if isinstance(c, dict) and isinstance(c.get("metadata"), dict):
            code = c["metadata"].get("statusCode")
            return code if isinstance(code, int) else None
    return None


# -------------------------------------------------------------------- adapter ----


class FirecrawlJobsAdapter(SourceAdapter):
    name = "firecrawl_jobs"
    query_based = True
    tos_restricted = True

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.calls: Counter = Counter()
        self.credits = 0.0
        self.credits_unknown = 0
        self.scrapes_per_domain: Counter = Counter()
        self.blocked_domains: dict[str, str] = {}
        self.skipped_robots: Counter = Counter()
        self._queued: set[str] = set()
        self.api_stop_reason: str | None = None
        self.capped = False
        self.no_key = False

    # ---- config -----------------------------------------------------------------------
    @staticmethod
    def _key() -> str | None:
        return os.environ.get("FIRECRAWL_API_KEY") or None

    def max_requests(self) -> int:
        return int(self.cfg.get("max_requests", 220))

    def calls_total(self) -> int:
        return sum(self.calls.values())

    def domains(self) -> list[dict]:
        out = []
        for d in self.cfg.get("domains", DEFAULT_DOMAINS) or []:
            spec = {"domain": d} if isinstance(d, str) else dict(d)
            spec["domain"] = spec["domain"].lower().removeprefix("www.")
            spec.setdefault("url_pattern", DEFAULT_LISTING_PATTERNS.get(spec["domain"], ""))
            out.append(spec)
        return out

    def keywords(self) -> list[str]:
        """`keywords` from config, else `keywords_from: role_families` (their search_queries), else the
        first English `job_keywords` of each role in roles.yaml (optionally only `roles:`). Capped by `max_keywords`."""
        cap = int(self.cfg.get("max_keywords", 6))
        kws = self.cfg.get("keywords")
        if not kws and self.cfg.get("keywords_from") == "role_families":
            kws = [q for fam in self.app_cfg.role_families.values() for q in fam.search_queries]
        if not kws:
            kws = self._taxonomy_keywords()
        out: list[str] = []
        for k in kws or []:
            k = str(k).strip()
            if k and k.lower() not in (x.lower() for x in out):
                out.append(k)
        return out[:cap]

    def _taxonomy_keywords(self) -> list[str]:
        path = self.app_cfg.resolve_path(self.app_cfg.taxonomy_dir) / "roles.yaml"
        try:
            roles = (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("roles") or []
        except (OSError, yaml.YAMLError) as exc:
            log.warning("firecrawl_jobs_roles_unreadable", extra={"path": str(path), "error": str(exc)})
            return []
        only = set(self.cfg.get("roles") or [])
        out = []
        for r in roles:
            if only and r.get("id") not in only:
                continue
            jk = r.get("job_keywords") or {}
            en = jk.get("en") if isinstance(jk, dict) else jk
            if en:
                out.append(str(en[0]))
        return out

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._key()}", "Content-Type": "application/json"}

    # ---- plan / search ------------------------------------------------------------------
    def plan(self) -> list[tuple[str | None, str | None]]:
        if not self._key():
            self.no_key = True
            log.warning("firecrawl_jobs_no_key", extra={"hint": "set FIRECRAWL_API_KEY; nothing will be fetched"})
            return []
        if self.fetcher is not None:
            lo = max(float(self.cfg.get("min_delay_seconds", 1.0)), 1.0)
            hi = max(float(self.cfg.get("max_delay_seconds", 2.0)), lo)
            self.fetcher.limiter.per_host[API_HOST] = (lo, hi)
        cities = [c.name for c in self.app_cfg.cities]
        # keyword-major order, so the global cap still spreads calls over every domain and city
        return [(f"site:{spec['domain']} {kw} jobs in {city}", city)
                for kw in self.keywords() for city in cities for spec in self.domains()]

    _QUERY_RE = re.compile(r"^site:(\S+)\s+(.+?)\s+jobs in\s+(.+)$")

    def _stopped(self) -> bool:
        if self.api_stop_reason:
            return True
        if self.calls_total() >= self.max_requests():
            if not self.capped:
                self.capped = True
                log.warning("firecrawl_jobs_cap_reached", extra={"max_requests": self.max_requests()})
            return True
        return False

    def search(self, query: str | None, city: str | None) -> Iterator[RawResponse]:
        if not self._key() or not query or self._stopped():
            return
        m = self._QUERY_RE.match(query)
        if not m:
            log.warning("firecrawl_jobs_bad_query", extra={"query": query})
            return
        domain, keyword = m.group(1).lower(), m.group(2)
        spec = next((s for s in self.domains() if s["domain"] == domain), {"domain": domain, "url_pattern": ""})
        if domain in self.blocked_domains:
            return
        body = {"query": query, "limit": int(self.cfg.get("search_limit", 10)), "sources": ["web"]}
        raw = self._call("search", body, domain, keyword, city, f"{SEARCH_URL}?q={quote_plus(query)}")
        if raw is None:
            return
        yield raw
        if self._api_refused(raw) or raw.status != 200:
            return
        for url in self._listing_urls(raw, spec):
            if self._stopped() or domain in self.blocked_domains:
                return
            body = {
                "url": url,
                "formats": [{"type": "json", "schema": LISTING_SCHEMA, "prompt": EXTRACT_PROMPT}],
                "onlyMainContent": True,
                "proxy": "basic",
                "blockAds": True,
                "maxAge": int(self.cfg.get("max_age_ms", 172_800_000)),
                "timeout": int(self.cfg.get("timeout_ms", 45_000)),
                "redactPII": True,
                "location": dict(ALLOWED_LOCATION),
            }
            raw = self._call("scrape", body, domain, keyword, city, url)
            if raw is None:
                return
            yield raw
            if self._api_refused(raw):
                return
            reason = self._target_block_reason(raw)
            if reason:
                self.blocked_domains[domain] = reason
                log.warning("firecrawl_jobs_target_blocked", extra={"domain": domain, "url": url, "reason": reason,
                                                                    "hint": "domain dropped for this run"})
                return

    def _listing_urls(self, raw: RawResponse, spec: dict) -> list[str]:
        domain, pattern = spec["domain"], spec.get("url_pattern") or ""
        per_search = int(self.cfg.get("scrape_per_search", 2))
        per_domain = int(self.cfg.get("max_scrapes_per_domain", 35))
        out = []
        try:
            hits = extract_search_hits(json.loads(raw.body))
        except ValueError:
            return []
        for hit in hits:
            url = (hit.get("url") or "").split("#")[0]
            if len(out) >= per_search or self.scrapes_per_domain[domain] >= per_domain:
                break
            if not url.startswith("http") or not _on_domain(url, domain) or url in self._queued:
                continue
            if pattern and not re.search(pattern, url):
                continue
            if self.cfg.get("check_target_robots", True) and not self._target_robots_allow(url, domain):
                continue
            self._queued.add(url)
            self.scrapes_per_domain[domain] += 1
            out.append(url)
        return out

    def _target_robots_allow(self, url: str, domain: str) -> bool:
        try:
            ok = self.fetcher.robots.allowed(url)
        except FetchError as exc:
            self.skipped_robots[domain] += 1
            log.warning("firecrawl_jobs_target_robots_unreachable", extra={"domain": domain, "url": url, "error": str(exc)})
            return False
        if not ok:
            self.skipped_robots[domain] += 1
            log.info("firecrawl_jobs_target_robots_disallow", extra={"domain": domain, "url": url})
        return ok

    def _call(self, endpoint: str, body: dict, domain: str, keyword: str, city: str | None,
              record_url: str) -> RawResponse | None:
        if self.fetcher is None:
            raise RuntimeError("firecrawl_jobs: no fetcher configured")
        assert_safe_job_body(endpoint, body)
        meta = json.dumps({"endpoint": f"/v2/{endpoint}", "domain": domain, "keyword": keyword}, ensure_ascii=False)
        api_url = SEARCH_URL if endpoint == "search" else SCRAPE_URL
        raw = self.fetcher.post_json(api_url, source=self.name, body=body, headers=self._headers(),
                                     record_url=record_url, query=meta)
        if raw is None:  # dry run
            return None
        self.calls[endpoint] += 1
        credits = None
        try:
            payload = json.loads(raw.body)
            credits = payload.get("creditsUsed") if isinstance(payload, dict) else None
            # PII never stored: scrub text values (URLs untouched) before the raw leaves the adapter.
            raw = RawResponse(source=raw.source, url=raw.url, status=raw.status, content_type=raw.content_type,
                              body=json.dumps(redact_pii_json(payload), ensure_ascii=False), query=raw.query,
                              fetched_at=raw.fetched_at)
        except ValueError:
            pass
        raw.city = city
        if isinstance(credits, (int, float)):
            self.credits += credits
        else:
            self.credits_unknown += 1
        log.info("firecrawl_jobs_call", extra={"endpoint": endpoint, "domain": domain, "status": raw.status,
                                               "credits_used": credits, "credits_total": self.credits,
                                               "calls_total": self.calls_total()})
        return raw

    def _api_refused(self, raw: RawResponse) -> bool:
        if raw.status in (401, 402, 403, 429):
            reason = {401: "invalid API key", 402: "out of Firecrawl credits", 403: "forbidden",
                      429: "Firecrawl rate limit"}[raw.status]
            self.api_stop_reason = f"Firecrawl API HTTP {raw.status} ({reason})"
            log.warning("firecrawl_jobs_api_refused", extra={"status": raw.status, "reason": reason,
                                                             "hint": "whole source stopped for this run"})
            return True
        return False

    @staticmethod
    def _target_block_reason(raw: RawResponse) -> str | None:
        try:
            payload = json.loads(raw.body)
        except ValueError:
            return "non-JSON answer"
        if not isinstance(payload, dict):
            return None
        data = payload.get("data") or {}
        meta = data.get("metadata") or {} if isinstance(data, dict) else {}
        code = meta.get("statusCode")
        if code in (401, 403, 407, 429):
            return f"target HTTP {code}"
        err = " ".join(str(x) for x in (payload.get("error"), meta.get("error")) if x)
        if err and _TARGET_BLOCK_RE.search(err):
            return f"target blocked: {err[:120]}"
        return None

    def run_summary(self) -> str | None:
        if self.no_key:
            return "no FIRECRAWL_API_KEY - nothing fetched"
        if not self.calls and not self.blocked_domains:
            return None
        credits = f"{self.credits:g}" + (f" (+{self.credits_unknown} calls without creditsUsed)" if self.credits_unknown else "")
        parts = [self.api_stop_reason] if self.api_stop_reason else []
        if self.capped:
            parts.append(f"stopped at max_requests={self.max_requests()}")
        parts += [f"firecrawl calls: search={self.calls['search']} scrape={self.calls['scrape']}",
                  f"credits used: {credits}"]
        if self.skipped_robots:
            parts.append(f"skipped by target robots.txt: {dict(self.skipped_robots)}")
        if self.blocked_domains:
            parts.append(f"domains stopped: {self.blocked_domains}")
        return "; ".join(parts)

    # ---- parse ------------------------------------------------------------------------
    def parse(self, raw: RawResponse) -> list[JobPosting]:
        if raw.status != 200:
            return []
        payload = self.load_json(raw)
        try:
            meta_q = json.loads(raw.query or "{}")
        except ValueError:
            meta_q = {}
        if isinstance(payload, dict) and payload.get("format") == SEED_FORMAT:
            tool = payload.get("tool")
            response = payload.get("response")
            page_url = _s(payload.get("page_url"))
            city_hint = _s(payload.get("city"))
        else:
            tool = {"/v2/scrape": "firecrawl_scrape", "/v2/search": "firecrawl_search"}.get(meta_q.get("endpoint"))
            response = payload
            page_url = raw.url if tool == "firecrawl_scrape" else None
            city_hint = raw.city
        city_cfg = self.app_cfg.city(city_hint) if city_hint else None
        city_name = city_cfg.name if city_cfg else None
        if tool == "firecrawl_scrape":
            if response_metadata_status(response) not in (None, 200):
                return []
            items = extract_postings_list(response) or []
            return self._from_postings(raw, items, page_url, city_name)
        if tool in ("firecrawl_search", "parallel_web_search"):
            if not self.cfg.get("parse_search_hits", True):
                return []
            return self._from_search_hits(raw, extract_search_hits(response), city_name)
        return []

    def _locations(self, loc: str | None, city_name: str | None) -> list[str]:
        """The card's location; the page's city only when the card shows NO location.

        A location that names no target city (another city, or a bare locality) is kept as-is and so
        gets no city (filtered out as not_target_city) - unless `page_city_for_unmatched_location: true`,
        which appends the page's city as a fallback (risky: boards mix in nearby cities)."""
        if loc:
            if city_name and self.cfg.get("page_city_for_unmatched_location", False):
                return [loc, city_name]
            return [loc]
        return [city_name] if city_name else []

    def _from_postings(self, raw: RawResponse, items: list[dict], page_url: str | None,
                       city_name: str | None) -> list[JobPosting]:
        urls = []
        for it in items:
            u = _s(it.get("job_url"))
            urls.append(urljoin(page_url or "", u).split("#")[0] if u else None)
        counts = Counter(u for u in urls if u)

        def extract(idx: int, it: dict) -> tuple[PostingFields, list[str]] | None:
            title = scrub_pii(_s(it.get("title")))
            if not title:
                return None
            company = scrub_pii(_s(it.get("company")))
            loc = scrub_pii(_s(it.get("location")))
            job_url = urls[idx]
            if job_url and (counts[job_url] > 1 or job_url == page_url or not job_url.startswith("http")):
                job_url = None  # not a per-job link - do not use it as an identity
            skills = [scrub_pii(s) for s in _str_list(it.get("skills_listed"))]
            snippet = scrub_pii(_s(it.get("snippet")))
            desc_parts = [x for x in (snippet, ("Skills: " + ", ".join(skills)) if skills else None) if x]
            locations = self._locations(loc, city_name)
            if job_url:
                sid = f"{_registered_domain(job_url)}:{job_url}"
            else:
                sid = f"h:{_hash(title, company, city_name or loc)}"
            f = PostingFields(
                title=title,
                source_job_id=sid,
                source_url=job_url or (f"{page_url}#{idx}" if page_url else None),
                company=company,
                locations=locations,
                description="\n".join(desc_parts) or None,
                posted_at=_s(it.get("posted_text")),
                salary_raw=scrub_pii(_s(it.get("salary_text"))),
                experience_raw=scrub_pii(_s(it.get("experience_text"))),
                experience_is_field=True,
                education_raw=scrub_pii(_s(it.get("education_text"))),
                employment_type=scrub_pii(_s(it.get("employment_type"))),
            )
            return f, skills

        out = []
        for idx, it in enumerate(items):
            try:
                res = extract(idx, it)
                if res is None:
                    continue
                f, skills = res
                p = self.make_posting(raw, f)
                out.append(p.model_copy(update={"skills_listed": json.dumps(skills, ensure_ascii=False) if skills else None}))
            except Exception as exc:  # noqa: BLE001 - one bad card never kills the page
                log.warning("posting_parse_failed", extra={"source": self.name, "url": raw.url, "index": idx,
                                                           "error": repr(exc)})
        return out

    def _from_search_hits(self, raw: RawResponse, hits: list[dict], city_name: str | None) -> list[JobPosting]:
        def extract(hit: dict) -> PostingFields | None:
            fields = search_hit_fields(hit)
            if fields is None:
                return None
            title, company, url, desc = fields
            title, company, desc = scrub_pii(title), scrub_pii(company), scrub_pii(desc)
            text = " ".join(x for x in (hit.get("title"), desc) if x)
            loc = next((c.name for c in self.app_cfg.cities
                        if any(re.search(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])", text.lower()) for a in c.all_names)),
                       None)
            return PostingFields(
                title=title,
                source_job_id=f"{_registered_domain(url)}:{url}",
                source_url=url,
                company=company,
                locations=[loc] if loc else ([city_name] if city_name else []),
                description=desc,
            )

        return self.build_many(raw, hits, extract)


def looks_like_job_url(url: str | None) -> bool:
    if not url:
        return False
    pat = JOB_URL_PATTERNS.get(_registered_domain(url))
    return bool(pat and re.search(pat, url))


def search_hit_fields(hit: dict) -> tuple[str, str | None, str, str | None] | None:
    """(title, company, url, description) if a search hit looks like ONE job ad, else None.

    Accepted when the URL matches a per-domain job-ad pattern, or the title has a
    "<title> - <company>" / "<title> at <company>" shape. Listing-style titles
    ("120 Data Entry jobs in Jaipur") are always rejected.
    """
    title, url, desc = hit.get("title"), hit.get("url"), hit.get("description")
    if not title or not url or not url.startswith("http"):
        return None
    title = _BRAND_SUFFIX.sub("", title).strip()
    if _LISTING_TITLE.search(title):
        return None
    company = None
    m = re.match(r"^(.+?)\s+(?:at|@)\s+(.+)$", title, re.I)
    if m:
        title, company = m.group(1).strip(), m.group(2).strip()
    else:
        parts = [p.strip() for p in re.split(r"\s+[-|–—]\s+", title) if p.strip()]
        if len(parts) >= 2:
            cand = parts[1]
            if not re.search(r"\d|\byrs?\b|\byears?\b|\bjobs?\b", cand, re.I):
                company = cand
            title = parts[0]
    if company:
        company = re.split(r"\s+[-|–—]\s+", company)[0].strip() or None
    if not (company or looks_like_job_url(url)):
        return None
    return title, company, url.split("#")[0], desc
