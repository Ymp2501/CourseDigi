"""Command-line interface: `coursedigi-scraper --help`."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

import typer

from .apify_seed import DEFAULT_SEED_DIR as APIFY_SEED_DIR, import_apify_seed_dirs
from .config import AppConfig, load_config
from .contract_exports import (CityIndex, export_courses_jsonl, export_demand, export_job_listings,
                               export_job_post_counts, export_portal_counts, export_role_coverage)
from .courses.pipeline import RAW_TABLE as COURSE_RAW_TABLE, collect_courses, parse_courses
from .courses.registry import COURSE_REGISTRY
from .db import Database
from .dedupe import run_dedupe
from .fetcher import Fetcher
from .firecrawl_seed import DEFAULT_SEED_DIRS, import_seed_dirs
from .logging_setup import setup_logging
from .models import RawResponse, utcnow
from .pipeline import collect as run_collect, parse_all
from .reporting import compute_stats, export as run_export
from .sources import REGISTRY
from .tagging import load_taxonomy, run_tagging

app = typer.Typer(add_completion=False, help="CourseDigi job-posting collection pipeline.", no_args_is_help=True)
courses_app = typer.Typer(add_completion=False, no_args_is_help=True,
                          help="Course catalogue collection: sources | collect | parse | stats | export | import-raw.")
app.add_typer(courses_app, name="courses")


class State:
    config_path: Path = Path("config.yaml")
    db_path: Optional[str] = None


state = State()


@app.callback()
def main(
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Path to config YAML."),
    db: Optional[str] = typer.Option(None, "--db", help="Override db_path from config."),
    log_level: str = typer.Option("INFO", "--log-level", help="DEBUG, INFO, WARNING, ERROR."),
):
    setup_logging(log_level)
    state.config_path, state.db_path = config, db


def _cfg() -> AppConfig:
    return load_config(state.config_path)


def _db(cfg: AppConfig) -> Database:
    return Database(state.db_path or cfg.db_path)


@app.command()
def sources():
    """List known sources and whether they are enabled."""
    cfg = _cfg()
    for name, cls in REGISTRY.items():
        enabled = bool(cfg.sources.get(name) and cfg.sources[name].enabled)
        flag = "ENABLED " if enabled else "disabled"
        note = "  [ToS-restricted: opt-in only]" if cls.tos_restricted else ""
        typer.echo(f"{flag}  {name}{note}")


@app.command()
def collect(
    source: Optional[list[str]] = typer.Option(None, "--source", "-s", help="Only these sources (repeatable)."),
    city: Optional[str] = typer.Option(None, "--city", help="Only this city (query-based sources)."),
    limit: Optional[int] = typer.Option(None, "--limit", help="Max responses stored per source."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print what would be fetched; no network, no writes."),
):
    """Fetch enabled sources and store every raw response (no parsing)."""
    cfg = _cfg()
    unknown = [s for s in source or [] if s not in REGISTRY]
    if unknown:
        raise typer.BadParameter(f"unknown source(s): {unknown}; known: {sorted(REGISTRY)}")
    if city and not cfg.city(city):
        raise typer.BadParameter(f"city {city!r} not in config")
    city_name = cfg.city(city).name if city else None
    db = Database(":memory:") if dry_run else _db(cfg)
    fetcher = Fetcher(cfg.http, dry_run=dry_run)
    try:
        results = run_collect(cfg, db, fetcher, sources=source, city=city_name, limit=limit)
    finally:
        fetcher.close()
        db.close()
    for url in fetcher.planned_urls:
        typer.echo(f"would fetch: {url}")
    for r in results:
        typer.echo(f"{r.source:12s} {r.status:18s} requests={r.requests:<4d} new={r.raw_new:<4d} "
                   f"dup={r.raw_duplicate:<4d} {r.message or ''}")


@app.command()
def parse(
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Only re-parse this source."),
    rebuild: bool = typer.Option(False, "--rebuild", help="Delete existing postings (of --source) first."),
    dedupe: bool = typer.Option(True, "--dedupe/--no-dedupe", help="Run dedupe afterwards (default on)."),
):
    """Build/refresh postings from stored raw responses. Re-runnable and idempotent."""
    cfg = _cfg()
    db = _db(cfg)
    try:
        s = parse_all(cfg, db, source=source, rebuild=rebuild)
        typer.echo(f"raw responses: {s.raw_seen} (unparseable: {s.raw_failed}); postings parsed: {s.postings_parsed}; "
                   f"kept: {s.postings_kept}; dropped: {dict(s.dropped)}")
        if dedupe:
            d = run_dedupe(db, cfg.dedupe.similarity_threshold, cfg.dedupe.shingle_size)
            typer.echo(f"dedupe: {d}")
    finally:
        db.close()


@app.command()
def dedupe(threshold: Optional[float] = typer.Option(None, "--threshold", help="Override similarity threshold.")):
    """Link near-duplicate postings to one canonical posting (sets canonical_id)."""
    cfg = _cfg()
    db = _db(cfg)
    try:
        d = run_dedupe(db, threshold if threshold is not None else cfg.dedupe.similarity_threshold, cfg.dedupe.shingle_size)
        typer.echo(json.dumps(d))
    finally:
        db.close()


@app.command()
def stats(as_json: bool = typer.Option(False, "--json", help="Machine-readable output.")):
    """Counts per source/city/role family, field coverage, duplicate rate, last run status."""
    cfg = _cfg()
    db = _db(cfg)
    try:
        s = compute_stats(db)
    finally:
        db.close()
    if as_json:
        typer.echo(json.dumps(s, default=str, ensure_ascii=False, indent=2))
        return
    typer.echo(f"raw responses: {s['raw_responses']}")
    typer.echo(f"postings: {s['postings_total']} total, {s['postings_canonical']} after dedupe "
               f"(duplicate rate {s['duplicate_rate_pct']}%)")
    for title, key in (("by source (total, canonical)", "by_source"), ("by city", "by_city"),
                       ("by role family", "by_role_family"), ("by language", "by_language")):
        typer.echo(f"\n{title}:")
        for row in s[key]:
            typer.echo("  " + "  ".join(str(x) for x in row))
    typer.echo(f"\nfield coverage (canonical postings): salary parsed {s['pct_salary_parsed']}% "
               f"(salary text present {s['pct_salary_raw']}%), experience {s['pct_experience']}%, "
               f"education {s['pct_education']}%")
    lr = s["last_run"]
    if lr["run_id"]:
        typer.echo(f"\nlast collect run {lr['run_id']}:")
        for src, status, req, new, dup, msg in lr["sources"]:
            typer.echo(f"  {src:12s} {status:18s} requests={req} new={new} dup={dup} {msg or ''}")


@app.command()
def export(
    out_dir: Optional[Path] = typer.Option(None, "--out", help="Output directory for everything "
                                           "(default: export_dir for postings, contract_export_dir for the rest)."),
    contract: bool = typer.Option(True, "--contract/--no-contract",
                                  help="Also write skill_demand.csv, role_demand.csv, role_coverage.csv, portal_counts.csv, job_post_counts.csv, job_listings.csv and courses.jsonl (CONTRACT.md)."),
    courses_all: Optional[bool] = typer.Option(None, "--courses-all/--courses-tagged-only",
                                               help="courses.jsonl: all courses, or only those with >= 1 skill "
                                                    "(default: courses.export_only_tagged)."),
):
    """Write deduplicated postings (CSV + Parquet) and the CONTRACT.md exports."""
    cfg = _cfg()
    db = _db(cfg)
    try:
        csv_path, pq_path, n = run_export(db, out_dir or cfg.export_dir)
        typer.echo(f"wrote {n} postings to {csv_path} and {pq_path}")
        if contract:
            _contract_exports(cfg, db, out_dir or cfg.resolve_path(cfg.contract_export_dir), courses_all)
    finally:
        db.close()


def _contract_exports(cfg: AppConfig, db: Database, out: Path, courses_all: Optional[bool]) -> None:
    if db.count("posting_roles") == 0 and db.count("postings") > 0:
        typer.echo("warning: posting_roles is empty - run `coursedigi-scraper tag` first", err=True)
    cities_path = cfg.resolve_path(cfg.reference_dir) / "cities.json"
    if cities_path.exists():
        skill_path, role_path, d = export_demand(cfg, db, out, CityIndex.load(cities_path))
        typer.echo(f"wrote {d.skill_rows} rows to {skill_path} and {d.role_rows} rows to {role_path} "
                   f"({d.postings_counted} canonical postings, window {d.window_start}..{d.window_end}; skipped: "
                   f"no role {d.skipped_no_role}, no city {d.skipped_no_city}, unmapped city "
                   f"{sum(d.skipped_unmapped_city.values())}, outside window {d.skipped_outside_window})")
        try:
            from .tagging import load_taxonomy

            role_ids = [r.id for r in load_taxonomy(cfg.resolve_path(cfg.taxonomy_dir)).roles]
        except FileNotFoundError as exc:
            typer.echo(f"warning: {exc} - role_coverage.csv lists only roles seen in the data", err=True)
            role_ids = sorted({r for _, r in d.role_totals})
        cov_path, n_cov = export_role_coverage(db, out, CityIndex.load(cities_path), role_ids, d)
        typer.echo(f"wrote {n_cov} rows to {cov_path}")
        pc_path, n_pc = export_portal_counts(db, out, CityIndex.load(cities_path))
        typer.echo(f"wrote {n_pc} rows to {pc_path} (portal counts; not used in demand)")
        jc_path, n_jc = export_job_post_counts(out, d)
        typer.echo(f"wrote {n_jc} rows to {jc_path} (post counts per city/role/day)")
        jl_path, jl = export_job_listings(cfg, db, out, CityIndex.load(cities_path), window_start=d.window_start)
        typer.echo(f"wrote {jl.rows} rows to {jl_path} (only {', '.join(cfg.exports.listable_sources)}; dropped: board source {jl.dropped_source}, bad url {jl.dropped_url}, pii {jl.dropped_pii}, "
                   f"no title {jl.dropped_title}, over cap {jl.dropped_cap}; blanked pii fields {jl.blanked_pii})")
    else:
        typer.echo(f"warning: {cities_path} not found - skill_demand.csv / role_demand.csv not written", err=True)
    only_tagged = cfg.courses.export_only_tagged if courses_all is None else not courses_all
    path, n = export_courses_jsonl(cfg, db, out, only_tagged=only_tagged)
    typer.echo(f"wrote {n} courses to {path} ({'only tagged' if only_tagged else 'all'})")


@app.command()
def tag(taxonomy_dir: Optional[Path] = typer.Option(None, "--taxonomy-dir", help="Override taxonomy_dir.")):
    """Tag postings and courses with skill ids, assign roles to postings. Re-runnable (rebuilds tables)."""
    cfg = _cfg()
    try:
        taxonomy = load_taxonomy(taxonomy_dir or cfg.resolve_path(cfg.taxonomy_dir))
    except FileNotFoundError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1)
    db = _db(cfg)
    try:
        s = run_tagging(cfg, db, taxonomy)
    finally:
        db.close()
    typer.echo(f"postings: {s.postings} ({s.postings_with_skills} with skills, {s.postings_with_role} with a role "
               f"{s.role_methods}); courses: {s.courses} ({s.courses_with_skills} with skills); "
               f"rows: posting_skills={s.posting_skill_rows} course_skills={s.course_skill_rows}")


@app.command("import-raw")
def import_raw(
    source: str = typer.Option(..., "--source", "-s"),
    file: Path = typer.Option(..., "--file", "-f", exists=True, help="Saved response body (JSON/HTML)."),
    url: str = typer.Option(..., "--url", help="URL the body came from (used for ids and company lookup)."),
    city: Optional[str] = typer.Option(None, "--city"),
    query: Optional[str] = typer.Option(None, "--query"),
    content_type: Optional[str] = typer.Option(None, "--content-type"),
):
    """Store a saved response file as a raw response (offline testing / manual downloads)."""
    if source not in REGISTRY:
        raise typer.BadParameter(f"unknown source {source!r}")
    cfg = _cfg()
    body = file.read_text(encoding="utf-8")
    ctype = content_type or ("application/json" if file.suffix == ".json" else "text/html; charset=utf-8")
    raw = RawResponse(source=source, url=url, status=200, content_type=ctype, body=body, city=city, query=query,
                      fetched_at=utcnow(), run_id="import")
    db = _db(cfg)
    try:
        new = db.insert_raw(raw)
    finally:
        db.close()
    typer.echo(f"{'stored' if new else 'already stored'}: {raw.id}")


@app.command("import-firecrawl-seed")
def import_firecrawl_seed(
    directories: Optional[List[str]] = typer.Argument(
        None, help="Seed directories or glob patterns (default: seed/firecrawl_jobs/ AND seed/parallel_jobs/ "
                   "next to the config; a default dir that does not exist is skipped)."),
):
    """Store Firecrawl / web-search job seed files (coursedigi.firecrawl_jobs.v1) as raw responses.

    Parallel web-search files with an `extracted` block become source `parallel_jobs` (real postings);
    their portal counts go to the `portal_counts` table. Idempotent. Then run: parse -> tag -> export.
    """
    cfg = _cfg()
    if directories:
        dirs = [str(d) for d in directories]
    else:
        dirs = [str(cfg.resolve_path(d)) for d in DEFAULT_SEED_DIRS if cfg.resolve_path(d).is_dir()]
        if not dirs:
            typer.echo(f"error: none of the default seed directories exist: {', '.join(DEFAULT_SEED_DIRS)}", err=True)
            raise typer.Exit(1)
    db = _db(cfg)
    try:
        s = import_seed_dirs(cfg, db, dirs)
    except FileNotFoundError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1)
    finally:
        db.close()
    typer.echo(f"seed dirs: {len(s.dirs)}; seed files: {s.files_seen}; stored new: {s.stored_new}; "
               f"already stored: {s.already_stored}; by tool: {s.by_tool}; by source: {s.by_source}; "
               f"portal counts: {s.portal_counts}; malformed: {len(s.malformed)}")
    for name, err in s.malformed:
        typer.echo(f"  skipped {name}: {err}")
    typer.echo("next: coursedigi-scraper parse && coursedigi-scraper tag && coursedigi-scraper export")


@app.command("import-apify-seed")
def import_apify_seed(
    directories: Optional[List[str]] = typer.Argument(
        None, help=f"Seed directories or glob patterns (default: {APIFY_SEED_DIR}/ next to the config)."),
):
    """Store Apify job seed files (coursedigi.apify_jobs.v1: Indeed / Naukri / NCS actor runs) as raw responses.

    `parse` turns their items into postings with source indeed / naukri / ncs. Idempotent.
    Then run: parse -> tag -> export.
    """
    cfg = _cfg()
    dirs = [str(d) for d in directories] if directories else [str(cfg.resolve_path(APIFY_SEED_DIR))]
    db = _db(cfg)
    try:
        s = import_apify_seed_dirs(cfg, db, dirs)
    except FileNotFoundError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1)
    finally:
        db.close()
    typer.echo(f"seed dirs: {len(s.dirs)}; seed files: {s.files_seen}; stored new: {s.stored_new}; "
               f"already stored: {s.already_stored}; items: {s.items}; by board: {s.by_board}; "
               f"by city: {s.by_city}; malformed: {len(s.malformed)}")
    for name, err in s.malformed:
        typer.echo(f"  skipped {name}: {err}")
    typer.echo("next: coursedigi-scraper parse && coursedigi-scraper tag && coursedigi-scraper export")


# ------------------------------------------------------------------ courses ----


@courses_app.command("sources")
def courses_sources():
    """List course adapters, whether each is enabled, and opt-in / fragility notes."""
    cfg = _cfg()
    for name, cls in COURSE_REGISTRY.items():
        sc = cfg.courses.sources.get(name)
        flag = "ENABLED " if sc and sc.enabled else "disabled"
        note = "  [opt-in: ToS-sensitive]" if cls.opt_in else ""
        ready, why = cls(cfg, sc).ready()
        extra = f"  ({why})" if not ready else ""
        typer.echo(f"{flag}  {name:22s}{note}{extra}  - {cls.fragility}")


@courses_app.command("collect")
def courses_collect(
    source: Optional[list[str]] = typer.Option(None, "--source", "-s", help="Only these course sources (repeatable)."),
    limit: Optional[int] = typer.Option(None, "--limit", help="Max responses stored per source."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print what would be fetched; no network, no writes."),
):
    """Fetch enabled course sources and store every raw response (no parsing)."""
    cfg = _cfg()
    unknown = [s for s in source or [] if s not in COURSE_REGISTRY]
    if unknown:
        raise typer.BadParameter(f"unknown course source(s): {unknown}; known: {sorted(COURSE_REGISTRY)}")
    db = Database(":memory:") if dry_run else _db(cfg)
    fetcher = Fetcher(cfg.http, dry_run=dry_run)
    try:
        results = collect_courses(cfg, db, fetcher, sources=source, limit=limit)
    finally:
        fetcher.close()
        db.close()
    for url in fetcher.planned_urls:
        typer.echo(f"would fetch: {url}")
    for r in results:
        typer.echo(f"{r.source:22s} {r.status:18s} requests={r.requests:<4d} new={r.raw_new:<4d} "
                   f"dup={r.raw_duplicate:<4d} {r.message or ''}")


@courses_app.command("parse")
def courses_parse(
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Only re-parse this source."),
    rebuild: bool = typer.Option(False, "--rebuild", help="Delete existing courses (of --source) first."),
):
    """Build/refresh `courses` from stored course_raw_responses. Idempotent."""
    cfg = _cfg()
    db = _db(cfg)
    try:
        s = parse_courses(cfg, db, source=source, rebuild=rebuild)
    finally:
        db.close()
    typer.echo(f"course raw responses: {s.raw_seen} (unparseable: {s.raw_failed}); courses parsed: "
               f"{s.courses_parsed}; distinct: {s.courses_kept}")


@courses_app.command("stats")
def courses_stats():
    """Courses per source and field coverage (cost, hours, languages, level)."""
    cfg = _cfg()
    db = _db(cfg)
    try:
        rows = db.con.execute(
            """SELECT source, COUNT(*),
                      SUM(CASE WHEN cost_inr IS NOT NULL THEN 1 ELSE 0 END),
                      SUM(CASE WHEN total_hours IS NOT NULL THEN 1 ELSE 0 END),
                      SUM(CASE WHEN languages IS NOT NULL THEN 1 ELSE 0 END),
                      SUM(CASE WHEN level IS NOT NULL THEN 1 ELSE 0 END),
                      (SELECT COUNT(DISTINCT cs.course_id) FROM course_skills cs JOIN courses c2 ON c2.id = cs.course_id
                        WHERE c2.source = c.source)
               FROM courses c GROUP BY source ORDER BY source""").fetchall()
        runs = db.con.execute(
            """SELECT source, status, requests, raw_new, message FROM course_source_runs
               WHERE run_id = (SELECT run_id FROM course_source_runs ORDER BY finished_at DESC LIMIT 1)
               ORDER BY source""").fetchall()
        raw_n = db.count(COURSE_RAW_TABLE)
    finally:
        db.close()
    typer.echo(f"course raw responses: {raw_n}")
    typer.echo("source                  courses  cost  hours  langs  level  tagged")
    for src, n, cost, hours, langs, level, tagged in rows:
        typer.echo(f"{src:22s} {n:8d} {cost:5d} {hours:6d} {langs:6d} {level:6d} {tagged:7d}")
    if runs:
        typer.echo("\nlast courses collect run:")
        for src, status, req, new, msg in runs:
            typer.echo(f"  {src:22s} {status:18s} requests={req} new={new} {msg or ''}")


@courses_app.command("export")
def courses_export(
    out_dir: Optional[Path] = typer.Option(None, "--out", help="Output directory (default contract_export_dir)."),
    all_courses: Optional[bool] = typer.Option(None, "--all/--tagged-only",
                                               help="All courses, or only those with >= 1 skill "
                                                    "(default: courses.export_only_tagged)."),
):
    """Write courses.jsonl (CONTRACT.md §3). Run `tag` first so skills/fields are filled."""
    cfg = _cfg()
    db = _db(cfg)
    try:
        only_tagged = cfg.courses.export_only_tagged if all_courses is None else not all_courses
        path, n = export_courses_jsonl(cfg, db, out_dir or cfg.resolve_path(cfg.contract_export_dir), only_tagged=only_tagged)
    finally:
        db.close()
    typer.echo(f"wrote {n} courses to {path} ({'only tagged' if only_tagged else 'all'})")


@courses_app.command("import-raw")
def courses_import_raw(
    source: str = typer.Option(..., "--source", "-s"),
    file: Path = typer.Option(..., "--file", "-f", exists=True, help="Saved response body (JSON/HTML)."),
    url: str = typer.Option(..., "--url", help="URL the body came from."),
    query: Optional[str] = typer.Option(None, "--query", help="Search term it answered."),
    content_type: Optional[str] = typer.Option(None, "--content-type"),
):
    """Store a saved course response file as a raw response (offline work / manual downloads)."""
    if source not in COURSE_REGISTRY:
        raise typer.BadParameter(f"unknown course source {source!r}")
    cfg = _cfg()
    body = file.read_text(encoding="utf-8")
    ctype = content_type or ("application/json" if file.suffix == ".json" else "text/html; charset=utf-8")
    raw = RawResponse(source=source, url=url, status=200, content_type=ctype, body=body, query=query,
                      fetched_at=utcnow(), run_id="import")
    db = _db(cfg)
    try:
        new = db.insert_raw(raw, table=COURSE_RAW_TABLE)
    finally:
        db.close()
    typer.echo(f"{'stored' if new else 'already stored'}: {raw.id}")


if __name__ == "__main__":
    app()
