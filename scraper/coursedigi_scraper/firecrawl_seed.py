"""Import Firecrawl / web-search job seed files (`coursedigi-scraper import-firecrawl-seed`).

One JSON file per tool call, format `coursedigi.firecrawl_jobs.v1`:
    {"format": "coursedigi.firecrawl_jobs.v1",
     "tool": "firecrawl_scrape" | "firecrawl_search" | "parallel_web_search",
     "fetched_at": "ISO8601", "city": "jaipur" | "lucknow", "role_hint": "<role id>" | null,
     "query": "..." | null, "page_url": "..." | null, "request": {...}, "response": {...}, "checks": "..."}

Each valid file is stored as ONE raw response (source "firecrawl_jobs") in `raw_responses`:
  * body = the whole envelope with e-mails / phone numbers scrubbed from every text value
    (URL fields untouched), serialised with sorted keys -> the content hash is stable, so
    re-importing the same file is a no-op (idempotent);
  * url = page_url (scrapes) or a synthetic `seed://<tool>?q=<query>` (searches);
  * fetched_at = the file's fetched_at; city = the config city name.
Invalid files (bad JSON, wrong format/tool, no response) are skipped and reported.
Postings are built later by the normal `parse` (FirecrawlJobsAdapter.parse).
"""
from __future__ import annotations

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


class SeedError(ValueError):
    pass


@dataclass
class SeedImportSummary:
    files_seen: int = 0
    stored_new: int = 0
    already_stored: int = 0
    by_tool: dict[str, int] = field(default_factory=dict)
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
    return RawResponse(source=SOURCE, url=url, status=200, content_type="application/json", body=body,
                       fetched_at=fetched, query=meta, city=city_cfg.name if city_cfg else None, run_id="seed-import")


def import_seed_dir(cfg: AppConfig, db: Database, directory: str | Path) -> SeedImportSummary:
    s = SeedImportSummary()
    d = Path(directory)
    if not d.is_dir():
        raise FileNotFoundError(f"seed directory not found: {d}")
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
        tool = envelope["tool"]
        s.by_tool[tool] = s.by_tool.get(tool, 0) + 1
    log.info("seed_import_done", extra={"dir": str(d), "files": s.files_seen, "new": s.stored_new,
                                        "duplicate": s.already_stored, "malformed": len(s.malformed)})
    return s
