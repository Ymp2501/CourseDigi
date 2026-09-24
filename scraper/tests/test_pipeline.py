"""End-to-end pipeline tests against a temporary DuckDB and a mocked network."""
import csv

import duckdb
import httpx
import pytest

from coursedigi_scraper.config import SourceConfig
from coursedigi_scraper.db import Database
from coursedigi_scraper.dedupe import run_dedupe
from coursedigi_scraper.fetcher import Fetcher
from coursedigi_scraper.pipeline import collect, parse_all
from coursedigi_scraper.reporting import compute_stats, export

from .conftest import ASHBY_URL, GREENHOUSE_URL, LEVER_URL, SCHEMA_URL, fixture_text, make_raw

ROUTES = {
    GREENHOUSE_URL: ("greenhouse_board.json", "application/json"),
    LEVER_URL: ("lever_postings.json", "application/json"),
    ASHBY_URL: ("ashby_board.json", "application/json"),
    SCHEMA_URL: ("schema_org_page.html", "text/html"),
}


def handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if request.url.path == "/robots.txt":
        if request.url.host == "api.lever.co":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        return httpx.Response(404)
    if url in ROUTES:
        name, ctype = ROUTES[url]
        return httpx.Response(200, text=fixture_text(name), headers={"content-type": ctype})
    if request.url.host == "www.ncs.gov.in":
        return httpx.Response(403, text="<html>Access Denied</html>", headers={"content-type": "text/html"})
    return httpx.Response(404)


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "test.duckdb")
    yield d
    d.close()


def make_fetcher(cfg):
    return Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)


def test_collect_stores_raw_and_moves_on_after_blocks(cfg, db):
    results = {r.source: r for r in collect(cfg, db, make_fetcher(cfg))}
    assert results["greenhouse"].status == "ok" and results["greenhouse"].raw_new == 1
    assert results["ashby"].raw_new == 1 and results["schema_org"].raw_new == 1
    assert results["lever"].status == "robots_disallowed" and results["lever"].raw_new == 0
    assert results["ncs"].status == "blocked"  # 403 on first request -> source abandoned
    assert results["ncs"].requests == 1
    assert results["naukri"].status == "disabled" and "ToS" in results["naukri"].message
    # The blocked response itself is still stored (raw-first).
    assert db.con.execute("SELECT COUNT(*) FROM raw_responses WHERE source='ncs' AND status=403").fetchone()[0] == 1
    runs = db.con.execute("SELECT COUNT(*) FROM source_runs").fetchone()[0]
    assert runs == len(cfg.sources)

    # Second run: identical bodies are not stored again.
    again = {r.source: r for r in collect(cfg, db, make_fetcher(cfg), sources=["greenhouse", "ashby"])}
    assert again["greenhouse"].raw_new == 0 and again["greenhouse"].raw_duplicate == 1


def test_one_bad_board_does_not_hide_the_others(cfg, db):
    cfg.sources["greenhouse"] = SourceConfig(enabled=True, boards=[{"token": "doesnotexist"}, {"token": "examplecorp"}])
    res = collect(cfg, db, make_fetcher(cfg), sources=["greenhouse"])[0]
    assert res.status == "ok" and res.requests == 2 and res.raw_new == 2
    queries = {q for (q,) in db.con.execute("SELECT query FROM raw_responses").fetchall()}
    assert queries == {"doesnotexist", "examplecorp"}


def test_collect_disabled_source_cannot_be_forced_from_cli(cfg, db):
    res = collect(cfg, db, make_fetcher(cfg), sources=["indeed"])
    assert res[0].status == "disabled" and db.count("raw_responses") == 0


def test_collect_limit_and_city_filter(cfg, db):
    calls = []

    def h(req):
        calls.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text=f"<html>{req.url}</html>", headers={"content-type": "text/html"})

    cfg.sources["ncs"] = SourceConfig(enabled=True, search_url="https://www.ncs.gov.in/s?k={query}&l={city}")
    f = Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(h)), sleep=lambda s: None)
    res = collect(cfg, db, f, sources=["ncs"], city="Lucknow", limit=2)
    assert res[0].raw_new == 2 and "limit" in res[0].message
    assert all("l=Lucknow" in c for c in calls if "robots" not in c)


def test_adapter_crash_does_not_stop_run(cfg, db, monkeypatch):
    from coursedigi_scraper.sources.greenhouse import GreenhouseAdapter

    def boom(self, q, c):
        raise ValueError("adapter bug")
        yield  # pragma: no cover

    monkeypatch.setattr(GreenhouseAdapter, "search", boom)
    res = {r.source: r for r in collect(cfg, db, make_fetcher(cfg), sources=["greenhouse", "ashby"])}
    assert res["greenhouse"].status == "failed" and res["ashby"].raw_new == 1


def _load_all_fixtures(db):
    raws = [
        make_raw("greenhouse", "greenhouse_board.json", GREENHOUSE_URL),
        make_raw("lever", "lever_postings.json", LEVER_URL),
        make_raw("ashby", "ashby_board.json", ASHBY_URL),
        make_raw("ncs", "ncs_search.html", "https://www.ncs.gov.in/s?k=data+entry&l=Jaipur", city="Jaipur"),
        make_raw("schema_org", "schema_org_page.html", SCHEMA_URL),
        make_raw("naukri", "naukri_search.json", "https://www.naukri.com/jobapi/v3/search?k=data", city="Lucknow"),
        make_raw("indeed", "indeed_search.html", "https://in.indeed.com/jobs?q=cc&l=Jaipur", city="Jaipur"),
        make_raw("shine", "shine_search.html", "https://www.shine.com/job-search/data-entry-jobs-in-lucknow"),
        make_raw("apna", "apna_search.html", "https://apna.co/jobs/jobs-in-lucknow"),
        # A corrupt stored body must not break parsing of the others.
        make_raw("lever", "ncs_search.html", "https://api.lever.co/v0/postings/broken?mode=json"),
    ]
    for r in raws:
        db.insert_raw(r)
    return raws


def _snapshot(db):
    return db.con.execute("SELECT * EXCLUDE (canonical_id) FROM postings ORDER BY id").fetchall()


def test_parse_is_rerunnable_and_idempotent(cfg, db):
    _load_all_fixtures(db)
    s1 = parse_all(cfg, db)
    assert s1.raw_failed == 1  # the corrupt lever body
    assert s1.dropped["not_target_city"] >= 2 and s1.dropped["too_experienced"] >= 2
    first = _snapshot(db)
    assert len(first) == s1.postings_kept > 15

    s2 = parse_all(cfg, db)
    assert _snapshot(db) == first and s2.postings_kept == s1.postings_kept
    parse_all(cfg, db, rebuild=True)
    assert _snapshot(db) == first

    # Re-inserting the same raw is a no-op.
    assert db.insert_raw(make_raw("greenhouse", "greenhouse_board.json", GREENHOUSE_URL)) is False

    # Nothing out of scope is stored.
    bad = db.con.execute("SELECT COUNT(*) FROM postings WHERE experience_min > 2 OR role_family_guess IS NULL "
                         "OR (city IS NULL AND NOT remote_flag)").fetchone()[0]
    assert bad == 0
    # Devanagari survives the round trip through DuckDB.
    hindi = db.con.execute("SELECT description_text FROM postings WHERE title_raw = 'डाटा एंट्री ऑपरेटर'").fetchone()[0]
    assert "बैंक की शाखा" in hindi


def test_refetch_keeps_first_seen(cfg, db):
    from datetime import datetime
    db.insert_raw(make_raw("ashby", "ashby_board.json", ASHBY_URL, fetched_at=datetime(2026, 9, 1)))
    changed = make_raw("ashby", "ashby_board.json", ASHBY_URL, fetched_at=datetime(2026, 9, 20))
    changed.body = changed.body.replace("Resolve customer queries", "Resolve customer questions")
    changed.content_hash = changed.id = ""
    changed.model_post_init(None)
    db.insert_raw(changed)
    parse_all(cfg, db)
    row = db.con.execute("SELECT first_seen_at, fetched_at, description_text FROM postings "
                         "WHERE title_raw = 'Customer Support Specialist'").fetchone()
    assert row[0] == datetime(2026, 9, 1) and row[1] == datetime(2026, 9, 20) and "questions" in row[2]


def test_dedupe_stats_and_export(cfg, db, tmp_path):
    _load_all_fixtures(db)
    parse_all(cfg, db)
    summary = run_dedupe(db, cfg.dedupe.similarity_threshold)
    # Naukri + Shine carry the same "Data Entry Operator / Shree Ram Enterprises / Lucknow" ad.
    assert summary["duplicates"] == 1
    ids = db.con.execute("SELECT source, canonical_id FROM postings WHERE title_raw = 'Data Entry Operator' "
                         "AND city = 'Lucknow' AND source IN ('naukri', 'shine') ORDER BY source").fetchall()
    assert ids[0][1] == ids[1][1]
    assert run_dedupe(db, cfg.dedupe.similarity_threshold) == summary  # idempotent

    stats = compute_stats(db)
    assert stats["postings_total"] == stats["postings_canonical"] + 1
    assert 0 < stats["duplicate_rate_pct"] < 10
    assert {c for c, _ in stats["by_city"]} >= {"Jaipur", "Lucknow"}
    assert {f for f, _ in stats["by_role_family"]} == {"it_support", "qa_manual", "data_entry", "customer_support"}
    assert stats["pct_salary_parsed"] > 0 and stats["pct_experience"] > 0 and stats["pct_education"] > 0

    csv_path, pq_path, n = export(db, tmp_path / "out")
    assert n == stats["postings_canonical"]
    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == n
    assert any(r["duplicate_count"] == "1" and r["seen_on_sources"] == "naukri,shine" for r in rows)
    assert any("डाटा एंट्री" in r["title_raw"] for r in rows)
    assert duckdb.sql(f"SELECT COUNT(*) FROM '{pq_path}'").fetchone()[0] == n
