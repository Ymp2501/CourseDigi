"""Import Apify job seed files (`coursedigi-scraper import-apify-seed`).

Format `coursedigi.apify_jobs.v1` (see `sources/apify_jobs.py`): one file per Apify actor run with minimal,
redacted job fields. Each valid file is stored as ONE raw response with source `apify_jobs`:
  * body = the whole file with e-mails / phone numbers scrubbed from every text value, serialised with sorted keys
    (stable content hash -> re-importing the same file is a no-op);
  * url = `seed://apify/<board>/<run_id>`; fetched_at = the file's `fetched_at`; city = the config city name.
Invalid files (bad JSON, wrong format, unknown board, no items list) are skipped and reported.
Postings are built later by the normal `parse` (ApifyJobsAdapter), with `source` = indeed | naukri | ncs.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .config import AppConfig
from .db import Database
from .firecrawl_seed import SeedError, _parse_ts, resolve_seed_dirs
from .logging_setup import get_logger
from .models import RawResponse, sha256, utcnow
from .sources.apify_jobs import BOARD_SOURCES, SEED_FORMAT
from .sources.firecrawl_jobs import redact_pii_json

log = get_logger(__name__)
SOURCE = "apify_jobs"
DEFAULT_SEED_DIR = "seed/apify_jobs"


@dataclass
class ApifySeedImportSummary:
    files_seen: int = 0
    stored_new: int = 0
    already_stored: int = 0
    items: int = 0
    by_board: dict[str, int] = field(default_factory=dict)
    by_city: dict[str, int] = field(default_factory=dict)
    dirs: list[str] = field(default_factory=list)
    malformed: list[tuple[str, str]] = field(default_factory=list)


def apify_seed_to_raw(cfg: AppConfig, envelope: dict, name: str = "") -> RawResponse:
    if not isinstance(envelope, dict):
        raise SeedError("not a JSON object")
    if envelope.get("format") != SEED_FORMAT:
        raise SeedError(f"format is {envelope.get('format')!r}, expected {SEED_FORMAT!r}")
    board = envelope.get("source")
    if board not in BOARD_SOURCES:
        raise SeedError(f"unknown source {board!r} (expected one of {', '.join(BOARD_SOURCES)})")
    if not isinstance(envelope.get("items"), list):
        raise SeedError("missing items list")
    city_cfg = cfg.city(str(envelope.get("city") or ""))
    if city_cfg is None:
        log.warning("seed_unknown_city", extra={"file": name, "city": envelope.get("city")})
    fetched = _parse_ts(envelope.get("fetched_at"))
    if fetched is None:
        log.warning("seed_bad_fetched_at", extra={"file": name, "fetched_at": envelope.get("fetched_at")})
        fetched = utcnow()
    body = json.dumps(redact_pii_json(envelope), ensure_ascii=False, sort_keys=True)
    run_id = envelope.get("run_id") if isinstance(envelope.get("run_id"), str) else None
    url = f"seed://apify/{board}/{run_id or sha256(body)[:16]}"
    meta = json.dumps({"endpoint": "seed", "actor": envelope.get("actor"), "roles": envelope.get("roles"),
                       "query": envelope.get("query"), "seed_file": name}, ensure_ascii=False)
    return RawResponse(source=SOURCE, url=url, status=200, content_type="application/json", body=body,
                       fetched_at=fetched, query=meta, city=city_cfg.name if city_cfg else None, run_id="seed-import")


def import_apify_seed_dir(cfg: AppConfig, db: Database, directory: str | Path) -> ApifySeedImportSummary:
    s = ApifySeedImportSummary()
    d = Path(directory)
    if not d.is_dir():
        raise FileNotFoundError(f"seed directory not found: {d}")
    s.dirs.append(str(d))
    for path in sorted(p for p in d.rglob("*.json") if p.is_file()):
        s.files_seen += 1
        rel = str(path.relative_to(d))
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            raw = apify_seed_to_raw(cfg, envelope, rel)
        except (ValueError, UnicodeDecodeError) as exc:  # JSONDecodeError and SeedError are ValueErrors
            s.malformed.append((rel, str(exc)[:200]))
            log.warning("seed_file_skipped", extra={"file": rel, "error": str(exc)[:200]})
            continue
        if db.insert_raw(raw):
            s.stored_new += 1
        else:
            s.already_stored += 1
        board = envelope["source"]
        s.items += len(envelope["items"])
        s.by_board[board] = s.by_board.get(board, 0) + 1
        city = str(envelope.get("city") or "?")
        s.by_city[city] = s.by_city.get(city, 0) + 1
    log.info("apify_seed_import_done", extra={"dir": str(d), "files": s.files_seen, "new": s.stored_new,
                                              "duplicate": s.already_stored, "malformed": len(s.malformed)})
    return s


def import_apify_seed_dirs(cfg: AppConfig, db: Database, directories: list[str | Path]) -> ApifySeedImportSummary:
    total = ApifySeedImportSummary()
    for d in resolve_seed_dirs(directories):
        s = import_apify_seed_dir(cfg, db, d)
        total.files_seen += s.files_seen
        total.stored_new += s.stored_new
        total.already_stored += s.already_stored
        total.items += s.items
        for k, v in s.by_board.items():
            total.by_board[k] = total.by_board.get(k, 0) + v
        for k, v in s.by_city.items():
            total.by_city[k] = total.by_city.get(k, 0) + v
        total.malformed += [(f"{d.name}/{n}", e) for n, e in s.malformed]
        total.dirs.append(str(d))
    return total
