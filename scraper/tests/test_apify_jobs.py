"""Apify job seed files (source apify_jobs -> postings named indeed / naukri / ncs): import (idempotent, malformed
files skipped), parse (board as source, 30-day window, city filter, in-file duplicates, PII), cross-board dedupe,
role_coverage from the run's `roles`, job listings, CLI. Hand-made fixtures only, no network."""
import csv
import json
import re
import shutil

import pytest
import yaml
from typer.testing import CliRunner

from coursedigi_scraper.apify_seed import apify_seed_to_raw, import_apify_seed_dir, import_apify_seed_dirs
from coursedigi_scraper.cli import app
from coursedigi_scraper.config import SourceConfig
from coursedigi_scraper.contract_exports import (
    CityIndex, apify_seed_succeeded, export_demand, export_job_listings, export_role_coverage, seeded_roles,
)
from coursedigi_scraper.db import Database
from coursedigi_scraper.dedupe import run_dedupe
from coursedigi_scraper.firecrawl_seed import SeedError
from coursedigi_scraper.pipeline import parse_all
from coursedigi_scraper.sources import REGISTRY
from coursedigi_scraper.sources.apify_jobs import ApifyJobsAdapter
from coursedigi_scraper.tagging import load_taxonomy, run_tagging

from .conftest import FIXTURES, REFERENCE_DIR, TAXONOMY_DIR

ASEED = FIXTURES / "apify_jobs"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
MOBILE_RE = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)")


@pytest.fixture
def acfg(tcfg):
    tcfg.sources["apify_jobs"] = SourceConfig(enabled=False, require_role_family=False, max_age_days=30)
    return tcfg


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "apify.duckdb")
    yield d
    d.close()


def load(name):
    return json.loads((ASEED / name).read_text(encoding="utf-8"))


def board_postings(db):
    cur = db.con.execute("SELECT * FROM postings WHERE source IN ('indeed', 'naukri', 'ncs') ORDER BY source, title_raw")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def test_registered_and_import_only(acfg):
    assert REGISTRY["apify_jobs"] is ApifyJobsAdapter and ApifyJobsAdapter.tos_restricted
    a = ApifyJobsAdapter(acfg)
    assert a.plan() == [] and list(a.search("x", "Jaipur")) == []


def test_import_is_idempotent_and_skips_malformed(acfg, db):
    s = import_apify_seed_dir(acfg, db, ASEED)
    assert s.files_seen == 4 and s.stored_new == 3 and len(s.malformed) == 1
    assert "linkedin" in s.malformed[0][1]
    assert s.by_board == {"naukri": 1, "indeed": 1, "ncs": 1} and s.items == 9
    s2 = import_apify_seed_dirs(acfg, db, [ASEED])
    assert s2.stored_new == 0 and s2.already_stored == 3
    raws = db.con.execute("SELECT source, url, city FROM raw_responses ORDER BY url").fetchall()
    assert [r[0] for r in raws] == ["apify_jobs"] * 3
    assert ("apify_jobs", "seed://apify/naukri/testNaukriRun01", "Lucknow") in raws
    with pytest.raises(SeedError):
        apify_seed_to_raw(acfg, {"format": "coursedigi.apify_jobs.v1", "source": "naukri", "city": "jaipur"})


def test_parse_board_source_window_city_and_duplicates(acfg, db):
    import_apify_seed_dir(acfg, db, ASEED)
    s = parse_all(acfg, db)
    ps = board_postings(db)
    by_src = {}
    for p in ps:
        by_src.setdefault(p["source"], []).append(p)
    # naukri: duplicate item collapses, 2026-07-01 item is older than 30 days -> dropped, "(outside Lucknow)" dropped
    assert sorted(p["title_raw"] for p in by_src["naukri"]) == ["Back Office Executive call [redacted]", "Data Entry Operator"]
    assert s.dropped["not_target_city"] >= 1
    deo = next(p for p in by_src["naukri"] if p["title_raw"] == "Data Entry Operator")
    assert deo["city"] == "Lucknow" and deo["experience_min"] == 0 and deo["experience_max"] == 1
    assert deo["posted_at"].date().isoformat() == "2026-09-22"
    assert deo["source_url"].startswith("https://www.naukri.com/job-listings-")
    assert deo["description_text"] is None
    # indeed: both kept (company with an e-mail is scrubbed), salary parsed
    assert len(by_src["indeed"]) == 2
    aa = next(p for p in by_src["indeed"] if p["company"] == "Pink City Traders")
    assert aa["city"] == "Jaipur" and aa["salary_min"] == 15000 and aa["salary_period"] == "month"
    # ncs: official postings keep the NCS link
    assert {p["source_url"] for p in by_src["ncs"]} == {"https://ncs.gov.in/job-listing/applying/3000001",
                                                        "https://ncs.gov.in/job-listing/applying/3000002"}
    # posting ids are per board, so re-parsing is idempotent
    parse_all(acfg, db)
    assert len(board_postings(db)) == len(ps)


def test_no_pii_in_postings_or_raws(acfg, db):
    import_apify_seed_dir(acfg, db, ASEED)
    parse_all(acfg, db)
    for p in board_postings(db):
        blob = " ".join(str(v) for k, v in p.items() if k not in ("source_url",) and v is not None)
        assert not EMAIL_RE.search(blob) and not MOBILE_RE.search(blob), p
    for (body,) in db.con.execute("SELECT body FROM raw_responses").fetchall():
        assert not EMAIL_RE.search(body) and not MOBILE_RE.search(body)


def test_cross_board_duplicate_is_linked_by_dedupe(acfg, db):
    import_apify_seed_dir(acfg, db, ASEED)
    parse_all(acfg, db)
    run_dedupe(db)
    rows = db.con.execute("SELECT source, id, canonical_id FROM postings WHERE title_raw = 'Data Entry Operator' "
                          "AND company = 'Example Logistics' ORDER BY source").fetchall()
    assert [r[0] for r in rows] == ["naukri", "ncs"]
    assert rows[0][2] == rows[1][2]  # same canonical


def test_rebuild_by_raw_source_removes_board_postings(acfg, db):
    import_apify_seed_dir(acfg, db, ASEED)
    parse_all(acfg, db)
    assert board_postings(db)
    acfg.sources["apify_jobs"] = SourceConfig(enabled=False, require_role_family=False, max_age_days=0)
    parse_all(acfg, db, source="apify_jobs")  # upsert only: the old postings stay
    assert board_postings(db)
    parse_all(acfg, db, source="apify_jobs", rebuild=True)  # every item is now "too old" -> nothing left
    assert board_postings(db) == []


def test_role_coverage_from_run_roles(acfg, db, tmp_path):
    assert apify_seed_succeeded(load("0003_ncs_lucknow_broad.json"))
    bad = load("0002_indeed_jaipur_accounts_assistant.json")
    bad["error"] = "run failed"
    assert not apify_seed_succeeded(bad)
    import_apify_seed_dir(acfg, db, ASEED)
    cities = CityIndex.load(REFERENCE_DIR / "cities.json")
    assert seeded_roles(db, cities) == {("lucknow", "data_entry_operator"), ("lucknow", "back_office_executive"),
                                        ("jaipur", "accounts_assistant"), ("jaipur", "cashier_billing")}
    parse_all(acfg, db)
    run_tagging(acfg, db, load_taxonomy(TAXONOMY_DIR))
    _, _, d = export_demand(acfg, db, tmp_path, cities)
    role_ids = [r.id for r in load_taxonomy(TAXONOMY_DIR).roles]
    path, _ = export_role_coverage(db, tmp_path, cities, role_ids, d)
    got = {(r["city_id"], r["role_id"]): r["sampled"] for r in csv.DictReader(path.open(encoding="utf-8"))}
    assert got[("lucknow", "data_entry_operator")] == "1"
    assert got[("jaipur", "accounts_assistant")] == "1"
    assert got[("jaipur", "qa_tester")] == "0"


def test_job_listings_take_board_sources_only_when_listable(acfg, db, tmp_path):
    import_apify_seed_dir(acfg, db, ASEED)
    parse_all(acfg, db)
    run_dedupe(db)
    run_tagging(acfg, db, load_taxonomy(TAXONOMY_DIR))
    cities = CityIndex.load(REFERENCE_DIR / "cities.json")
    path, _ = export_job_listings(acfg, db, tmp_path, cities)  # default: ncs listable, boards not
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert rows and {r["source"] for r in rows} == {"ncs"}
    acfg.exports.listable_sources = ["ncs", "indeed", "naukri"]
    path, _ = export_job_listings(acfg, db, tmp_path, cities)
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert "indeed" in {r["source"] for r in rows}
    assert all(r["url"].startswith("https://") for r in rows)
    assert {r["source_domain"] for r in rows} <= {"ncs.gov.in", "in.indeed.com", "naukri.com"}


def test_cli_import_apify_seed(acfg, tmp_path):
    data = acfg.model_dump(mode="json")
    data.update(db_path=str(tmp_path / "cli.duckdb"), export_dir=str(tmp_path / "data_exports"),
                contract_export_dir="exports", config_dir=str(tmp_path))
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    shutil.copytree(ASEED, tmp_path / "seed" / "apify_jobs", ignore=shutil.ignore_patterns("bad"))
    runner = CliRunner()

    def run(*args):
        res = runner.invoke(app, ["--config", str(cfg_path), "--log-level", "ERROR", *args])
        assert res.exit_code == 0, res.output
        return res.output

    out = run("import-apify-seed")
    assert "seed files: 3" in out and "stored new: 3" in out and "malformed: 0" in out
    assert "stored new: 0" in run("import-apify-seed", str(tmp_path / "seed" / "apify_*"))
    run("parse")
    run("tag")
    run("export")
    cov = {(r["city_id"], r["role_id"]): r["sampled"]
           for r in csv.DictReader((tmp_path / "exports" / "role_coverage.csv").open(encoding="utf-8"))}
    assert cov[("jaipur", "accounts_assistant")] == "1"
