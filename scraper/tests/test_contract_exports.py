"""CONTRACT.md exports: skill_demand.csv / role_demand.csv numbers, courses.jsonl shape,
and an offline end-to-end CLI run (import fixtures -> parse -> courses parse -> tag -> export)."""
import csv
import json
import re
from datetime import datetime

import pytest
import yaml
from typer.testing import CliRunner

from coursedigi_scraper.cli import app
from coursedigi_scraper.contract_exports import (COURSE_KEYS, CityIndex, course_export_records, export_demand,
                                                 export_role_coverage, seed_succeeded)
from coursedigi_scraper.firecrawl_seed import seed_to_raw
from coursedigi_scraper.courses.pipeline import RAW_TABLE, parse_courses
from coursedigi_scraper.db import Database
from coursedigi_scraper.models import JobPosting
from coursedigi_scraper.tagging import load_taxonomy, run_tagging

from .conftest import (ASHBY_URL, COURSE_FIXTURES, FIXTURES, GREENHOUSE_URL, LEVER_URL, REFERENCE_DIR, SCHEMA_URL,
                       TAXONOMY_DIR, make_course_raw)

T0 = datetime(2026, 9, 24, 6, 0, 0)


def posting(pid, title, desc, city, posted=None, canonical=None, first_seen=T0):
    return JobPosting(id=pid, canonical_id=canonical or pid, source="test", fetched_at=T0, first_seen_at=first_seen,
                      posted_at=posted, title_raw=title, description_text=desc, city=city, raw_id="r", raw_hash="h")


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "x.duckdb")
    yield d
    d.close()


@pytest.fixture
def demand_db(tcfg, db):
    db.upsert_postings([
        posting("p1", "Data Entry Operator", "MS Excel and typing required.", "Jaipur", posted=datetime(2026, 8, 1)),
        posting("p2", "Data Entry Executive", "Typing speed 30 wpm.", "Jaipur", posted=datetime(2026, 9, 20)),
        posting("p3", "Data Entry Operator", "MS Excel and typing required.", "Jaipur", canonical="p1"),  # duplicate
        posting("p4", "Telecaller", "Customer service and spoken English.", "Lucknow"),
        posting("p5", "Data Entry (Remote)", "Excel", None),                   # no city
        posting("p6", "Office Boy", "Tea and files.", "Jaipur"),               # no role
        posting("p7", "Data entry operator", "typing", "Kanpur"),              # city not in cities.json
    ])
    run_tagging(tcfg, db, load_taxonomy(TAXONOMY_DIR))
    return db


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_city_index_names_hindi_and_aliases():
    idx = CityIndex.load(REFERENCE_DIR / "cities.json")
    assert idx.city_id("Jaipur") == idx.city_id("जयपुर") == idx.city_id("jaypur") == "jaipur"
    assert idx.city_id("Allahabad") == idx.city_id("इलाहाबाद") == "prayagraj"
    assert idx.city_id("  LUCKNOW ") == "lucknow"
    assert idx.city_id("Kanpur") is None and idx.city_id(None) is None
    assert CityIndex([{"id": "x", "name": "Xtown"}]).city_id("xtown") == "x"  # plain-string names too


def test_demand_numbers(tcfg, demand_db, tmp_path):
    skill_path, role_path, s = export_demand(tcfg, demand_db, tmp_path, CityIndex.load(REFERENCE_DIR / "cities.json"))
    rows = read_csv(skill_path)
    got = {(r["city_id"], r["role_id"], r["skill_id"]): (int(r["postings_with_skill"]), int(r["postings_total"]), r["share"])
           for r in rows}
    assert got == {
        ("jaipur", "data_entry_operator", "excel_basic"): (1, 2, "0.5000"),
        ("jaipur", "data_entry_operator", "typing"): (2, 2, "1.0000"),
        ("lucknow", "customer_support_executive", "customer_service"): (1, 1, "1.0000"),
        ("lucknow", "customer_support_executive", "english_communication"): (1, 1, "1.0000"),
    }
    assert {(r["window_start"], r["window_end"]) for r in rows} == {("2026-08-01", "2026-09-24")}
    roles = read_csv(role_path)
    assert [(r["city_id"], r["role_id"], r["postings_total"]) for r in roles] == [
        ("jaipur", "data_entry_operator", "2"), ("lucknow", "customer_support_executive", "1")]
    assert list(roles[0]) == ["city_id", "role_id", "postings_total", "window_start", "window_end"]
    assert list(rows[0]) == ["city_id", "role_id", "skill_id", "postings_with_skill", "postings_total", "share",
                             "window_start", "window_end"]
    assert (s.postings_counted, s.skipped_no_role, s.skipped_no_city, s.skipped_unmapped_city) == (3, 1, 1, {"Kanpur": 1})


def test_demand_window_days(tcfg, demand_db, tmp_path):
    tcfg.demand.window_days = 30
    skill_path, role_path, s = export_demand(tcfg, demand_db, tmp_path, CityIndex.load(REFERENCE_DIR / "cities.json"))
    assert s.skipped_outside_window == 1 and s.window_start == "2026-08-25"
    rows = {(r["city_id"], r["skill_id"]): r for r in read_csv(skill_path)}
    assert ("jaipur", "excel_basic") not in rows
    assert rows[("jaipur", "typing")]["postings_total"] == "1"


def test_tag_is_rerunnable(tcfg, demand_db):
    before = demand_db.con.execute("SELECT * FROM posting_skills ORDER BY ALL").fetchall()
    run_tagging(tcfg, demand_db, load_taxonomy(TAXONOMY_DIR))
    assert demand_db.con.execute("SELECT * FROM posting_skills ORDER BY ALL").fetchall() == before
    methods = dict(demand_db.con.execute("SELECT posting_id, method FROM posting_roles").fetchall())
    assert methods["p4"] == "title" and "p6" not in methods


# -------------------------------------------------------------- courses.jsonl ----

SNAKE = re.compile(r"^[a-z0-9_]+$")


def check_course_record(r, skill_ids, field_ids):
    """CONTRACT.md §3 conformance of one exported record."""
    assert list(r) == COURSE_KEYS
    assert SNAKE.match(r["id"]) and r["id"].startswith(r["source"] + "_")
    assert set(r["title"]) == {"en", "hi"} and r["title"]["en"] and r["title"]["hi"]
    assert r["url"].startswith("http") and r["source_url"].startswith("http")
    assert r["cost_inr"] is None or (isinstance(r["cost_inr"], int) and r["cost_inr"] >= 0)
    for key in ("cost_note", "credential", "why_paid"):
        assert r[key] is None or (set(r[key]) == {"en", "hi"} and r[key]["en"] and r[key]["hi"])
    assert r["total_hours"] is None or r["total_hours"] > 0
    assert r["languages"] is None or set(r["languages"]) <= {"en", "hi"}
    assert r["device"] in (None, "phone", "computer")
    assert r["recognition"] in (None, "government", "industry", "university", "completion")
    assert r["level"] in (None, 1, 2, 3)
    assert r["prerequisites"] == [] and r["free_alternative_id"] is None and r["why_paid"] is None
    assert set(r["skills"]) <= skill_ids and set(r["fields"]) <= field_ids
    assert r["verified"] is False and r["verified_at"] is None and isinstance(r["notes"], str)
    assert r["raw_hash"] and datetime.fromisoformat(r["fetched_at"])
    if r["skills"]:
        assert 0 < r["skills_confidence"] <= 1 and set(r["skill_confidences"]) == set(r["skills"])


def test_courses_export_only_tagged_flag(tcfg, db):
    db.insert_raw(make_course_raw("nielit", "nielit_courses.html", "https://www.nielit.gov.in/content/short-term-courses"),
                  table=RAW_TABLE)
    parse_courses(tcfg, db)
    tax = load_taxonomy(TAXONOMY_DIR)
    run_tagging(tcfg, db, tax)
    tagged = course_export_records(tcfg, db, only_tagged=True)
    everything = course_export_records(tcfg, db, only_tagged=False)
    assert len(everything) == 4 and 0 < len(tagged) <= 4
    by_id = {r["id"]: r for r in everything}
    assert by_id["nielit_tally_prime_with_gst"]["skills"] == ["tally_gst"]
    assert by_id["nielit_tally_prime_with_gst"]["fields"] == ["accounts"]
    assert by_id["nielit_certificate_in_hardware_and_networking"]["skills"] == ["troubleshooting_basic"]
    for r in everything:
        check_course_record(r, {s.id for s in tax.skills}, set(tax.field_ids))


# ------------------------------------------------------------- end to end CLI ----

COURSE_INPUTS = [
    ("microsoft_learn", "microsoft_learn_catalog.json",
     "https://learn.microsoft.com/api/learn/catalog/?locale=en-us&type=modules%2ClearningPaths&level=beginner&product=excel"),
    ("swayam", "swayam_explorer.html", "https://swayam.gov.in/explorer?searchText=excel"),
    ("nptel", "nptel_courses.html", "https://nptel.ac.in/courses?searchText=software+testing"),
    ("skill_india_digital", "skill_india_digital.html", "https://www.skillindiadigital.gov.in/courses?searchText=data+entry"),
    ("nielit", "nielit_courses.html", "https://www.nielit.gov.in/content/short-term-courses"),
    ("ibm_skillsbuild", "ibm_skillsbuild.html", "https://skillsbuild.org/adult-learners/explore-learning?search=it+support"),
    ("google_skillshop", "google_skillshop.html", "https://skillshop.exceedlms.com/student/catalog/list?search=digital+marketing"),
    ("great_learning", "great_learning_search.html", "https://www.mygreatlearning.com/academy/search?keyword=excel"),
    ("tcs_ion", "tcs_ion_career_edge.html", "https://learning.tcsionhub.in/courses/career-edge-young-professional/"),
    ("tcs_ion", "tcs_ion_search.html", "https://learning.tcsionhub.in/?s=tally&post_type=courses"),
    ("infosys_springboard", "infosys_springboard.html", "https://infyspringboard.onwingspan.com/web/en/page/home"),
    ("coursera", "coursera_search.json", "https://api.coursera.org/api/courses.v1?q=search&query=excel"),
    ("edx", "edx_courses.json", "https://discovery.edx.org/api/v1/courses/?q=it"),
    ("udemy", "udemy_courses.json", "https://www.udemy.com/api-2.0/courses/?search=tally"),
]
JOB_INPUTS = [
    ("greenhouse", "greenhouse_board.json", GREENHOUSE_URL),
    ("lever", "lever_postings.json", LEVER_URL),
    ("ashby", "ashby_board.json", ASHBY_URL),
    ("schema_org", "schema_org_page.html", SCHEMA_URL),
    ("ncs", "ncs_search.html", "https://www.ncs.gov.in/job-seeker/Pages/Search.aspx?OT=1&Keyword=data+entry&Location=Jaipur"),
]


def run_cli(runner, cfg_path, *args):
    res = runner.invoke(app, ["--config", str(cfg_path), "--log-level", "ERROR", *args])
    assert res.exit_code == 0, res.output
    return res.output


def test_end_to_end_offline_smoke(tcfg, tmp_path):
    data = tcfg.model_dump(mode="json")
    data.update(db_path=str(tmp_path / "e2e.duckdb"), export_dir=str(tmp_path / "data_exports"),
                contract_export_dir=str(tmp_path / "exports"), config_dir=None)
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    runner = CliRunner()

    for source, fixture, url in JOB_INPUTS:
        extra = ["--city", "Jaipur"] if source == "ncs" else []
        run_cli(runner, cfg_path, "import-raw", "-s", source, "-f", str(FIXTURES / fixture), "--url", url, *extra)
    out = run_cli(runner, cfg_path, "parse")
    assert "kept:" in out
    for source, fixture, url in COURSE_INPUTS:
        run_cli(runner, cfg_path, "courses", "import-raw", "-s", source, "-f", str(COURSE_FIXTURES / fixture), "--url", url)
    out = run_cli(runner, cfg_path, "courses", "parse")
    first_parse = out
    assert run_cli(runner, cfg_path, "courses", "parse") == first_parse  # idempotent
    out = run_cli(runner, cfg_path, "tag")
    assert "with a role" in out
    out = run_cli(runner, cfg_path, "export")
    assert "skill_demand.csv" in out and "courses.jsonl" in out
    stats = run_cli(runner, cfg_path, "courses", "stats")
    assert "microsoft_learn" in stats

    tax = load_taxonomy(TAXONOMY_DIR)
    skill_ids, role_ids, field_ids = {s.id for s in tax.skills}, tax.role_ids, set(tax.field_ids)
    city_ids = {c["id"] for c in json.loads((REFERENCE_DIR / "cities.json").read_text())["cities"]}

    exports = tmp_path / "exports"
    skill_rows = read_csv(exports / "skill_demand.csv")
    role_rows = read_csv(exports / "role_demand.csv")
    assert role_rows, "fixture postings in Jaipur/Lucknow should produce role demand"
    totals = {(r["city_id"], r["role_id"]): int(r["postings_total"]) for r in role_rows}
    for r in skill_rows:
        assert r["city_id"] in city_ids and r["role_id"] in role_ids and r["skill_id"] in skill_ids
        n, total = int(r["postings_with_skill"]), int(r["postings_total"])
        assert 0 < n <= total == totals[(r["city_id"], r["role_id"])]
        assert r["share"] == f"{n / total:.4f}"
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", r["window_start"]) and r["window_start"] <= r["window_end"]
    for r in role_rows:
        assert r["city_id"] in city_ids and r["role_id"] in role_ids
    cov = read_csv(exports / "role_coverage.csv")
    assert "role_coverage.csv" in out
    assert {r["role_id"] for r in cov} == set(role_ids)
    cov_by = {(r["city_id"], r["role_id"]): r for r in cov}
    for (cid, rid), total in totals.items():  # every role with postings is sampled, with the same count
        assert cov_by[(cid, rid)]["sampled"] == "1" and int(cov_by[(cid, rid)]["postings_found"]) == total

    lines = (exports / "courses.jsonl").read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    assert len(records) >= 15
    assert len({r["id"] for r in records}) == len(records)
    for r in records:
        check_course_record(r, skill_ids, field_ids)
        assert r["skills"]  # default export_only_tagged
    sources = {r["source"] for r in records}
    assert {"microsoft_learn", "nielit", "nptel", "swayam", "coursera", "edx", "udemy"} <= sources

    # --courses-all writes every course, tagged or not
    run_cli(runner, cfg_path, "courses", "export", "--all", "--out", str(tmp_path / "all"))
    all_lines = (tmp_path / "all" / "courses.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(all_lines) > len(lines)


def test_tag_without_taxonomy_fails_cleanly(tcfg, tmp_path):
    data = tcfg.model_dump(mode="json")
    data.update(db_path=str(tmp_path / "t.duckdb"), taxonomy_dir=str(tmp_path / "missing"), config_dir=None)
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    res = CliRunner().invoke(app, ["--config", str(cfg_path), "tag"])
    assert res.exit_code == 1 and "taxonomy not found" in res.output



def seed(city, role, tool="firecrawl_scrape", postings=1, status=200, error=None, n=0):
    if tool == "firecrawl_scrape":
        resp = {"json": {"postings": [{"title": "x"}] * postings}, "metadata": {"statusCode": status}}
    else:
        resp = {"results": [{"url": "https://x"}] * postings}
    if error:
        resp = {"error": error}
    return {"format": "coursedigi.firecrawl_jobs.v1", "tool": tool, "fetched_at": "2026-09-24T08:00:00Z", "city": city,
            "role_hint": role, "query": f"q{n}", "page_url": f"https://jobs.example/{city}/{role}/{n}", "response": resp}


def test_seed_succeeded_rules():
    assert seed_succeeded(seed("jaipur", "it_helpdesk"))
    assert not seed_succeeded(seed("jaipur", "it_helpdesk", postings=0))  # blank page / nothing extracted
    assert not seed_succeeded(seed("jaipur", "it_helpdesk", status=404))
    assert not seed_succeeded(seed("jaipur", "it_helpdesk", error="Tool 'firecrawl_scrape' execution failed"))
    assert not seed_succeeded(seed("jaipur", "it_helpdesk", error={"code": -32000, "message": "rate limit"}))
    assert seed_succeeded(seed("jaipur", None, tool="parallel_web_search"))
    assert not seed_succeeded(seed("jaipur", None, tool="parallel_web_search", postings=0))
    fc_search = seed("jaipur", None, tool="firecrawl_search")
    fc_search["response"] = {"web": [{"url": "https://x"}], "creditsUsed": 2}
    assert seed_succeeded(fc_search)


def test_role_coverage(tcfg, demand_db, tmp_path):
    cities = CityIndex.load(REFERENCE_DIR / "cities.json")
    for i, env in enumerate([
        seed("jaipur", "it_helpdesk", n=1),                       # searched, nothing tagged it_helpdesk -> sampled, 0
        seed("jaipur", "qa_tester", error="execution failed", n=2),  # failed call -> NOT sampled
        seed("lucknow", "accounts_assistant", postings=0, n=3),   # blank page -> NOT sampled
        seed("Lucknow", "qa_tester", n=4),                        # config city name also maps
    ]):
        demand_db.insert_raw(seed_to_raw(tcfg, env, f"s{i}.json"))
    _, _, d = export_demand(tcfg, demand_db, tmp_path, cities)
    role_ids = [r.id for r in load_taxonomy(TAXONOMY_DIR).roles]
    path, n = export_role_coverage(demand_db, tmp_path, cities, role_ids, d)
    rows = read_csv(path)
    assert list(rows[0]) == ["city_id", "role_id", "sampled", "postings_found", "window_start", "window_end"]
    assert n == len(rows) == 2 * len(role_ids)  # jaipur + lucknow x every role
    got = {(r["city_id"], r["role_id"]): (r["sampled"], r["postings_found"]) for r in rows}
    assert got[("jaipur", "data_entry_operator")] == ("1", "2")        # (b) postings assigned
    assert got[("lucknow", "customer_support_executive")] == ("1", "1")
    assert got[("jaipur", "it_helpdesk")] == ("1", "0")                # (a) seed, found nothing
    assert got[("jaipur", "qa_tester")] == ("0", "0")                  # failed seed
    assert got[("lucknow", "accounts_assistant")] == ("0", "0")        # blank page
    assert got[("lucknow", "qa_tester")] == ("1", "0")
    assert got[("jaipur", "accounts_assistant")] == ("0", "0")         # never searched
    assert {(r["window_start"], r["window_end"]) for r in rows} == {("2026-08-01", "2026-09-24")}


def test_role_coverage_no_data(tcfg, db, tmp_path):
    cities = CityIndex.load(REFERENCE_DIR / "cities.json")
    _, _, d = export_demand(tcfg, db, tmp_path, cities)
    path, n = export_role_coverage(db, tmp_path, cities, ["it_helpdesk"], d)
    assert n == 0 and read_csv(path) == []
