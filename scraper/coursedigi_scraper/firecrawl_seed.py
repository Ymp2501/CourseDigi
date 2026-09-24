"""Import Firecrawl / web-search job seed files (`coursedigi-scraper import-firecrawl-seed`).

One JSON file per tool call, format `coursedigi.firecrawl_jobs.v1`:
    {"format": "coursedigi.firecrawl_jobs.v1",
     "tool": "firecrawl_scrape" | "firecrawl_search" | "parallel_web_search",
     "fetched_at": "ISO8601", "city": "jaipur" | "lucknow", "role_hint": "<role id>" | null,
     "query": "..." | null, "page_url": "..." | null, "request": {...}, "response": {...}, "checks": "..."}

Parallel web-search files may also carry an `extracted` block (collector-written, copied only from
the search excerpts): {"postings": [<card dicts, same keys as Firecrawl cards>], "portal_counts": [
{"domain", "url", "text", "count", "city", "role_hint"}]}. Such a file is stored with source
**`parallel_jobs`** and its `extracted.postings` become real postings (ParallelJobsAdapter); its
`portal_counts` go to the `portal_counts` table (a future demand signal, NOT used in role_demand).
A parallel file without `extracted` keeps the old weak-hit behaviour under source `firecrawl_jobs`.

Each valid file is stored as ONE raw response (source "firecrawl_jobs" / "parallel_jobs") in `raw_responses`:
  * body = the whole envelope with e-mails / phone numbers scrubbed from every text value
    (URL fields untouched), serialised with sorted keys -> the content hash is stable, so
    re-importing the same file is a no-op (idempotent);
  * url = page_url (scrapes) or a synthetic `seed://<tool>?q=<query>` (searches);
  * fetched_at = the file's fetched_at; city = the config city name.
Invalid files (bad JSON, wrong format/tool, no response) are skipped and reported.
Postings are built later by the normal `parse` (FirecrawlJobsAdapter.parse).
"""
from __future__ import annotations

import glob as _glob
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

from .config import AppConfig
from .db import Database
from .logging_setup import get_logger
from .models import RawResponse, sha256, utcnow
from .sources.firecrawl_jobs import SEED_FORMAT, SEED_TOOLS, redact_pii_json

log = get_logger(__name__)
SOURCE = "firecrawl_jobs"
PARALLEL_SOURCE = "parallel_jobs"
#: Both seed sources (role_coverage condition (a) reads raws of these sources).
SEED_SOURCES = (SOURCE, PARALLEL_SOURCE)
#: Default seed directories, relative to the config directory.
DEFAULT_SEED_DIRS = ("seed/firecrawl_jobs", "seed/parallel_jobs")


class SeedError(ValueError):
    pass


@dataclass
class SeedImportSummary:
    files_seen: int = 0
    stored_new: int = 0
    already_stored: int = 0
    by_tool: dict[str, int] = field(default_factory=dict)
    by_source: dict[str, int] = field(default_factory=dict)
    portal_counts: int = 0
    dirs: list[str] = field(default_factory=list)
    malformed: list[tuple[str, str]] = field(default_factory=list)


def _parse_ts(value) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def has_extracted_postings(envelope: dict) -> bool:
    """True for a parallel_web_search file whose `extracted.postings` is a list (possibly empty)."""
    ex = envelope.get("extracted")
    return (envelope.get("tool") == "parallel_web_search" and isinstance(ex, dict)
            and isinstance(ex.get("postings"), list))


def seed_source(envelope: dict) -> str:
    return PARALLEL_SOURCE if has_extracted_postings(envelope) else SOURCE


def portal_count_rows(envelope: dict, fetched_at: datetime | None) -> list[dict]:
    """Valid `extracted.portal_counts` entries (count must be a non-negative int)."""
    ex = envelope.get("extracted")
    items = ex.get("portal_counts") if isinstance(ex, dict) else None
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        count = it.get("count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            continue
        out.append({"city": str(it.get("city") or envelope.get("city") or "").strip().lower() or None,
                    "role_id": it.get("role_hint") or envelope.get("role_hint"),
                    "domain": it.get("domain"), "url": it.get("url"), "count": count,
                    "text": redact_pii_json(it.get("text")) if isinstance(it.get("text"), str) else None,
                    "fetched_at": fetched_at})
    return out


def seed_to_raw(cfg: AppConfig, envelope: dict, name: str = "") -> RawResponse:
    if not isinstance(envelope, dict):
        raise SeedError("not a JSON object")
    if envelope.get("format") != SEED_FORMAT:
        raise SeedError(f"format is {envelope.get('format')!r}, expected {SEED_FORMAT!r}")
    tool = envelope.get("tool")
    if tool not in SEED_TOOLS:
        raise SeedError(f"unknown tool {tool!r}")
    resp = envelope.get("response")
    if isinstance(resp, str):
        try:
            resp = json.loads(resp)
        except ValueError as exc:
            raise SeedError("response is a string but not JSON") from exc
    if not isinstance(resp, (dict, list)) or not resp:
        raise SeedError("missing/empty response")
    city_cfg = cfg.city(str(envelope.get("city") or ""))
    if city_cfg is None:
        log.warning("seed_unknown_city", extra={"file": name, "city": envelope.get("city")})
    fetched = _parse_ts(envelope.get("fetched_at"))
    if fetched is None:
        log.warning("seed_bad_fetched_at", extra={"file": name, "fetched_at": envelope.get("fetched_at")})
        fetched = utcnow()
    body = json.dumps(redact_pii_json(envelope), ensure_ascii=False, sort_keys=True)
    page_url = envelope.get("page_url") if isinstance(envelope.get("page_url"), str) else None
    query = envelope.get("query") if isinstance(envelope.get("query"), str) else None
    if tool == "firecrawl_scrape" and page_url:
        url = page_url
    elif query:
        url = f"seed://{tool}?q={quote_plus(query)}"
    else:
        url = f"seed://{tool}/{sha256(body)[:16]}"
    meta = json.dumps({"endpoint": "seed", "tool": tool, "role_hint": envelope.get("role_hint"),
                       "seed_file": name}, ensure_ascii=False)
    return RawResponse(source=seed_source(envelope), url=url, status=200, content_type="application/json", body=body,
                       fetched_at=fetched, query=meta, city=city_cfg.name if city_cfg else None, run_id="seed-import")


def resolve_seed_dirs(specs: list[str | Path]) -> list[Path]:
    """Directories from paths or glob patterns ("seed/*_jobs"). A pattern that matches nothing is an error."""
    out: list[Path] = []
    for spec in specs:
        text = str(spec)
        if any(ch in text for ch in "*?["):
            hits = sorted(Path(h) for h in _glob.glob(text) if Path(h).is_dir())
            if not hits:
                raise FileNotFoundError(f"no seed directory matches: {text}")
            out.extend(hits)
        else:
            out.append(Path(text))
    for d in out:
        if not d.is_dir():
            raise FileNotFoundError(f"seed directory not found: {d}")
    return list(dict.fromkeys(out))


def import_seed_dirs(cfg: AppConfig, db: Database, directories: list[str | Path]) -> SeedImportSummary:
    """Import several seed directories (paths or globs) into one summary."""
    total = SeedImportSummary()
    for d in resolve_seed_dirs(directories):
        s = import_seed_dir(cfg, db, d)
        total.files_seen += s.files_seen
        total.stored_new += s.stored_new
        total.already_stored += s.already_stored
        total.portal_counts += s.portal_counts
        for k, v in s.by_tool.items():
            total.by_tool[k] = total.by_tool.get(k, 0) + v
        for k, v in s.by_source.items():
            total.by_source[k] = total.by_source.get(k, 0) + v
        total.malformed += [(f"{d.name}/{n}", e) for n, e in s.malformed]
        total.dirs.append(str(d))
    return total


def import_seed_dir(cfg: AppConfig, db: Database, directory: str | Path) -> SeedImportSummary:
    s = SeedImportSummary()
    d = Path(directory)
    if not d.is_dir():
        raise FileNotFoundError(f"seed directory not found: {d}")
    s.dirs.append(str(d))
    for path in sorted(p for p in d.rglob("*.json") if p.is_file()):
        s.files_seen += 1
        rel = str(path.relative_to(d))
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            raw = seed_to_raw(cfg, envelope, rel)
        except (ValueError, UnicodeDecodeError) as exc:  # JSONDecodeError and SeedError are ValueErrors
            s.malformed.append((rel, str(exc)[:200]))
            log.warning("seed_file_skipped", extra={"file": rel, "error": str(exc)[:200]})
            continue
        # Raw id = source|url|content hash (not the file name), so a renamed copy is still a duplicate.
        if db.insert_raw(raw):
            s.stored_new += 1
        else:
            s.already_stored += 1
        # portal counts are keyed by the raw id and replaced on every import (idempotent).
        s.portal_counts += db.replace_portal_counts(raw.id, portal_count_rows(envelope, raw.fetched_at))
        tool = envelope["tool"]
        s.by_tool[tool] = s.by_tool.get(tool, 0) + 1
        s.by_source[raw.source] = s.by_source.get(raw.source, 0) + 1
    log.info("seed_import_done", extra={"dir": str(d), "files": s.files_seen, "new": s.stored_new,
                                        "duplicate": s.already_stored, "malformed": len(s.malformed),
                                        "portal_counts": s.portal_counts})
    return s
