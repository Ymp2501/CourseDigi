"""The three pipeline stages: collect (fetch -> raw), parse (raw -> postings), filtering."""
from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass, field

from .config import AppConfig
from .db import Database
from .fetcher import Fetcher, FetchError, RobotsDisallowed
from .logging_setup import get_logger
from .models import JobPosting, utcnow
from . import parsing as P
from .sources import REGISTRY, looks_blocked

log = get_logger(__name__)


# ------------------------------------------------------------------------ collect ----


@dataclass
class SourceResult:
    source: str
    status: str = "ok"
    requests: int = 0
    raw_new: int = 0
    raw_duplicate: int = 0
    message: str | None = None


def collect(
    cfg: AppConfig,
    db: Database,
    fetcher: Fetcher,
    sources: list[str] | None = None,
    city: str | None = None,
    limit: int | None = None,
) -> list[SourceResult]:
    """Fetch every enabled source and store raw responses. A failing source never stops the run.

    `limit` caps the number of stored responses per source.
    """
    run_id = uuid.uuid4().hex[:12]
    if "change-me" in cfg.http.contact_email:
        log.warning("contact_email_not_set", extra={"hint": "set http.contact_email in config.yaml"})
    names = sources or list(cfg.sources)
    results = []
    for name in names:
        result = SourceResult(name)
        started = utcnow()
        adapter_cls = REGISTRY.get(name)
        src_cfg = cfg.sources.get(name)
        if adapter_cls is None:
            result.status, result.message = "failed", "unknown source (not in registry)"
        elif src_cfg is None or not src_cfg.enabled:
            # ToS-restricted sources must be explicitly opted in via config, even with --source.
            result.status = "disabled"
            result.message = "disabled in config" + (" (ToS-restricted: opt-in only)" if adapter_cls.tos_restricted else "")
        else:
            if adapter_cls.tos_restricted:
                log.warning("tos_restricted_source_enabled", extra={"source": name})
            adapter = adapter_cls(cfg, src_cfg, fetcher)
            _collect_one(adapter, db, run_id, city, limit, result, fetcher.dry_run)
            summary = adapter.run_summary() if hasattr(adapter, "run_summary") else None
            if summary:  # e.g. Firecrawl calls / credits used / stop reason
                result.message = f"{result.message}; {summary}" if result.message else summary
        db.log_run(run_id, name, started, utcnow(), result.status, result.requests, result.raw_new,
                   result.raw_duplicate, result.message)
        log.info("source_done", extra={"run_id": run_id, "source": name, "status": result.status,
                                       "requests": result.requests, "raw_new": result.raw_new,
                                       "raw_duplicate": result.raw_duplicate, "detail": result.message})
        results.append(result)
    return results


def _collect_one(adapter, db: Database, run_id: str, city: str | None, limit: int | None,
                 result: SourceResult, dry_run: bool) -> None:
    max_fail = adapter.app_cfg.http.max_consecutive_failures
    consecutive_failures = 0
    last_error: str | None = None
    plan = [(q, c) for q, c in adapter.plan() if city is None or c is None or c.lower() == city.lower()]
    for query, plan_city in plan:
        try:
            for raw in adapter.search(query, plan_city):
                result.requests += 1
                raw.run_id = run_id
                # RAW FIRST: store before anything else looks at it.
                if db.insert_raw(raw):
                    result.raw_new += 1
                else:
                    result.raw_duplicate += 1
                if looks_blocked(raw):
                    result.status, result.message = "blocked", f"HTTP {raw.status} / challenge page at {raw.url}"
                    log.warning("source_blocked", extra={"source": adapter.name, "url": raw.url, "status": raw.status})
                    return
                if raw.status >= 400 and raw.status != 404:
                    consecutive_failures += 1
                    log.warning("bad_status", extra={"source": adapter.name, "url": raw.url, "status": raw.status})
                    if consecutive_failures >= max_fail:
                        result.status, result.message = "failed", f"{consecutive_failures} consecutive failures"
                        return
                else:
                    consecutive_failures = 0
                if raw.status == 404:
                    log.warning("not_found", extra={"source": adapter.name, "url": raw.url})
                if limit and result.raw_new + result.raw_duplicate >= limit:
                    result.message = f"stopped at --limit {limit}"
                    return
        except RobotsDisallowed as exc:
            result.status, result.message = "robots_disallowed", f"robots.txt disallows {exc}"
            log.warning("robots_disallowed", extra={"source": adapter.name, "url": str(exc)})
            return
        except FetchError as exc:
            consecutive_failures += 1
            last_error = str(exc)
            log.warning("fetch_failed", extra={"source": adapter.name, "error": str(exc)})
            if consecutive_failures >= max_fail:
                result.status, result.message = "failed", str(exc)
                return
        except Exception as exc:  # noqa: BLE001 - an adapter bug must not kill the whole run
            log.exception("adapter_error", extra={"source": adapter.name})
            result.status, result.message = "failed", repr(exc)
            return
    if dry_run:
        result.status = "dry_run"
    elif last_error and result.requests == 0:
        result.status, result.message = "failed", last_error


# -------------------------------------------------------------------------- parse ----


def filter_reason(p: JobPosting, cfg: AppConfig, raw_source: str | None = None) -> str | None:
    """Why a posting is out of scope (None = keep).

    `raw_source` = the source of the stored raw the posting came from. Source settings are read from it first,
    so an import-only source whose postings carry another name (apify_jobs -> indeed / naukri / ncs) keeps its
    own `require_role_family`.
    """
    f = cfg.filters
    src = (cfg.sources.get(raw_source) if raw_source else None) or cfg.sources.get(p.source)
    # A source may relax the role-family filter (e.g. firecrawl_jobs covers every roles.yaml role;
    # postings without a taxonomy role are then skipped by the demand export instead).
    require_family = src.get("require_role_family", f.require_role_family) if src else f.require_role_family
    if f.require_target_city and p.city is None and not (f.include_remote and p.remote_flag):
        return "not_target_city"
    if require_family and p.role_family_guess is None:
        return "no_role_family"
    if p.experience_min is not None and p.experience_min > f.max_experience_years:
        return "too_experienced"
    if any(P.contains_keyword(p.title_raw or "", kw) for kw in f.exclude_title_keywords):
        return "excluded_title"
    return None


@dataclass
class ParseSummary:
    raw_seen: int = 0
    raw_failed: int = 0
    postings_parsed: int = 0
    postings_kept: int = 0
    dropped: Counter = field(default_factory=Counter)


def parse_all(cfg: AppConfig, db: Database, source: str | None = None, rebuild: bool = False) -> ParseSummary:
    """Rebuild postings purely from stored raw responses. Safe to run any number of times."""
    summary = ParseSummary()
    adapters = {name: cls(cfg, cfg.sources.get(name)) for name, cls in REGISTRY.items()}
    if rebuild:
        db.delete_postings(source)
        if source:  # postings named after another source (apify_jobs -> indeed/naukri/ncs) go by their raw
            db.con.execute("DELETE FROM postings WHERE raw_id IN (SELECT id FROM raw_responses WHERE source = ?)",
                           [source])
    batch: dict[str, JobPosting] = {}
    for raw in db.iter_raw(source):
        summary.raw_seen += 1
        adapter = adapters.get(raw.source)
        if adapter is None:
            continue
        try:
            postings = adapter.parse(raw)
        except Exception as exc:  # noqa: BLE001 - e.g. invalid JSON in a stored body
            summary.raw_failed += 1
            log.warning("raw_parse_failed", extra={"source": raw.source, "url": raw.url, "raw_id": raw.id, "error": repr(exc)})
            continue
        for p in postings:
            summary.postings_parsed += 1
            reason = filter_reason(p, cfg, raw.source)
            if reason:
                summary.dropped[reason] += 1
                continue
            prev = batch.get(p.id)
            if prev is not None and prev.first_seen_at and prev.first_seen_at < p.first_seen_at:
                p = p.model_copy(update={"first_seen_at": prev.first_seen_at})
            batch[p.id] = p  # raws are oldest-first, so the newest version wins
    db.upsert_postings(list(batch.values()))
    summary.postings_kept = len(batch)
    log.info("parse_done", extra={"raw_seen": summary.raw_seen, "raw_failed": summary.raw_failed,
                                  "postings_parsed": summary.postings_parsed, "postings_kept": summary.postings_kept,
                                  "dropped": dict(summary.dropped)})
    return summary
