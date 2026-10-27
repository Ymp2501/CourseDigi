"""Courses by field (GET /fields, /fields/{id}/courses) and jobs ("safe mix"): job_post_counts.csv (counts from
all sources) + job_listings.csv (listable sources only), GET /jobs, /jobs/cities, roadmap roles[].recentJobs /
jobsCount / searchLinks. "today" is frozen at 2026-09-25."""
from __future__ import annotations

import datetime as dt
import re
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from coursedigi_backend import models as m
from coursedigi_backend.api.app import create_app
from coursedigi_backend.config import DataPaths
from coursedigi_backend.config import DEFAULT_LISTABLE_SOURCES
from coursedigi_backend.loader import load_all, load_job_listings, load_job_post_counts
from coursedigi_backend.loader.jobs import safe_url
from coursedigi_backend.recommender import RecConfig, load_snapshot, recommend
from coursedigi_backend.recommender import catalog
from coursedigi_backend.recommender.snapshot import Bi, CourseDef, JobDef, RoleDef, SkillDef, Snapshot

from conftest import FIX, base_answers, fixture_paths
from ts_shapes import TsTypes

TODAY = dt.date(2026, 9, 25)
TS = TsTypes()
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
MOBILE_RE = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)")
GOOD = {"jl_de_1", "jl_de_2", "jl_de_3", "jl_de_4", "jl_de_5", "jl_it_1", "jl_cs_1", "jl_qa_1", "jl_qa_2", "jl_fs_1"}


@pytest.fixture
def client(loaded):
    factory, _ = loaded
    return TestClient(create_app(session_factory=factory, origins=["http://localhost:5173"], today=lambda: TODAY))


def shape(value, ts_type):
    if ts_type.rstrip("[]") not in TS.interfaces:  # web types not there yet: nothing to compare against
        return
    errs = TS.check(value, ts_type)
    assert not errs, "\n".join(errs[:20])


def field_course_shape(value):
    if "Course" not in TS.interfaces:
        return
    members = {**TS.interfaces["Course"], "skills": ("Bilingual[]", True), "relevance": ("number", True)}
    errs = TS._check_obj(value, members, "$")
    assert not errs, "\n".join(errs[:20])


# ------------------------------------------------------------------ loader

BOARD_IDS = {"jl_board_naukri", "jl_board_pj", "jl_board_fc", "jl_board_blank"}
BOARD_DOMAINS = ("naukri.com", "indeed.com", "shine.com", "apna.co", "workindia.in", "foundit.in", "quikr.com")


def test_loader_keeps_only_listable_safe_known_rows(loaded):
    factory, reports = loaded
    rep = next(r for r in reports if r.kind == "job_listings")
    assert (rep.rows_read, rep.rows_loaded, rep.rows_skipped) == (22, 10, 12)
    assert sum("not listable" in w for w in rep.warnings) == len(BOARD_IDS)
    with factory() as s:
        rows = {j.id: j for j in s.scalars(select(m.JobListing))}
    assert set(rows) == GOOD and not set(rows) & BOARD_IDS
    assert {r.source for r in rows.values()} <= set(DEFAULT_LISTABLE_SOURCES)
    j = rows["jl_de_1"]
    assert (j.city_id, j.role_id, j.title, j.company, j.locality, j.salary_text, j.source) == (
        "jaipur", "data_entry", "Data Entry Operator", "Acme Pvt Ltd", "Malviya Nagar", "₹12,000 - 15,000 a month", "ncs")
    assert (j.posted_on, j.seen_on, j.listed_on) == (dt.date(2026, 9, 20), dt.date(2026, 9, 24), dt.date(2026, 9, 20))
    assert rows["jl_de_2"].posted_on is None and rows["jl_de_2"].listed_on == dt.date(2026, 9, 24)
    assert rows["jl_de_2"].company is None  # empty -> NULL
    for r in rows.values():
        assert r.url.startswith(("http://", "https://")) and not any(d in r.url for d in BOARD_DOMAINS)
        text = " ".join(str(getattr(r, c) or "") for c in ("title", "company", "locality", "salary_text", "experience_text",
                                                             "employment_type", "url"))
        assert not EMAIL_RE.search(text) and not MOBILE_RE.search(text)


def test_listable_sources_env_and_old_files(factory, monkeypatch, tmp_path):
    with factory() as s:
        load_all(s, fixture_paths())
        s.commit()
    monkeypatch.setenv("COURSEDIGI_LISTABLE_SOURCES", "")  # nothing listable -> every row refused
    with factory() as s:
        rep = load_job_listings(s, FIX / "job_listings.csv")
        s.commit()
        assert rep.rows_loaded == 0 and s.scalar(select(func.count()).select_from(m.JobListing)) == 0
    monkeypatch.delenv("COURSEDIGI_LISTABLE_SOURCES")
    # an export without the `source` column (older scraper) is ignored entirely, never trusted
    lines = (FIX / "job_listings.csv").read_text(encoding="utf-8").splitlines()
    (tmp_path / "old.csv").write_text("\n".join(",".join(x.split(",")[:-1]) for x in lines[:3]) + "\n", encoding="utf-8")
    with factory() as s:
        rep = load_job_listings(s, tmp_path / "old.csv")
        assert rep.rows_loaded == 0 and any("missing columns" in w for w in rep.warnings)


def test_post_counts_loader(loaded):
    factory, reports = loaded
    rep = next(r for r in reports if r.kind == "job_post_counts")
    assert (rep.rows_read, rep.rows_loaded, rep.rows_skipped) == (15, 11, 4)
    with factory() as s:
        got = {(c.city_id, c.role_id, c.day.isoformat()): c.count for c in s.scalars(select(m.JobPostCount))}
        snap = load_snapshot(s)
    assert got[("jaipur", "data_entry", "2026-09-24")] == 5 and len(got) == 11
    assert snap.job_counts[("pune", "qa_tester")] == ((dt.date(2026, 9, 10), 2), (dt.date(2026, 9, 23), 1))


def test_no_pii_or_description_columns():
    cols = set(m.JobListing.__table__.columns.keys())
    assert not cols & {"description", "description_text", "phone", "email", "contact", "contact_person"}
    assert cols == {"id", "city_id", "role_id", "title", "company", "locality", "salary_text", "experience_text",
                    "employment_type", "posted_on", "seen_on", "listed_on", "url", "source_domain", "source"}
    assert set(m.JobPostCount.__table__.columns.keys()) == {"city_id", "role_id", "day", "count"}  # numbers only


def test_safe_url():
    assert safe_url("https://www.ncs.gov.in/x-1") == "https://www.ncs.gov.in/x-1"
    assert safe_url("http://jobs.example.org/t/10?a=b#top") == "http://jobs.example.org/t/10?a=b#top"
    for bad in (None, "", "javascript:alert(1)", "data:text/html,hi", "ftp://a.in/x", "mailto:a@b.in", "//a.in/x",
                "https://u:p@a.in/", "https://a.in/x y", "https://localhost/", "https://a.in/call-9876543210",
                "https://a.in/?m=hr@b.in"):
        assert safe_url(bad) is None, bad


def test_reload_prunes_and_missing_file_is_not_an_error(loaded, tmp_path):
    factory, _ = loaded
    src = (FIX / "job_listings.csv").read_text(encoding="utf-8").splitlines()
    (tmp_path / "job_listings.csv").write_text("\n".join(src[:3]) + "\n", encoding="utf-8")
    with factory() as s:
        rep = load_job_listings(s, tmp_path / "job_listings.csv")
        s.commit()
        assert rep.rows_loaded == 2 and rep.details["pruned"] == 8
        assert s.scalar(select(func.count()).select_from(m.JobListing)) == 2
    with factory() as s:
        rep = load_job_listings(s, tmp_path / "nope.csv")
        rep2 = load_job_post_counts(s, tmp_path / "nope.csv")
        s.commit()
        assert rep.missing and rep.rows_loaded == 0 and "not found" in rep.summary() and rep2.missing
        assert s.scalar(select(func.count()).select_from(m.JobListing)) == 2  # untouched


def test_env_var_paths(monkeypatch, tmp_path):
    monkeypatch.delenv("COURSEDIGI_JOB_LISTINGS_CSV", raising=False)
    monkeypatch.delenv("COURSEDIGI_JOB_POST_COUNTS_CSV", raising=False)
    p = DataPaths(exports_dir=tmp_path)
    assert (p.job_listings, p.job_post_counts) == (tmp_path / "job_listings.csv", tmp_path / "job_post_counts.csv")
    monkeypatch.setenv("COURSEDIGI_JOB_LISTINGS_CSV", str(tmp_path / "other.csv"))
    monkeypatch.setenv("COURSEDIGI_JOB_POST_COUNTS_CSV", str(tmp_path / "c.csv"))
    p = DataPaths(exports_dir=tmp_path)
    assert (p.job_listings, p.job_post_counts) == ((tmp_path / "other.csv").resolve(), (tmp_path / "c.csv").resolve())


def test_load_all_without_job_files(factory, tmp_path):
    for name in ("skill_demand.csv", "role_demand.csv", "courses.jsonl"):
        (tmp_path / name).write_bytes((FIX / name).read_bytes())
    with factory() as s:
        reports = load_all(s, fixture_paths(exports_dir=tmp_path))
        s.commit()
        assert next(r for r in reports if r.kind == "job_listings").missing
        assert next(r for r in reports if r.kind == "job_post_counts").missing
        snap = load_snapshot(s)
        assert snap.jobs == () and snap.job_counts == {}


def test_cli_load_jobs(monkeypatch, tmp_path):
    from typer.testing import CliRunner

    from coursedigi_backend.cli import app

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'j.db'}")
    for k, v in dict(COURSEDIGI_SKILLS_YAML=FIX / "skills.yaml", COURSEDIGI_ROLES_YAML=FIX / "roles.yaml",
                     COURSEDIGI_CITIES_JSON=FIX / "cities.json", COURSEDIGI_CURATED_DIR=FIX / "curated",
                     COURSEDIGI_EXPORTS_DIR=FIX).items():
        monkeypatch.setenv(k, str(v))
    r = CliRunner()
    assert r.invoke(app, ["db", "upgrade"]).exit_code == 0  # includes 0008
    out = r.invoke(app, ["load", "all"])
    assert out.exit_code == 0 and "job_listings" in out.output and "job_post_counts" in out.output, out.output
    out = r.invoke(app, ["load", "jobs", "--listings", str(tmp_path / "missing.csv")])
    assert out.exit_code == 0 and "not found" in out.output and "job_post_counts" in out.output


def test_search_phrase_loaded(snap, loaded):
    _, reports = loaded
    assert snap.roles["data_entry"].search_phrase == "data entry & typist"
    assert snap.roles["customer_support"].search_phrase is None  # Devanagari -> ignored with a warning
    assert any("search_phrase" in w for r in reports if r.kind == "roles" for w in r.warnings)
    assert catalog.role_search_phrase(snap.roles["customer_support"]) == "Customer support executive"
    assert catalog.role_search_phrase(snap.roles["qa_tester"]) == "Software tester"  # "(manual)" dropped


# ------------------------------------------------------------------ field mapping


def test_field_mapping_rule(snap):
    office_skills = catalog.field_skills(snap, "office")
    # union of the REQUIRED skills of data_entry, customer_support, accounts_assistant (+ bad_qual_role if loaded)
    assert {"computer_basics", "typing_english", "excel_basic", "spoken_english", "accounting_basics"} <= set(office_skills)
    assert office_skills["excel_basic"] == 2  # data_entry + accounts_assistant
    items = catalog.field_courses(snap, "office")
    assert items
    ids = {c.id for c, _ in items}
    expected = {c.id for c in snap.courses.values() if set(c.skills) & set(office_skills)}
    assert ids == expected  # >= 1 field skill, recommendable courses only
    assert all(c.id in snap.courses for c, _ in items)
    keys = [(-len(cov), c.cost_inr != 0, "hi" not in c.languages, c.title.en.casefold()) for c, cov in items]
    assert keys == sorted(keys)
    for c, cov in items:
        assert set(cov) == set(c.skills) & set(office_skills)


def _hand_snapshot() -> Snapshot:
    sk = {s: SkillDef(s, Bi(s.upper(), s), "digital", 1) for s in ("a", "b", "c", "z")}
    roles = {
        "r1": RoleDef("r1", "f1", Bi("R1", "R1"), Bi("", ""), required_skills=("a", "b"), nice_skills=("z",)),
        "r2": RoleDef("r2", "f1", Bi("R2", "R2"), Bi("", ""), required_skills=("b", "c")),
        "r3": RoleDef("r3", "f2", Bi("R3", "R3"), Bi("", ""), required_skills=("z",)),
    }

    def course(cid, title, skills, cost=0, langs=("en",)):
        return CourseDef(cid, Bi(title, title), "P", f"https://x.in/{cid}", cost, 10, langs, "phone", skills)

    courses = {c.id: c for c in (
        course("paid3", "Zed", ("a", "b", "c"), cost=500),
        course("free1_en", "Beta", ("a",)),
        course("free1_hi", "Zulu", ("c",), langs=("en", "hi")),
        course("free1_en2", "Alpha", ("b",)),
        course("paid1", "Aaa", ("a",), cost=100, langs=("hi",)),
        course("nice_only", "Nice", ("z",)),  # only a NICE skill of f1 -> not in f1
    )}
    return Snapshot(skills=sk, roles=roles, courses=courses, cities={})


def test_field_order_relevance_free_hindi_title():
    snap = _hand_snapshot()
    assert [c.id for c, _ in catalog.field_courses(snap, "f1")] == ["paid3", "free1_hi", "free1_en2", "free1_en", "paid1"]
    assert [c.id for c, _ in catalog.field_courses(snap, "f2")] == ["nice_only"]
    assert catalog.field_courses(snap, "f1")[0][1] == ["b", "a", "c"]  # b is required by 2 roles -> first


# ------------------------------------------------------------------ /fields


def test_fields_endpoint(client, snap):
    r = client.get("/fields")
    assert r.status_code == 200
    data = r.json()
    shape(data, "FieldSummary[]")
    by = {f["id"]: f for f in data}
    assert set(by) == {"office", "it_support", "teaching", "trades", "sales"}
    assert by["office"]["title"] == {"en": snap.fields["office"].name.en, "hi": snap.fields["office"].name.hi}
    assert by["it_support"]["roleCount"] == 2
    for fid, f in by.items():
        items = catalog.field_courses(snap, fid)
        assert f["courseCount"] == len(items) and f["freeCount"] == sum(1 for c, _ in items if c.cost_inr == 0)
    assert [f["id"] for f in data] == [f for f in snap.fields if f in by]  # roles.yaml order


def test_field_courses_endpoint(client, snap):
    r = client.get("/fields/office/courses")
    assert r.status_code == 200
    body = r.json()
    assert body["field"]["id"] == "office" and set(body["field"]["title"]) == {"en", "hi"}
    items = catalog.field_courses(snap, "office")
    assert body["total"] == len(items)
    assert [c["id"] for c in body["courses"]] == [c.id for c, _ in items][:50]
    for c in body["courses"]:
        field_course_shape(c)
        assert c["relevance"] >= 1 and 1 <= len(c["skills"]) <= 5
        assert all(set(s) == {"en", "hi"} for s in c["skills"])
    # filters
    free = client.get("/fields/office/courses?free=true").json()
    assert free["courses"] and all(c["costInr"] == 0 for c in free["courses"])
    paid = client.get("/fields/office/courses?free=false").json()
    assert all(c["costInr"] > 0 for c in paid["courses"]) and free["total"] + paid["total"] == body["total"]
    hi = client.get("/fields/office/courses?lang=hi").json()
    assert all("hi" in c["languages"] for c in hi["courses"])
    phone = client.get("/fields/office/courses?device=phone").json()
    assert all(c["device"] == "phone" for c in phone["courses"])
    page = client.get("/fields/office/courses?limit=2&offset=1").json()
    assert [c["id"] for c in page["courses"]] == [c["id"] for c in body["courses"][1:3]] and page["total"] == body["total"]


def test_field_courses_errors(client):
    r = client.get("/fields/not_a_field/courses")
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert client.get("/fields/office/courses?lang=fr").status_code in (400, 422)
    assert client.get("/fields/office/courses?limit=0").status_code in (400, 422)


# ------------------------------------------------------------------ /jobs


def assert_links(links, phrase=None, city=None):
    assert [x["site"] for x in links] == ["ncs", "indeed", "naukri", "google"]
    for x in links:
        u = urlsplit(x["url"])
        assert u.scheme == "https" and u.hostname and " " not in x["url"] and "{" not in x["url"]
        assert set(x["label"]) == {"en", "hi"} and x["label"]["en"]
    if phrase is not None:
        by = {x["site"]: x["url"] for x in links}
        q = parse_qs(urlsplit(by["indeed"]).query)
        assert q == {"q": [phrase], "l": [city]}
        assert parse_qs(urlsplit(by["google"]).query)["q"] == [f"{phrase} jobs in {city}"]


def test_search_links_encoding():
    snap_cfg = RecConfig()
    links = catalog.search_links(snap_cfg.job_search_links, "data entry & typist", "New Delhi")
    by = {x["site"]: x["url"] for x in links}
    assert by["ncs"] == "https://www.ncs.gov.in/job-seeker/Pages/Search.aspx"
    assert by["indeed"] == "https://in.indeed.com/jobs?q=data+entry+%26+typist&l=New+Delhi"
    assert by["naukri"] == "https://www.naukri.com/data-entry-typist-jobs-in-new-delhi"
    assert by["google"] == "https://www.google.com/search?q=data+entry+%26+typist+jobs+in+New+Delhi&ibp=htl;jobs"
    assert_links(links, "data entry & typist", "New Delhi")


def test_jobs_counts_and_listings(client):
    r = client.get("/jobs")
    assert r.status_code == 200
    body = r.json()
    shape(body, "JobsPage")
    # the newest date in the fixture data is 2026-09-24 (a day before "today"): the window ends there
    assert (body["windowDays"], body["asOf"], body["searchLinks"]) == (30, "2026-09-24", [])
    assert body["total"] == 21  # counts (all sources) in the 30-day window, not the listed rows
    ids = [j["id"] for j in body["jobs"]]
    assert ids == ["jl_de_2", "jl_qa_2", "jl_cs_1", "jl_de_1", "jl_fs_1", "jl_it_1", "jl_qa_1", "jl_de_4", "jl_de_5"]
    assert not set(ids) & BOARD_IDS
    j = next(x for x in body["jobs"] if x["id"] == "jl_de_1")
    assert j == {
        "id": "jl_de_1", "title": "Data Entry Operator", "company": "Acme Pvt Ltd", "locality": "Malviya Nagar",
        "cityId": "jaipur", "cityName": {"hi": "जयपुर", "en": "Jaipur"}, "salaryText": "₹12,000 - 15,000 a month",
        "experienceText": "0-1 Yrs", "employmentType": "Full Time", "date": "2026-09-20", "dateKind": "posted",
        "daysAgo": 5, "url": "https://www.ncs.gov.in/job/deo-1", "sourceDomain": "ncs.gov.in",
        "roleId": "data_entry", "roleTitle": j["roleTitle"], "sourceKind": "official",
        "sourceName": "National Career Service",
    }
    lever = next(x for x in body["jobs"] if x["id"] == "jl_de_5")
    assert (lever["sourceKind"], lever["sourceName"]) == ("employer", "Gamma Traders")
    assert all(x["sourceKind"] != "board" for x in body["jobs"])
    seen = next(x for x in body["jobs"] if x["id"] == "jl_de_2")
    assert (seen["dateKind"], seen["date"], seen["daysAgo"], seen["company"], seen["locality"]) == ("seen", "2026-09-24", 1, None, None)
    assert next(x for x in body["jobs"] if x["id"] == "jl_de_5")["daysAgo"] == 30  # exactly 30 days -> still shown


def test_jobs_window_follows_the_data_then_today(loaded):
    """The 30-day window ends on the newest date in the job data (2026-09-24 here) while that is at most 60 days
    old, so ageing data never reads as "no posts"; "days ago" still counts from the real today. Older data no
    longer holds the window back: it ends today and the old posts drop out."""
    factory, _ = loaded
    base = TestClient(create_app(session_factory=factory, origins=[], today=lambda: dt.date(2026, 9, 25))).get("/jobs?limit=100").json()
    later = TestClient(create_app(session_factory=factory, origins=[], today=lambda: dt.date(2026, 10, 20)))
    body = later.get("/jobs?limit=100").json()
    assert body["asOf"] == "2026-09-24"
    assert [j["id"] for j in body["jobs"]] == [j["id"] for j in base["jobs"]] and body["total"] == base["total"]
    assert next(j for j in body["jobs"] if j["id"] == "jl_de_1")["daysAgo"] == 30  # posted 2026-09-20
    stale = TestClient(create_app(session_factory=factory, origins=[], today=lambda: dt.date(2026, 11, 24)))  # 61 days
    body = stale.get("/jobs").json()
    assert body["asOf"] == "2026-11-24" and body["total"] == 0 and body["jobs"] == []
    much_later = TestClient(create_app(session_factory=factory, origins=[], today=lambda: dt.date(2027, 1, 1)))
    body = much_later.get("/jobs").json()
    assert body["total"] == 0 and body["jobs"] == [] and much_later.get("/jobs/cities").json() == []


def test_jobs_filters_and_links(client, snap):
    jaipur = client.get("/jobs?city=jaipur").json()
    assert {j["cityId"] for j in jaipur["jobs"]} == {"jaipur"} and len(jaipur["jobs"]) == 5 and jaipur["total"] == 13
    assert jaipur["searchLinks"] == []  # a city alone: no role/field to search for
    de = client.get("/jobs?city=jaipur&role=data_entry").json()
    assert [j["id"] for j in de["jobs"]] == ["jl_de_2", "jl_de_1", "jl_de_4", "jl_de_5"] and de["total"] == 11
    assert_links(de["searchLinks"], "data entry & typist", "Jaipur")
    it = client.get("/jobs?field=it_support").json()
    assert {j["id"] for j in it["jobs"]} == {"jl_it_1", "jl_qa_1", "jl_qa_2"} and it["total"] == 5
    assert it["searchLinks"] == []
    pune = client.get("/jobs?field=it_support&city=pune").json()
    assert pune["total"] == 3
    assert_links(pune["searchLinks"], catalog.field_search_phrase(snap, "it_support"), "Pune")
    assert catalog.field_search_phrase(snap, "office") == "Office & back office"
    assert client.get("/jobs?field=office&role=qa_tester").json()["total"] == 0  # role not in field
    page = client.get("/jobs?limit=2&offset=2").json()
    assert page["total"] == 21 and len(page["jobs"]) == 2
    empty = client.get("/jobs?city=varanasi").json()  # only an old (outside-window) count there
    assert (empty["total"], empty["jobs"], empty["searchLinks"]) == (0, [], [])
    for q in ("city=atlantis", "role=astronaut", "field=nope"):
        r = client.get(f"/jobs?{q}")
        assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert client.get("/jobs?limit=500").status_code in (400, 422)


def test_job_cities_from_counts(client):
    r = client.get("/jobs/cities")
    assert r.status_code == 200
    data = r.json()
    shape(data, "JobCity[]")
    assert [(c["cityId"], c["count"]) for c in data] == [("jaipur", 13), ("jodhpur", 4), ("pune", 3), ("lucknow", 1)]
    assert data[0]["name"] == {"hi": "जयपुर", "en": "Jaipur"}


def test_stats_are_live_counts(client):
    r = client.get("/stats")
    assert r.status_code == 200
    d = r.json()
    assert d["jobCities"] == 4 and d["jobPosts"] == 13 + 4 + 3 + 1  # same numbers as /jobs/cities
    assert d["courses"] == d["freeCourses"] + d["paidCourses"] and d["courses"] > 0
    assert 0 < d["hindiCourses"] <= d["courses"]
    assert d["skills"] > 0 and d["roles"] > 0 and d["fields"] > 0


# ------------------------------------------------------------------ roadmap recentJobs / jobsCount / searchLinks


def _role(out, rid):
    return next(r for r in out["roles"] if r["roleId"] == rid)


def test_roadmap_jobs_in_home_city(snap):
    out = recommend(snap, base_answers(), today=TODAY)
    de = _role(out, "data_entry")
    assert [j["id"] for j in de["recentJobs"]] == ["jl_de_2", "jl_de_1", "jl_de_4"] and de["jobsCount"] == 11
    assert_links(de["searchLinks"], "data entry & typist", "Jaipur")
    for r in out["roles"]:
        assert {"recentJobs", "jobsCount", "searchLinks"} <= set(r) and len(r["recentJobs"]) <= 3
        assert r["jobsCount"] >= len(r["recentJobs"])
        assert_links(r["searchLinks"])
        for j in r["recentJobs"]:
            shape(j, "JobListing")
            assert j["roleId"] == r["roleId"] and j["id"] not in BOARD_IDS


def test_roadmap_jobs_widen_only_when_learner_would_move(snap):
    # customer_support: nothing in Jaipur, 4 posts (1 listed) in Jodhpur (same state)
    stay = recommend(snap, base_answers(relocation="city"), "customer_support", today=TODAY)
    assert _role(stay, "customer_support")["recentJobs"] == [] and _role(stay, "customer_support")["jobsCount"] == 0
    state = recommend(snap, base_answers(relocation="state"), "customer_support", today=TODAY)
    cs = _role(state, "customer_support")
    assert [j["id"] for j in cs["recentJobs"]] == ["jl_cs_1"] and cs["jobsCount"] == 4
    # search links stay on the learner's own city
    assert_links(cs["searchLinks"], "Customer support executive", "Jaipur")
    # qa_tester: only in Pune (other state) -> only with relocation india
    assert catalog.roadmap_jobs(snap, "jaipur", "city", "qa_tester", TODAY) == ([], 0)
    assert catalog.roadmap_jobs(snap, "jaipur", "state", "qa_tester", TODAY) == ([], 0)
    jobs, n = catalog.roadmap_jobs(snap, "jaipur", "india", "qa_tester", TODAY)
    assert [j["id"] for j in jobs] == ["jl_qa_2", "jl_qa_1"] and n == 3
    jobs, n = catalog.roadmap_jobs(snap, "jaipur", "india", "data_entry", TODAY)
    assert n == 11 and {j["cityId"] for j in jobs} == {"jaipur"}


def test_counts_without_listings_and_listings_without_counts(snap):
    snap.jobs = ()  # today's real data: counts from job boards, nothing listable
    jobs, n = catalog.roadmap_jobs(snap, "jaipur", "city", "data_entry", TODAY)
    assert (jobs, n) == ([], 11)
    out = recommend(snap, base_answers(), today=TODAY)
    assert _role(out, "data_entry")["jobsCount"] == 11 and _role(out, "data_entry")["recentJobs"] == []
    snap2 = Snapshot(skills=snap.skills, roles=snap.roles, courses=snap.courses, cities=snap.cities,
                     jobs=(JobDef("x", "jaipur", "data_entry", "T", "https://www.ncs.gov.in/x", "ncs.gov.in",
                                  listed_on=TODAY, posted_on=TODAY, seen_on=TODAY, source="ncs"),))
    jobs, n = catalog.roadmap_jobs(snap2, "jaipur", "city", "data_entry", TODAY)
    assert [j["id"] for j in jobs] == ["x"] and n == 1  # no counts file: the listed posting still counts


def test_roadmap_via_api_has_jobs(client):
    r = client.post("/roadmap/preview", json={"answers": base_answers()})
    assert r.status_code == 200
    de = _role(r.json(), "data_entry")
    assert de["jobsCount"] == 11 and de["recentJobs"][0]["daysAgo"] == 1 and len(de["searchLinks"]) == 4
    shape(r.json(), "Roadmap")


def test_roadmap_without_jobs_data(snap):
    snap.jobs = ()
    snap.job_counts = {}
    out = recommend(snap, base_answers(), today=TODAY)
    assert all(r["recentJobs"] == [] and r["jobsCount"] == 0 and len(r["searchLinks"]) == 4 for r in out["roles"])


def test_handmade_job_order():
    j = lambda i, d, posted=True: JobDef(i, "c", "r", "t", "https://x.in", "x.in", listed_on=d,  # noqa: E731
                                          posted_on=d if posted else None, seen_on=d)
    snap = Snapshot(skills={}, roles={}, courses={}, cities={},
                    jobs=(j("a", dt.date(2026, 9, 1)), j("b", dt.date(2026, 9, 3), False), j("c", dt.date(2026, 9, 3))))
    assert [x.id for x in snap.jobs] == ["c", "b", "a"]  # newest first; posted before seen on the same day


def test_each_city_has_its_own_window(snap):
    """A city collected a day later must not shift another city's 30-day window (2026-10-27: a few Agra cards
    dated the day they were found had moved every city's window and dropped their oldest day)."""
    from dataclasses import replace

    d = dt.date
    counts = {("jaipur", "data_entry"): ((d(2026, 9, 26), 5), (d(2026, 10, 26), 1)),
              ("lucknow", "data_entry"): ((d(2026, 9, 26), 7), (d(2026, 10, 27), 2))}
    s2 = replace(snap, jobs=(), job_counts=counts)
    today = d(2026, 10, 28)
    assert catalog.window_end(s2, today, "jaipur") == d(2026, 10, 26)
    assert catalog.window_end(s2, today, "lucknow") == d(2026, 10, 27)
    got = catalog.post_counts(s2, today)
    assert got[("jaipur", "data_entry")] == 6  # 26 Sep is still inside Jaipur's window (26 Sep .. 26 Oct)
    assert got[("lucknow", "data_entry")] == 2  # 26 Sep is outside Lucknow's (27 Sep .. 27 Oct)
