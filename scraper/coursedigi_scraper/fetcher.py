"""Polite HTTP fetching: per-host rate limiting, robots.txt, retries with backoff.

The pipeline is sequential, but the limiter also holds a per-host lock for the whole
request so that two threads can never hit the same host at once.
"""
from __future__ import annotations

import random
import threading
import time
from contextlib import contextmanager
from typing import Callable, Iterator
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from .config import HttpConfig
from .logging_setup import get_logger
from .models import RawResponse

log = get_logger(__name__)


class FetchError(Exception):
    """Network failure that persisted after all retries."""


class RobotsDisallowed(Exception):
    """robots.txt forbids this URL for our user agent."""


class HostRateLimiter:
    """At most one in-flight request per host, and a random delay between requests."""

    def __init__(
        self,
        min_delay: float,
        max_delay: float,
        per_host: dict[str, tuple[float, float]] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        rng: random.Random | None = None,
    ):
        self.default = (min_delay, max_delay)
        self.per_host = per_host or {}
        self.sleep, self.clock = sleep, clock
        self.rng = rng or random.Random()
        self._locks: dict[str, threading.Lock] = {}
        self._next_allowed: dict[str, float] = {}
        self._guard = threading.Lock()

    def _lock(self, host: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(host, threading.Lock())

    @contextmanager
    def acquire(self, host: str) -> Iterator[None]:
        with self._lock(host):
            wait = self._next_allowed.get(host, 0.0) - self.clock()
            if wait > 0:
                self.sleep(wait)
            try:
                yield
            finally:
                lo, hi = self.per_host.get(host, self.default)
                self._next_allowed[host] = self.clock() + self.rng.uniform(lo, hi)


class RobotsCache:
    """Downloads and caches robots.txt once per host (scheme+netloc)."""

    def __init__(self, client: httpx.Client, limiter: HostRateLimiter, user_agent: str):
        self.client, self.limiter, self.user_agent = client, limiter, user_agent
        self._cache: dict[str, RobotFileParser] = {}
        self._unreachable: dict[str, str] = {}  # base -> network error while fetching robots.txt

    def allowed(self, url: str) -> bool:
        """True/False from robots.txt. Raises FetchError if the host could not be reached at all."""
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        parser = self._cache.get(base)
        if parser is None:
            parser = self._load(base, parts.netloc)
            self._cache[base] = parser
        if base in self._unreachable:
            raise FetchError(f"{parts.netloc} unreachable (robots.txt fetch failed: {self._unreachable[base]})")
        return parser.can_fetch(self.user_agent, url)

    def _load(self, base: str, host: str) -> RobotFileParser:
        parser = RobotFileParser(base + "/robots.txt")
        try:
            with self.limiter.acquire(host):
                resp = self.client.get(base + "/robots.txt")
            status = resp.status_code
        except httpx.HTTPError as exc:
            # Conservative: if we cannot read robots.txt we do not crawl the host.
            log.warning("robots_fetch_failed", extra={"host": host, "error": str(exc)})
            parser.disallow_all = True
            self._unreachable[base] = str(exc)
            return parser
        if status in (401, 403) or status >= 500:
            parser.disallow_all = True
        elif status >= 400:
            parser.allow_all = True  # no robots.txt -> everything allowed (RFC 9309)
        else:
            parser.parse(resp.text.splitlines())
        log.info("robots_loaded", extra={"host": host, "status": status})
        return parser


class Fetcher:
    """GET with robots check, per-host politeness and exponential backoff on 429/5xx."""

    def __init__(
        self,
        cfg: HttpConfig,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        dry_run: bool = False,
        rng: random.Random | None = None,
    ):
        self.cfg = cfg
        self.sleep = sleep
        self.dry_run = dry_run
        self.rng = rng or random.Random()
        self.user_agent = cfg.resolved_user_agent
        self.client = client or httpx.Client(
            timeout=cfg.timeout_seconds, follow_redirects=True, headers={"User-Agent": self.user_agent}
        )
        self.client.headers["User-Agent"] = self.user_agent
        self.limiter = HostRateLimiter(
            cfg.min_delay_seconds, cfg.max_delay_seconds, dict(cfg.per_host_delay), sleep=sleep, rng=self.rng
        )
        self.robots = RobotsCache(self.client, self.limiter, self.user_agent)
        self.request_count = 0
        self.planned_urls: list[str] = []  # filled in dry-run mode

    def close(self) -> None:
        self.client.close()

    def _backoff(self, attempt: int, retry_after: str | None) -> float:
        if retry_after and retry_after.strip().isdigit():
            return min(float(retry_after), self.cfg.backoff_max_seconds)
        wait = self.cfg.backoff_base_seconds * (2**attempt) + self.rng.uniform(0, 1)
        return min(wait, self.cfg.backoff_max_seconds)

    def get(
        self,
        url: str,
        *,
        source: str,
        query: str | None = None,
        city: str | None = None,
        params: dict | None = None,
        headers: dict | None = None,
        force_robots: bool = False,
        max_retries: int | None = None,
        retry_on_429: bool = True,
    ) -> RawResponse | None:
        """Fetch a URL. Returns the final response (any status) as a RawResponse.

        Returns None in dry-run mode. Raises RobotsDisallowed or FetchError.

        Stricter settings used by opt-in (ToS-sensitive) sources:
        `force_robots` checks robots.txt even when `http.respect_robots` is false,
        `max_retries` overrides the configured retry count, and `retry_on_429=False`
        returns a 429 immediately instead of backing off and trying again.
        `headers` are sent but never stored or logged (they may carry credentials).
        """
        full_url = str(httpx.URL(url, params=params)) if params else url
        if self.dry_run:
            self.planned_urls.append(full_url)
            log.info("dry_run_would_fetch", extra={"source": source, "url": full_url})
            return None
        if (self.cfg.respect_robots or force_robots) and not self.robots.allowed(full_url):
            raise RobotsDisallowed(full_url)

        host = urlsplit(full_url).netloc
        last_error: Exception | None = None
        resp: httpx.Response | None = None
        retries = self.cfg.max_retries if max_retries is None else max_retries
        for attempt in range(retries + 1):
            try:
                with self.limiter.acquire(host):
                    self.request_count += 1
                    resp = self.client.get(full_url, headers=headers)
                last_error = None
            except httpx.HTTPError as exc:
                last_error, resp = exc, None
                log.warning("fetch_error", extra={"source": source, "url": full_url, "attempt": attempt, "error": str(exc)})
            retryable = resp is None or (resp.status_code == 429 and retry_on_429) or resp.status_code >= 500
            if not retryable or attempt == retries:
                break
            wait = self._backoff(attempt, resp.headers.get("Retry-After") if resp is not None else None)
            log.info("backoff", extra={"source": source, "url": full_url, "attempt": attempt, "wait_s": round(wait, 1),
                                       "status": resp.status_code if resp is not None else None})
            self.sleep(wait)

        if resp is None:
            raise FetchError(f"{full_url}: {last_error}")
        log.info("fetched", extra={"source": source, "url": full_url, "status": resp.status_code, "bytes": len(resp.content)})
        return RawResponse(
            source=source,
            url=full_url,
            status=resp.status_code,
            content_type=resp.headers.get("content-type"),
            body=resp.text,
            query=query,
            city=city,
        )

    def post_form(self, url: str, *, source: str, data: dict, force_robots: bool = True) -> httpx.Response | None:
        """One polite form POST (used only for OAuth token exchange by opt-in API adapters).

        No retries. Robots-checked, rate-limited like `get`. The response is returned to
        the caller and NOT turned into a RawResponse: token responses must never be stored.
        The form data (client secrets) is never logged.
        """
        if self.dry_run:
            self.planned_urls.append(f"POST {url}")
            log.info("dry_run_would_post", extra={"source": source, "url": url})
            return None
        if (self.cfg.respect_robots or force_robots) and not self.robots.allowed(url):
            raise RobotsDisallowed(url)
        host = urlsplit(url).netloc
        try:
            with self.limiter.acquire(host):
                self.request_count += 1
                resp = self.client.post(url, data=data)
        except httpx.HTTPError as exc:
            raise FetchError(f"POST {url}: {exc}") from exc
        log.info("posted", extra={"source": source, "url": url, "status": resp.status_code})
        return resp

    def post_json(
        self,
        api_url: str,
        *,
        source: str,
        body: dict,
        headers: dict | None = None,
        record_url: str | None = None,
        query: str | None = None,
    ) -> RawResponse | None:
        """One polite JSON POST to a third-party API (e.g. Firecrawl). No retries (calls may cost money).

        robots.txt is NOT checked here: this calls an API with the caller's key, it does not
        crawl `api_url`. Callers that ask an API to fetch a *target* page must check the
        target's robots.txt themselves (see `robots.allowed`). `headers` (API keys) are sent
        but never stored or logged. The RawResponse is stored under `record_url` (default
        `api_url`) so raws can name the page they are about.
        """
        label = record_url or api_url
        if self.dry_run:
            self.planned_urls.append(f"POST {api_url} {body.get('query') or body.get('url') or ''}".rstrip())
            log.info("dry_run_would_post", extra={"source": source, "url": api_url, "about": label})
            return None
        host = urlsplit(api_url).netloc
        try:
            with self.limiter.acquire(host):
                self.request_count += 1
                resp = self.client.post(api_url, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise FetchError(f"POST {api_url}: {exc}") from exc
        log.info("posted", extra={"source": source, "url": api_url, "about": label, "status": resp.status_code,
                                  "bytes": len(resp.content)})
        return RawResponse(source=source, url=label, status=resp.status_code,
                           content_type=resp.headers.get("content-type"), body=resp.text, query=query)
