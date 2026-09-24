"""Course pipeline: collect (requests -> course_raw_responses) and parse (raw -> courses).

Same rules as the job pipeline: raw-first storage, a failing source never stops the run,
blocked sources are abandoned for the run, parse is rebuilt from stored raws only.
"""
from __future__ import annotations

import uuid
from collections import deque
from dataclasses import dataclass

from ..config import AppConfig
from ..db import Database
from ..fetcher import Fetcher, FetchError, RobotsDisallowed
from ..logging_setup import get_logger
from ..models import utcnow
from ..pipeline import SourceResult
from .base import CourseAdapter, SourceStop
from .models import CourseRecord
from .registry import COURSE_REGISTRY

log = get_logger(__name__)

RAW_TABLE = "course_raw_responses"
RUNS_TABLE = "course_source_runs"


def apply_opt_in_politeness(adapter: CourseAdapter, fetcher: Fetcher, cfg: AppConfig) -> tuple[float, float]:
    """Slow opt-in sources down: per-host spacing is at least courses.opt_in_min/max_delay_seconds.

    A source config may ask for slower (`min_delay_seconds`/`max_delay_seconds`), never faster.
    Returns the (min, max) applied.
    """
    c = cfg.courses
    lo = max(float(adapter.cfg.get("min_delay_seconds", c.opt_in_min_delay_seconds)), c.opt_in_min_delay_seconds)
    hi = max(float(adapter.cfg.get("max_delay_seconds", c.opt_in_max_delay_seconds)), c.opt_in_max_delay_seconds, lo)
    for host in adapter.hosts:
        cur_lo, cur_hi = fetcher.limiter.per_host.get(host, fetcher.limiter.default)
        fetcher.limiter.per_host[host] = (max(cur_lo, lo), max(cur_hi, hi))
    return lo, hi


def collect_courses(
    cfg: AppConfig,
    db: Database,
    fetcher: Fetcher,
    sources: list[str] | None = None,
    limit: int | None = None,
) -> list[SourceResult]:
    """Fetch every enabled course source; store each response in course_raw_responses."""
    run_id = uuid.uuid4().hex[:12]
    if "change-me" in cfg.http.contact_email:
        log.warning("contact_email_not_set", extra={"hint": "set http.contact_email in config.yaml"})
    names = sources or list(cfg.courses.sources)
    results = []
    for name in names:
        result = SourceResult(name)
        started = utcnow()
        cls = COURSE_REGISTRY.get(name)
        src_cfg = cfg.courses.sources.get(name)
        if cls is None:
            result.status, result.message = "failed", "unknown course source (not in registry)"
        elif src_cfg is None or not src_cfg.enabled:
            result.status = "disabled"
            result.message = "disabled in config" + (" (opt-in: ToS-sensitive)" if cls.opt_in else "")
        else:
            adapter = cls(cfg, src_cfg, fetcher)
            ok, why = adapter.ready()
            if not ok:
                result.status, result.message = "skipped", why
                log.info("course_source_skipped", extra={"source": name, "reason": why})
            else:
                if adapter.opt_in:
                    lo, hi = apply_opt_in_politeness(adapter, fetcher, cfg)
                    log.warning("opt_in_course_source_enabled",
                                extra={"source": name, "min_delay_s": lo, "max_delay_s": hi,
                                       "max_requests": adapter.max_requests()})
                _collect_one(adapter, db, run_id, limit, result, fetcher.dry_run)
                summary = adapter.run_summary()
                if summary:
                    result.message = f"{result.message}; {summary}" if result.message else summary
                    log.info("course_source_summary", extra={"source": name, "summary": summary})
        db.log_run(run_id, name, started, utcnow(), result.status, result.requests, result.raw_new,
                   result.raw_duplicate, result.message, table=RUNS_TABLE)
        log.info("course_source_done", extra={"run_id": run_id, "source": name, "status": result.status,
                                              "requests": result.requests, "raw_new": result.raw_new,
                                              "raw_duplicate": result.raw_duplicate, "detail": result.message})
        results.append(result)
    return results


def _collect_one(adapter: CourseAdapter, db: Database, run_id: str, limit: int | None,
                 result: SourceResult, dry_run: bool) -> None:
    max_fail = adapter.app_cfg.http.max_consecutive_failures
    cap = adapter.max_requests()
    consecutive_failures = 0
    last_error: str | None = None
    try:
        queue = deque(adapter.plan())
    except Exception as exc:  # noqa: BLE001
        log.exception("course_plan_error", extra={"source": adapter.name})
        result.status, result.message = "failed", f"plan failed: {exc!r}"
        return
    seen: set[str] = set()
    attempts = 0
    while queue:
        req = queue.popleft()
        # meta["key"] distinguishes POST requests to the same API endpoint (e.g. Firecrawl).
        key = f"{req.url}|{sorted((req.params or {}).items())}|{req.meta.get('key', '')}"
        if key in seen:
            continue
        seen.add(key)
        if attempts >= cap:
            result.status = "capped" if adapter.opt_in else result.status
            result.message = f"stopped at request cap {cap} ({len(queue) + 1} planned requests not made)"
            log.warning("course_request_cap", extra={"source": adapter.name, "cap": cap})
            return
        attempts += 1
        try:
            raw = adapter.fetch(req)
        except RobotsDisallowed as exc:
            result.status, result.message = "robots_disallowed", f"robots.txt disallows {exc}"
            log.warning("robots_disallowed", extra={"source": adapter.name, "url": str(exc)})
            return
        except SourceStop as exc:
            result.status, result.message = exc.status, str(exc)
            log.warning("course_source_stopped", extra={"source": adapter.name, "reason": str(exc)})
            return
        except FetchError as exc:
            consecutive_failures += 1
            last_error = str(exc)
            log.warning("fetch_failed", extra={"source": adapter.name, "error": str(exc)})
            if consecutive_failures >= max_fail or adapter.opt_in:
                result.status, result.message = "failed", str(exc)
                return
            continue
        except Exception as exc:  # noqa: BLE001 - an adapter bug must not kill the run
            log.exception("course_adapter_error", extra={"source": adapter.name})
            result.status, result.message = "failed", repr(exc)
            return
        if raw is None:  # dry run
            continue
        result.requests += 1
        raw.run_id = run_id
        # RAW FIRST: store before anything else looks at it.
        if db.insert_raw(raw, table=RAW_TABLE):
            result.raw_new += 1
        else:
            result.raw_duplicate += 1
        if adapter.is_blocked(raw):
            result.status, result.message = "blocked", f"HTTP {raw.status} / challenge page at {raw.url}"
            log.warning("course_source_blocked", extra={"source": adapter.name, "url": raw.url, "status": raw.status,
                                                        "hint": "source stopped for this run; do not retry soon"})
            return
        if raw.status >= 400 and raw.status != 404:
            consecutive_failures += 1
            log.warning("bad_status", extra={"source": adapter.name, "url": raw.url, "status": raw.status})
            if consecutive_failures >= max_fail or adapter.opt_in:
                result.status, result.message = "failed", f"HTTP {raw.status} at {raw.url}"
                return
        else:
            consecutive_failures = 0
        if raw.status == 404:
            log.warning("not_found", extra={"source": adapter.name, "url": raw.url})
        try:
            # Depth-first: follow-ups (detail pages, scrapes) run right after their parent, so a
            # block they reveal takes effect before further searches on the same site.
            queue.extendleft(reversed(adapter.follow(raw, req)))
        except Exception as exc:  # noqa: BLE001
            log.warning("course_follow_failed", extra={"source": adapter.name, "url": raw.url, "error": repr(exc)})
        if limit and result.raw_new + result.raw_duplicate >= limit:
            result.message = f"stopped at --limit {limit}"
            return
    if dry_run:
        result.status = "dry_run"
    elif last_error and result.requests == 0:
        result.status, result.message = "failed", last_error


@dataclass
class CourseParseSummary:
    raw_seen: int = 0
    raw_failed: int = 0
    courses_parsed: int = 0
    courses_kept: int = 0


def parse_courses(cfg: AppConfig, db: Database, source: str | None = None, rebuild: bool = False) -> CourseParseSummary:
    """Rebuild `courses` purely from course_raw_responses. Idempotent."""
    s = CourseParseSummary()
    adapters = {name: cls(cfg, cfg.courses.sources.get(name)) for name, cls in COURSE_REGISTRY.items()}
    if rebuild:
        db.delete_courses(source)
    batch: dict[str, CourseRecord] = {}
    for raw in db.iter_raw(source, table=RAW_TABLE):
        s.raw_seen += 1
        adapter = adapters.get(raw.source)
        if adapter is None:
            continue
        try:
            records = adapter.parse(raw)
        except Exception as exc:  # noqa: BLE001
            s.raw_failed += 1
            log.warning("course_raw_parse_failed", extra={"source": raw.source, "url": raw.url, "raw_id": raw.id,
                                                          "error": repr(exc)})
            continue
        for rec in records:
            s.courses_parsed += 1
            prev = batch.get(rec.id)
            if prev is not None and prev.first_seen_at and rec.first_seen_at and prev.first_seen_at < rec.first_seen_at:
                rec = rec.model_copy(update={"first_seen_at": prev.first_seen_at})
            batch[rec.id] = rec  # oldest-first raws: newest version wins
    db.upsert_courses(list(batch.values()))
    s.courses_kept = len(batch)
    log.info("course_parse_done", extra=s.__dict__)
    return s
