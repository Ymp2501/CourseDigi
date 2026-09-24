"""Parallel web-search seed files with an `extracted` block (source parallel_jobs): import (multi-dir / glob,
idempotent), postings from extracted cards (dedupe, location filter), role_coverage rule, portal_counts
table + CSV, PII scan. Hand-made fixtures only, no network."""
import csv
import json
import re
import shutil

import pytest
import yaml
from typer.testing import CliRunner

from coursedigi_scraper.cli import app
from coursedigi_scraper.contract_exports import (
    CityIndex, export_demand, export_portal_counts, export_role_coverage, seed_succeeded, seeded_roles,
)
from coursedigi_scraper.db import Database
from coursedigi_scraper.firecrawl_seed import (
    import_seed_dir, import_seed_dirs, resolve_seed_dirs, seed_source, seed_to_raw,
)
from coursedigi_scraper.pipeline import parse_all
from coursedigi_scraper.sources import REGISTRY
from coursedigi_scraper.sources.parallel_jobs import ParallelJobsAdapter
from coursedigi_scraper.tagging import load_taxonomy

from .conftest import FIXTURES, REFERENCE_DIR, TAXONOMY_DIR

PSEED = FIXTURES / "parallel_jobs"
FSEED = FIXTURES / "firecrawl_jobs"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
MOBILE_RE = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)")


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "pj.duckdb")
    yield d
    d.close()


def load(name):
    return json.loads((PSEED / name).read_text(encoding="utf-8"))


def pj_postings(db):
    cur = db.con.execute("SELECT * FROM postings WHERE source = 'parallel_jobs' ORDER BY title_raw, company")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def test_registered_and_import_only(tcfg):
    assert REGISTRY["parallel_jobs"] is ParallelJobsAdapter and ParallelJobsAdapter.tos_restricted
    a = ParallelJobsAdapter(tcfg)
    assert a.plan() == [] and list(a.search("x", "Jaipur")) == []


def test_source_routing():
    assert seed_source(load("lucknow_data_entry.json")) == "parallel_jobs"
    old = load("lucknow_data_entry.json")
    del old["extracted"]
    assert seed_source(old) == "firecrawl_jobs"  # no extracted block -> old weak-hit behaviour
    fc = json.loads((FSEED / "search_lucknow.json").read_text(encoding="utf-8"))
    assert seed_source(fc) == "firecrawl_jobs"


def test_import_is_idempotent_and_stores_portal_counts(tcfg, db):
    s = import_seed_dir(tcfg, db, PSEED)
    assert s.files_seen == 3 and s.stored_new == 3 and not s.malformed
    assert s.by_source == {"parallel_jobs": 3}
    assert s.portal_counts == 2  # the entry with count "many" is ignored
    s2 = import_seed_dir(tcfg, db, PSEED)
    assert s2.stored_new == 0 and s2.already_stored == 3
    assert db.count("portal_counts") == 2  # replaced, not duplicated
    rows = db.con.execute("SELECT city, role_id, domain, count FROM portal_counts ORDER BY count").fetchall()
    assert rows == [("lucknow", "data_entry_operator", "myworkapp.in", 52),
                    ("lucknow", "data_entry_operator", "apna.co", 120)]


def test_multi_dir_and_glob(tcfg, db, tmp_path):
    root = tmp_path / "seed"
    shutil.copytree(FSEED, root / "firecrawl_jobs")
    shutil.copytree(PSEED, root / "parallel_jobs")
    assert [p.name for p in resolve_seed_dirs([str(root / "*_jobs")])] == ["firecrawl_jobs", "parallel_jobs"]
    s = import_seed_dirs(tcfg, db, [str(root / "*_jobs")])
    assert len(s.dirs) == 2 and s.files_seen == 7 and s.stored_new == 5 and len(s.malformed) == 2
    assert s.by_source == {"firecrawl_jobs": 2, "parallel_jobs": 3}
    with pytest.raises(FileNotFoundError):
        resolve_seed_dirs([str(root / "nothing_*")])
    with pytest.raises(FileNotFoundError):
        resolve_seed_dirs([str(root / "missing")])


def test_extracted_postings_dedupe_and_location(tcfg, db):
    import_seed_dir(tcfg, db, PSEED)
    s = parse_all(tcfg, db)
    ps = pj_postings(db)
    # 5 cards: 1 Noida card dropped (not a target city), 1 apna repeat collapsed -> 3 postings
    assert [(p["title_raw"], p["company"]) for p in ps] == [
        ("Back Office Executive", "Om Traders"), ("Data Entry Operator", "Kapoor Traders"),
        ("Data Entry Operator", "Sai Services")]
    assert s.dropped.get("not_target_city", 0) >= 1
    assert {p["city"] for p in ps} == {"Lucknow"}
    sai = ps[2]
    assert sai["source_url"] == "https://myworkapp.in/data-entry-jobs-in-lucknow#0"
    assert sai["source_job_id"].startswith("myworkapp.in:h:")
    assert sai["salary_min"] == 10000 and sai["salary_max"] == 12000
    assert (sai["experience_min"], sai["experience_max"]) == (0, 1)
    assert json.loads(sai["skills_listed"]) == ["MS Excel", "Typing"]
    assert sai["locality"] == "Gomti Nagar"
    # the same card in a second file (another search hitting the same page) is the same posting
    env = load("lucknow_data_entry.json")
    env["fetched_at"] = "2026-09-24T10:00:00Z"
    env["query"] = "another query"
    db.insert_raw(seed_to_raw(tcfg, env, "copy.json"))
    parse_all(tcfg, db)
    assert len(pj_postings(db)) == 3


def test_no_pii_in_postings_raws_or_exports(tcfg, db, tmp_path):
    import_seed_dir(tcfg, db, PSEED)
    parse_all(tcfg, db)
    for p in pj_postings(db):
        text = " ".join(str(v) for v in p.values() if v is not None)
        assert not EMAIL_RE.search(text) and not MOBILE_RE.search(text), text
    for (body,) in db.con.execute("SELECT body FROM raw_responses").fetchall():
        assert not EMAIL_RE.search(body) and not MOBILE_RE.search(body)
    path, _ = export_portal_counts(db, tmp_path, CityIndex.load(REFERENCE_DIR / "cities.json"))
    text = path.read_text(encoding="utf-8")
    assert not EMAIL_RE.search(text) and not MOBILE_RE.search(text)


def test_coverage_rule_counts_successful_calls_even_with_zero_postings(tcfg, db, tmp_path):
    assert seed_succeeded(load("jaipur_qa_none.json"))           # results list, 0 postings -> searched
    assert not seed_succeeded(load("lucknow_rate_limited.json"))  # error -> not searched
    empty = load("jaipur_qa_none.json")
    empty["response"]["results"] = []
    assert seed_succeeded(empty)  # the call succeeded and found nothing
    import_seed_dir(tcfg, db, PSEED)
    cities = CityIndex.load(REFERENCE_DIR / "cities.json")
    assert seeded_roles(db, cities) == {("jaipur", "qa_tester"), ("lucknow", "data_entry_operator")}
    parse_all(tcfg, db)
    _, _, d = export_demand(tcfg, db, tmp_path, cities)
    role_ids = [r.id for r in load_taxonomy(TAXONOMY_DIR).roles]
    path, _ = export_role_coverage(db, tmp_path, cities, role_ids, d)
    got = {(r["city_id"], r["role_id"]): r["sampled"] for r in csv.DictReader(path.open(encoding="utf-8"))}
    assert got[("jaipur", "qa_tester")] == "1"
    assert got[("lucknow", "data_entry_operator")] == "1"
    assert got[("lucknow", "accounts_assistant")] == "0"  # rate-limited call does not count


def test_portal_counts_csv(tcfg, db, tmp_path):
    import_seed_dir(tcfg, db, PSEED)
    path, n = export_portal_counts(db, tmp_path, CityIndex.load(REFERENCE_DIR / "cities.json"))
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert n == 2 and list(rows[0]) == ["city_id", "role_id", "domain", "count", "text", "fetched_at"]
    assert rows[0] == {"city_id": "lucknow", "role_id": "data_entry_operator", "domain": "apna.co", "count": "120",
                       "text": "Data Entry Jobs In Lucknow - 120 Verified Vacancies",
                       "fetched_at": "2026-09-23T10:00:00Z"}


def test_portal_counts_not_in_demand(tcfg, db, tmp_path):
    import_seed_dir(tcfg, db, PSEED)
    parse_all(tcfg, db)
    _, role_path, _ = export_demand(tcfg, db, tmp_path, CityIndex.load(REFERENCE_DIR / "cities.json"))
    totals = [int(r["postings_total"]) for r in csv.DictReader(role_path.open(encoding="utf-8"))]
    assert all(t <= 3 for t in totals)  # never 52 / 120


def test_cli_default_imports_both_dirs(tcfg, tmp_path):
    data = tcfg.model_dump(mode="json")
    data.update(db_path=str(tmp_path / "cli.duckdb"), export_dir=str(tmp_path / "data_exports"),
                contract_export_dir="exports", config_dir=str(tmp_path))
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    shutil.copytree(FSEED, tmp_path / "seed" / "firecrawl_jobs")
    shutil.copytree(PSEED, tmp_path / "seed" / "parallel_jobs")
    runner = CliRunner()

    def run(*args):
        res = runner.invoke(app, ["--config", str(cfg_path), "--log-level", "ERROR", *args])
        assert res.exit_code == 0, res.output
        return res.output

    out = run("import-firecrawl-seed")
    assert "seed dirs: 2" in out and "stored new: 5" in out and "portal counts: 2" in out
    assert "stored new: 0" in run("import-firecrawl-seed", str(tmp_path / "seed" / "*_jobs"))
    run("parse")
    run("tag")
    out = run("export")
    assert "portal_counts.csv" in out
    rows = list(csv.DictReader((tmp_path / "exports" / "portal_counts.csv").open(encoding="utf-8")))
    assert len(rows) == 2
    cov = {(r["city_id"], r["role_id"]): r["sampled"]
           for r in csv.DictReader((tmp_path / "exports" / "role_coverage.csv").open(encoding="utf-8"))}
    assert cov[("jaipur", "qa_tester")] == "1"
