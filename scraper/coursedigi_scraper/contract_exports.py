"""Exports defined in shared/CONTRACT.md: skill_demand.csv, role_demand.csv (§4), courses.jsonl (§3).

Demand rules
  * Only canonical postings (id == canonical_id, i.e. after dedupe) that have a role in
    `posting_roles` (run `tag` first) and a city that maps to a `shared/reference/cities.json`
    id. Remote postings without a city and unmapped cities are skipped (counted in the summary).
  * City mapping: the posting's `city` (config city name) is compared, after case-folding and
    whitespace normalisation, with each cities.json entry's id, English name, Hindi name and
    aliases. First match wins.
  * A posting "has" a skill when posting_skills.confidence >= tagging.min_confidence.
  * Window: the posting date is posted_at, else first_seen_at. window_end = newest date,
    window_start = oldest date - or window_end - demand.window_days (older postings dropped).
    Both are the same on every row of one export.
  * share = postings_with_skill / postings_total, rounded to 4 decimals. Rows with 0 postings
    with the skill are not written.
role_coverage.csv  (which roles were actually LOOKED FOR in each city; CONTRACT §4)
  * One row per (city with any data) x (every role in roles.yaml).
  * sampled = 1 when (a) a successfully imported Firecrawl/web-search seed file (source firecrawl_jobs or
    parallel_jobs) for that city has role_hint = the role (a seed "succeeded" when its call returned no
    error / HTTP < 400 and at least one posting (scrape) or result (search); a Parallel search with an
    `extracted` block succeeds when it returned a results list, even with 0 postings for the role;
    failed, blocked, blank and never-executed calls do NOT count; an Apify seed file (source apify_jobs) that
    returned an items list marks every role in its `roles` list), OR (b) >= 1 canonical posting in that city
    (inside the window) was assigned the role.
    Other sources (NCS, Naukri, Shine... adapters) have no per-role query record, so only (b) applies.
  * postings_found = that city+role's postings_total in role_demand.csv (0 when none).
  * A city "has data" when it has >= 1 counted posting or >= 1 successful seed file.
  * window_start/window_end = the demand window (empty when no posting was counted).
  So sampled=1, postings_found=0 means "searched, found nothing"; sampled=0 means "never searched".
job_post_counts.csv  (CONTRACT §4b)
  * city_id, role_id, date, count: the role_demand.csv population per posting date (posted_at, else first
    seen). Counts only - from every source, job boards included.
job_listings.csv  (recent individual postings for the "jobs" UI; CONTRACT §4b)
  * ONLY sources in config `exports.listable_sources` (government NCS, employer career pages / ATS APIs).
    Job-board postings (naukri, indeed, shine, apna, firecrawl_jobs, parallel_jobs, ...) are never written.
  * Same posting set as role_demand.csv (canonical, role assigned, city mapped, inside the demand window),
    further limited to rows with a title and a safe http(s) URL. The `#<n>` fragment the Firecrawl/Parallel
    importers append to listing-page URLs is removed; any other URL is kept as-is, and non-http(s) URLs,
    URLs with credentials/whitespace/e-mails/phone numbers are dropped (the row too).
  * Never exported: description text, contact details, person names. Every text column is PII-scrubbed
    (`scrub_pii`); a row whose title or company contained an e-mail/phone number is dropped, other columns
    that contained one are blanked.
  * At most `JOB_LISTINGS_PER_CITY_ROLE` (25) newest rows per (city, role); newest = posted_at, else first seen.
courses.jsonl
  * One CONTRACT §3 record per course; `skills` = tagged skills with confidence >=
    tagging.min_confidence (highest confidence first), `fields` from course_fields.
  * `skills_confidence` = mean confidence of the exported skills (a single 0..1 number, as the
    contract says); the per-skill values are in the extra key `skill_confidences`.
  * `only_tagged=True` (default, config `courses.export_only_tagged`) writes only courses with
    at least one skill; `False` writes all.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from .config import AppConfig
from .db import Database
from .logging_setup import get_logger
from .sources.firecrawl_jobs import REDACTED, scrub_pii

log = get_logger(__name__)

SKILL_DEMAND_HEADER = ["city_id", "role_id", "skill_id", "postings_with_skill", "postings_total", "share",
                       "window_start", "window_end"]
ROLE_DEMAND_HEADER = ["city_id", "role_id", "postings_total", "window_start", "window_end"]
PORTAL_COUNTS_HEADER = ["city_id", "role_id", "domain", "count", "text", "fetched_at"]
ROLE_COVERAGE_HEADER = ["city_id", "role_id", "sampled", "postings_found", "window_start", "window_end"]
JOB_LISTINGS_HEADER = ["listing_id", "city_id", "role_id", "title", "company", "locality", "salary_text",
                       "experience_text", "employment_type", "posted_at", "seen_at", "url", "source_domain", "source"]
JOB_POST_COUNTS_HEADER = ["city_id", "role_id", "date", "count"]
JOB_LISTINGS_PER_CITY_ROLE = 25
SEED_SOURCE = "firecrawl_jobs"
SEED_SOURCES = ("firecrawl_jobs", "parallel_jobs")
#: Raw sources whose seed files record which roles were searched (role_coverage condition (a)).
COVERAGE_SEED_SOURCES = (*SEED_SOURCES, "apify_jobs")
APIFY_SEED_FORMAT = "coursedigi.apify_jobs.v1"
COURSE_KEYS = ["id", "title", "provider", "url", "cost_inr", "cost_note", "total_hours", "languages", "device",
               "credential", "recognition", "prerequisites", "skills", "fields", "free_alternative_id", "why_paid",
               "level", "source", "source_url", "verified", "verified_at", "notes", "description", "fetched_at",
               "raw_hash", "skills_confidence", "skill_confidences"]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s).casefold()).strip()


class CityIndex:
    """Name/alias -> city id from shared/reference/cities.json."""

    def __init__(self, cities: list[dict]):
        self.by_name: dict[str, str] = {}
        for c in cities:
            cid = c.get("id")
            if not cid:
                continue
            names: list[str] = [cid]
            for key in ("name", "aliases"):
                v = c.get(key)
                if isinstance(v, str):
                    names.append(v)
                elif isinstance(v, dict):
                    for x in v.values():
                        names.extend(x if isinstance(x, list) else [x])
                elif isinstance(v, list):
                    names.extend(v)
            for n in names:
                if isinstance(n, str) and n.strip():
                    self.by_name.setdefault(_norm(n), cid)

    @classmethod
    def load(cls, path: str | Path) -> "CityIndex":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(data.get("cities", []) if isinstance(data, dict) else data)

    def city_id(self, name: str | None) -> str | None:
        return self.by_name.get(_norm(name)) if name else None


@dataclass
class DemandSummary:
    postings_counted: int = 0
    skipped_no_role: int = 0
    skipped_no_city: int = 0
    skipped_unmapped_city: dict[str, int] = field(default_factory=dict)
    skipped_outside_window: int = 0
    window_start: str | None = None
    window_end: str | None = None
    skill_rows: int = 0
    role_rows: int = 0
    role_totals: dict[tuple[str, str], int] = field(default_factory=dict)  # (city_id, role_id) -> postings
    daily: dict[tuple[str, str, date], int] = field(default_factory=dict)  # (city_id, role_id, date) -> postings


def export_demand(cfg: AppConfig, db: Database, out_dir: str | Path, cities: CityIndex) -> tuple[Path, Path, DemandSummary]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    s = DemandSummary()
    rows = db.con.execute(
        """
        SELECT p.id, p.city, CAST(COALESCE(p.posted_at, p.first_seen_at, p.fetched_at) AS DATE) AS d, r.role_id
        FROM postings p LEFT JOIN posting_roles r ON r.posting_id = p.id
        WHERE p.id = p.canonical_id
        ORDER BY p.id
        """
    ).fetchall()
    kept: list[tuple[str, str, date, str]] = []
    for pid, city, d, role in rows:
        if role is None:
            s.skipped_no_role += 1
            continue
        if not city:
            s.skipped_no_city += 1
            continue
        cid = cities.city_id(city)
        if cid is None:
            s.skipped_unmapped_city[city] = s.skipped_unmapped_city.get(city, 0) + 1
            continue
        kept.append((pid, cid, d, role))
    if kept:
        end = max(k[2] for k in kept)
        if cfg.demand.window_days is not None:
            start = end - timedelta(days=cfg.demand.window_days)
            before = len(kept)
            kept = [k for k in kept if k[2] >= start]
            s.skipped_outside_window = before - len(kept)
        else:
            start = min(k[2] for k in kept)
        s.window_start, s.window_end = start.isoformat(), end.isoformat()
    s.postings_counted = len(kept)

    skills_by_posting: dict[str, set[str]] = defaultdict(set)
    for pid, sid in db.con.execute("SELECT posting_id, skill_id FROM posting_skills WHERE confidence >= ?",
                                   [cfg.tagging.min_confidence]).fetchall():
        skills_by_posting[pid].add(sid)

    totals: dict[tuple[str, str], int] = defaultdict(int)
    with_skill: dict[tuple[str, str, str], int] = defaultdict(int)
    daily: dict[tuple[str, str, date], int] = defaultdict(int)
    for pid, cid, d, role in kept:
        totals[(cid, role)] += 1
        daily[(cid, role, d)] += 1
        for sid in skills_by_posting.get(pid, ()):
            with_skill[(cid, role, sid)] += 1

    s.role_totals = dict(totals)
    s.daily = dict(daily)
    skill_path, role_path = out / "skill_demand.csv", out / "role_demand.csv"
    with skill_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(SKILL_DEMAND_HEADER)
        for (cid, role, sid), n in sorted(with_skill.items()):
            total = totals[(cid, role)]
            w.writerow([cid, role, sid, n, total, f"{n / total:.4f}", s.window_start, s.window_end])
            s.skill_rows += 1
    with role_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(ROLE_DEMAND_HEADER)
        for (cid, role), total in sorted(totals.items()):
            w.writerow([cid, role, total, s.window_start, s.window_end])
            s.role_rows += 1
    if s.skipped_unmapped_city:
        log.warning("demand_unmapped_cities", extra={"cities": s.skipped_unmapped_city})
    log.info("demand_exported", extra={k: v for k, v in s.__dict__.items() if k not in ("role_totals", "daily")})
    return skill_path, role_path, s


def seed_succeeded(envelope: dict) -> bool:
    """True when a seed tool call really looked at job listings (see module docstring)."""
    resp = envelope.get("response")
    if isinstance(resp, str):
        try:
            resp = json.loads(resp)
        except ValueError:
            return False
    if not isinstance(resp, dict) or resp.get("error"):
        return False
    meta = resp.get("metadata") if isinstance(resp.get("metadata"), dict) else {}
    status = meta.get("statusCode")
    if meta.get("error") or (isinstance(status, int) and status >= 400):
        return False
    if envelope.get("tool") == "parallel_web_search" and isinstance(envelope.get("extracted"), dict):
        # A reviewed Parallel search (collector wrote `extracted`): the call succeeded when it returned a
        # results list, even an empty one or one with 0 usable postings for the role ("searched, found none").
        return isinstance(resp.get("results"), list)
    if envelope.get("tool") == "firecrawl_scrape":
        j = resp.get("json") if isinstance(resp.get("json"), dict) else {}
        return bool(j.get("postings"))
    results = resp.get("results") or resp.get("web") or resp.get("data")
    if isinstance(results, dict):  # firecrawl_search: {"web": [...]} under data
        results = results.get("web") or results.get("results")
    return bool(results)


def apify_seed_succeeded(envelope: dict) -> bool:
    """An Apify actor run 'looked for' its roles when it finished and returned an items list (possibly empty)."""
    return (envelope.get("format") == APIFY_SEED_FORMAT and isinstance(envelope.get("items"), list)
            and not envelope.get("error"))


def _seed_envelopes(db: Database, cities: CityIndex):
    """(city_id, roles searched) for every successful seed file (Firecrawl / Parallel / Apify)."""
    sql = f"SELECT body, city FROM raw_responses WHERE source IN ({', '.join('?' * len(COVERAGE_SEED_SOURCES))})"
    for body, city in db.con.execute(sql, list(COVERAGE_SEED_SOURCES)).fetchall():
        try:
            env = json.loads(body)
        except (TypeError, ValueError):
            continue
        if not isinstance(env, dict):
            continue
        cid = cities.city_id(env.get("city")) or cities.city_id(city)
        if not cid:
            continue
        if env.get("format") == APIFY_SEED_FORMAT:
            if apify_seed_succeeded(env):
                yield cid, [r for r in env.get("roles") or [] if isinstance(r, str) and r]
        elif seed_succeeded(env):
            role = env.get("role_hint")
            yield cid, [role] if isinstance(role, str) and role else []


def seeded_roles(db: Database, cities: CityIndex) -> set[tuple[str, str]]:
    """(city_id, role_id) pairs with at least one successful seed file (condition (a))."""
    return {(cid, role) for cid, roles in _seed_envelopes(db, cities) for role in roles}


def seed_cities(db: Database, cities: CityIndex) -> set[str]:
    return {cid for cid, _ in _seed_envelopes(db, cities)}


def export_role_coverage(db: Database, out_dir: str | Path, cities: CityIndex, role_ids: list[str],
                         demand: DemandSummary) -> tuple[Path, int]:
    """Write role_coverage.csv. `demand` is the summary returned by export_demand (same run)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    seeded = seeded_roles(db, cities)
    data_cities = sorted({c for c, _ in demand.role_totals} | seed_cities(db, cities))
    roles = list(dict.fromkeys(role_ids))
    extra = sorted({r for _, r in demand.role_totals if r not in roles} | {r for _, r in seeded if r not in roles})
    if extra:
        log.warning("role_coverage_unknown_roles", extra={"roles": extra})
    path = out / "role_coverage.csv"
    n = 0
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(ROLE_COVERAGE_HEADER)
        for cid in data_cities:
            for role in roles:
                found = demand.role_totals.get((cid, role), 0)
                sampled = (cid, role) in seeded or found > 0
                w.writerow([cid, role, int(sampled), found, demand.window_start or "", demand.window_end or ""])
                n += 1
    log.info("role_coverage_exported", extra={"path": str(path), "rows": n, "cities": data_cities,
                                              "sampled": sum(1 for _ in seeded)})
    return path, n


def export_portal_counts(db: Database, out_dir: str | Path, cities: CityIndex) -> tuple[Path, int]:
    """Write portal_counts.csv: job-portal "N live X jobs in <city>" counts copied from Parallel search excerpts.

    One row per stored count (city mapped to a cities.json id; unmapped cities are skipped). These are the
    portals' own numbers for their own (differently defined, overlapping, often padded) listing pages. They
    are kept as a FUTURE demand signal only and are NOT used in role_demand.csv / skill_demand.csv.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "portal_counts.csv"
    rows = db.con.execute("SELECT city, role_id, domain, count, text, fetched_at FROM portal_counts "
                          "ORDER BY city, role_id, domain, count DESC, text").fetchall()
    n = 0
    seen: set[tuple] = set()
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(PORTAL_COUNTS_HEADER)
        for city, role, domain, count, text, fetched in rows:
            cid = cities.city_id(city) if city else None
            if not cid:
                continue
            key = (cid, role, domain, count, text)
            if key in seen:  # the same count copied from two searches
                continue
            seen.add(key)
            w.writerow([cid, role or "", domain or "", count, text or "",
                        fetched.strftime("%Y-%m-%dT%H:%M:%SZ") if fetched else ""])
            n += 1
    log.info("portal_counts_exported", extra={"path": str(path), "rows": n})
    return path, n


_IMPORTER_FRAGMENT = re.compile(r"#\d+$")  # "<listing page>#<n>" added by the firecrawl/parallel importers
# Stricter than scrub_pii's mobile pattern (no word-boundary look-behind): used to reject URLs and as the
# final grep over every exported text value.
_MOBILE_ANY = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)")
_EMAIL_ANY = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")


def safe_job_url(url: str | None) -> str | None:
    """A clean http(s) URL for a posting, or None when it must not be shown/linked."""
    if not url or not isinstance(url, str):
        return None
    url = _IMPORTER_FRAGMENT.sub("", url.strip())
    if not url or len(url) > 2048 or any(ch.isspace() or ord(ch) < 32 for ch in url):
        return None
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not host or "." not in host:
        return None
    if "@" in parts.netloc or parts.username or parts.password:
        return None
    if _EMAIL_ANY.search(url) or _MOBILE_ANY.search(url) or "redacted" in url.lower():
        return None
    return urlunsplit((parts.scheme.lower(), parts.netloc, parts.path, parts.query, parts.fragment))


def _clean_text(value: str | None, limit: int = 255) -> tuple[str, bool]:
    """(PII-scrubbed single-line text, had_pii). Text that contained PII is returned empty."""
    if value is None:
        return "", False
    text = re.sub(r"\s+", " ", str(value)).strip()
    if not text:
        return "", False
    scrubbed = scrub_pii(text) or ""
    if scrubbed != text or REDACTED in text or _EMAIL_ANY.search(text) or _MOBILE_ANY.search(text):
        return "", True
    return text[:limit], False


def _as_date(v: Any) -> date | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def export_job_post_counts(out_dir: str | Path, demand: DemandSummary) -> tuple[Path, int]:
    """Write job_post_counts.csv: postings per (city, role, date) - exactly the role_demand.csv population
    (`demand` = export_demand's summary of the same run). Counts only: no titles, employers or links."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "job_post_counts.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(JOB_POST_COUNTS_HEADER)
        for (cid, role, d), n in sorted(demand.daily.items()):
            w.writerow([cid, role, d.isoformat(), n])
    log.info("job_post_counts_exported", extra={"path": str(path), "rows": len(demand.daily)})
    return path, len(demand.daily)


@dataclass
class JobListingsSummary:
    rows: int = 0
    candidates: int = 0
    dropped_source: int = 0
    dropped_url: int = 0
    dropped_title: int = 0
    dropped_pii: int = 0
    dropped_outside_window: int = 0
    dropped_cap: int = 0
    blanked_pii: int = 0


def export_job_listings(cfg: AppConfig, db: Database, out_dir: str | Path, cities: CityIndex,
                        window_start: str | None = None,
                        per_city_role: int = JOB_LISTINGS_PER_CITY_ROLE) -> tuple[Path, JobListingsSummary]:
    """Write job_listings.csv (see module docstring). `window_start` = the demand export's window_start
    (same run); when None it is computed with the same rule as export_demand. Only postings from
    `cfg.exports.listable_sources` are written (job boards never are)."""
    listable = set(cfg.exports.listable_sources)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    s = JobListingsSummary()
    rows = db.con.execute(
        """
        SELECT p.id, p.city, r.role_id, p.title_raw, p.company, p.locality, p.salary_raw, p.experience_raw,
               p.employment_type, p.posted_at, COALESCE(p.first_seen_at, p.fetched_at) AS seen, p.source_url, p.source
        FROM postings p JOIN posting_roles r ON r.posting_id = p.id
        WHERE p.id = p.canonical_id
        ORDER BY p.id
        """
    ).fetchall()
    mapped = []
    for pid, city, role, *rest in rows:
        cid = cities.city_id(city) if city else None
        if cid and role:
            mapped.append((pid, cid, role, *rest))
    start: date | None = _as_date(window_start) if window_start else None
    if start is None and mapped and cfg.demand.window_days is not None:
        end = max(_as_date(m[9]) or _as_date(m[10]) for m in mapped)
        start = end - timedelta(days=cfg.demand.window_days)
    groups: dict[tuple[str, str], list[tuple]] = defaultdict(list)
    for pid, cid, role, title, company, locality, salary, exp, emp, posted, seen, url, source in mapped:
        s.candidates += 1
        if source not in listable:
            s.dropped_source += 1
            continue
        posted_d, seen_d = _as_date(posted), _as_date(seen)
        d = posted_d or seen_d
        if d is None or (start is not None and d < start):
            s.dropped_outside_window += 1
            continue
        link = safe_job_url(url)
        if link is None:
            s.dropped_url += 1
            continue
        title_t, title_pii = _clean_text(title)
        company_t, company_pii = _clean_text(company)
        if title_pii or company_pii:
            s.dropped_pii += 1
            continue
        if not title_t:
            s.dropped_title += 1
            continue
        other = []
        for v in (locality, salary, exp, emp):
            t, had = _clean_text(v, 120)
            s.blanked_pii += int(had)
            other.append(t)
        host = (urlsplit(link).hostname or "").lower().removeprefix("www.")
        row = [pid, cid, role, title_t, company_t, *other,
               posted_d.isoformat() if posted_d else "", seen_d.isoformat() if seen_d else d.isoformat(), link, host, source]
        groups[(cid, role)].append((d, row))
    path = out / "job_listings.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(JOB_LISTINGS_HEADER)
        for key in sorted(groups):
            items = sorted(groups[key], key=lambda x: (-x[0].toordinal(), x[1][0]))
            s.dropped_cap += max(0, len(items) - per_city_role)
            for _, row in items[:per_city_role]:
                w.writerow(row)
                s.rows += 1
    log.info("job_listings_exported", extra={"path": str(path), **s.__dict__})
    return path, s


def course_export_records(cfg: AppConfig, db: Database, only_tagged: bool = True) -> list[dict[str, Any]]:
    min_conf = cfg.tagging.min_confidence
    skills: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for cid, sid, conf in db.con.execute(
            "SELECT course_id, skill_id, confidence FROM course_skills WHERE confidence >= ? "
            "ORDER BY course_id, confidence DESC, skill_id", [min_conf]).fetchall():
        skills[cid].append((sid, conf))
    fields: dict[str, list[str]] = defaultdict(list)
    for cid, fid in db.con.execute("SELECT course_id, field_id FROM course_fields").fetchall():
        fields[cid].append(fid)
    out = []
    for course in db.iter_courses():
        tagged = skills.get(course.id, [])
        if only_tagged and not tagged:
            continue
        rec = course.model_dump(mode="json")
        rec["skills"] = [sid for sid, _ in tagged]
        rec["fields"] = fields.get(course.id, [])
        rec["skills_confidence"] = round(sum(c for _, c in tagged) / len(tagged), 3) if tagged else None
        rec["skill_confidences"] = {sid: c for sid, c in tagged}
        out.append({k: rec.get(k) for k in COURSE_KEYS})
    return out


def export_courses_jsonl(cfg: AppConfig, db: Database, out_dir: str | Path, only_tagged: bool = True) -> tuple[Path, int]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "courses.jsonl"
    records = course_export_records(cfg, db, only_tagged)
    with path.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    log.info("courses_exported", extra={"path": str(path), "courses": len(records), "only_tagged": only_tagged})
    return path, len(records)
