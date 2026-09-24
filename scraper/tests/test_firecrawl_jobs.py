"""Firecrawl JOB source: seed importer (idempotent, PII-free, parsing, skills_listed tagging, demand CSVs)
and the live adapter against a fake api.firecrawl.dev (disabled by default, no key -> no requests, safe
bodies only, redactPII always true, caps, stop-on-block). No real network."""
import csv
import json
import re
import shutil

import httpx
import pytest
import yaml
from typer.testing import CliRunner

from coursedigi_scraper.cli import app
from coursedigi_scraper.config import SourceConfig
from coursedigi_scraper.contract_exports import CityIndex, export_demand
from coursedigi_scraper.courses.firecrawl import UnsafeRequest
from coursedigi_scraper.db import Database
from coursedigi_scraper.dedupe import run_dedupe
from coursedigi_scraper.fetcher import Fetcher
from coursedigi_scraper.firecrawl_seed import import_seed_dir
from coursedigi_scraper.pipeline import collect, parse_all
from coursedigi_scraper.sources import REGISTRY
from coursedigi_scraper.sources.firecrawl_jobs import (
    FirecrawlJobsAdapter, assert_safe_job_body, redact_pii_json, scrub_pii, search_hit_fields,
)
from coursedigi_scraper.tagging import load_taxonomy, run_tagging

from .conftest import FIXTURES, REFERENCE_DIR

SEED = FIXTURES / "firecrawl_jobs"
KEY = "fc-test-key-123"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)|(?<!\d)0\d{2,4}[\s-]\d{6,8}(?!\d)")


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "fcj.duckdb")
    yield d
    d.close()


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", KEY)


@pytest.fixture
def nokey(monkeypatch):
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)


def postings(db):
    cur = db.con.execute("SELECT * FROM postings WHERE source = 'firecrawl_jobs' ORDER BY title_raw")
    cols = [d[0] for d in cur.description]
    return {r[cols.index("title_raw")]: dict(zip(cols, r)) for r in cur.fetchall()}


# ------------------------------------------------------------------ importer ----


def test_import_is_idempotent_and_reports_malformed(tcfg, db):
    s = import_seed_dir(tcfg, db, SEED)
    assert s.files_seen == 4 and s.stored_new == 2 and s.already_stored == 0
    assert s.by_tool == {"firecrawl_scrape": 1, "firecrawl_search": 1}
    assert sorted(n for n, _ in s.malformed) == ["malformed.json", "wrong_format.json"]
    s2 = import_seed_dir(tcfg, db, SEED)
    assert s2.stored_new == 0 and s2.already_stored == 2
    assert db.count("raw_responses") == 2
    rows = db.con.execute("SELECT url, city, fetched_at FROM raw_responses ORDER BY url").fetchall()
    assert rows[0][0] == "https://www.naukri.com/data-entry-jobs-in-jaipur" and rows[0][1] == "Jaipur"
    assert rows[1][0].startswith("seed://firecrawl_search?q=") and rows[1][1] == "Lucknow"
    assert str(rows[1][2]) == "2026-09-23 05:30:00"  # +05:30 -> UTC


def test_renamed_copy_is_duplicate(tcfg, db, tmp_path):
    d = tmp_path / "seed"
    d.mkdir()
    shutil.copy(SEED / "search_lucknow.json", d / "a.json")
    shutil.copy(SEED / "search_lucknow.json", d / "b.json")
    s = import_seed_dir(tcfg, db, d)
    assert s.stored_new == 1 and s.already_stored == 1


def test_parse_scrape_postings(tcfg, db):
    import_seed_dir(tcfg, db, SEED)
    summary = parse_all(tcfg, db)
    assert summary.raw_failed == 0
    assert summary.dropped["not_target_city"] == 1          # Noida card
    assert summary.dropped["too_experienced"] + summary.dropped["excluded_title"] == 1  # Senior Accountant
    p = postings(db)
    assert set(p) == {"Data Entry Operator", "डाटा एंट्री ऑपरेटर", "Tally Operator", "Telecaller", "IT Support Executive"}

    a = p["Data Entry Operator"]
    assert (a["city"], a["locality"], a["company"]) == ("Jaipur", "Malviya Nagar", "Shree Ram Traders")
    assert (a["salary_min"], a["salary_max"], a["salary_period"]) == (12000, 15000, "month")
    assert (a["experience_min"], a["experience_max"], a["experience_unknown"]) == (0, 0, False)
    assert a["education_raw"] == "12th Pass" and a["employment_type"] == "Full Time"
    assert a["source_url"].startswith("https://www.naukri.com/job-listings-data-entry-operator")
    assert json.loads(a["skills_listed"]) == ["MS Excel", "Typing"]
    assert a["description_text"].endswith("Skills: MS Excel, Typing")
    assert str(a["posted_at"]).startswith("2026-09-21")

    hi = p["डाटा एंट्री ऑपरेटर"]   # Devanagari kept; relative job_url resolved against the page
    assert hi["city"] == "Jaipur" and hi["company"] == "गणेश एंटरप्राइजेज"
    assert hi["source_url"] == "https://www.naukri.com/job-listings-data-entry-ganesh-enterprises-jaipur-0-to-1-years-230924000222"
    assert (hi["experience_min"], hi["experience_max"]) == (0, 1)
    assert (hi["salary_min"], hi["salary_max"], hi["salary_period"]) == (10000, 14000, "month")
    assert hi["language_detected"] in ("hi", "mixed")

    t = p["Tally Operator"]   # job_url == page URL -> not an identity; no location -> page city
    assert t["city"] == "Jaipur" and t["source_url"] == "https://www.naukri.com/data-entry-jobs-in-jaipur#2"
    assert t["source_job_id"].startswith("h:")
    assert t["salary_min"] is None and t["salary_raw"] == "Not disclosed"   # never guessed
    assert json.loads(t["skills_listed"]) == ["Tally Prime", "GST"]


def test_parse_search_hits_only_single_job_ads(tcfg, db):
    import_seed_dir(tcfg, db, SEED)
    parse_all(tcfg, db)
    p = postings(db)
    tc = p["Telecaller"]
    assert tc["company"] == "Sai Services" and tc["city"] == "Lucknow"
    assert tc["source_url"].startswith("https://www.naukri.com/job-listings-telecaller")
    it = p["IT Support Executive"]
    assert it["company"] == "Tech Solutions" and it["city"] == "Lucknow"   # no city in text -> file city
    assert not any("Vacancies" in t or t == "Customer Care Jobs" for t in p)


def test_parse_is_idempotent_and_ids_stable(tcfg, db):
    import_seed_dir(tcfg, db, SEED)
    parse_all(tcfg, db)
    first = {k: v["id"] for k, v in postings(db).items()}
    parse_all(tcfg, db, rebuild=True)
    assert {k: v["id"] for k, v in postings(db).items()} == first
    assert db.count("postings") == len(first)


def test_no_pii_in_postings(tcfg, db):
    import_seed_dir(tcfg, db, SEED)
    parse_all(tcfg, db)
    for row in postings(db).values():
        for col, v in row.items():
            if isinstance(v, str) and col not in ("source_url", "source_job_id"):
                assert not EMAIL_RE.search(v), (col, v)
                assert not PHONE_RE.search(v), (col, v)
    # ... and not in the stored raw bodies either
    for (body,) in db.con.execute("SELECT body FROM raw_responses").fetchall():
        assert "98765 43210" not in body and "hr.jobs@" not in body and "0522-2345678" not in body


def test_scrub_pii_keeps_salaries_and_urls():
    assert scrub_pii("₹12,000 - 15,000 a month") == "₹12,000 - 15,000 a month"
    assert scrub_pii("Salary 1500000 per year") == "Salary 1500000 per year"
    assert "9876543210" not in scrub_pii("call 9876543210 now")
    assert "a@b.co" not in scrub_pii("mail a@b.co")
    out = redact_pii_json({"job_url": "https://x.in/job-9876543210", "snippet": "call +91-98765-43210"})
    assert out["job_url"] == "https://x.in/job-9876543210" and "43210" not in out["snippet"]


def test_search_hit_heuristics():
    assert search_hit_fields({"title": "Data Entry Jobs in Jaipur - 120 Vacancies", "url": "https://www.naukri.com/x"}) is None
    assert search_hit_fields({"title": "Some page", "url": "https://www.shine.com/about"}) is None
    t, c, u, _ = search_hit_fields({"title": "Cashier", "url": "https://apna.co/job/jaipur/cashier-123"})
    assert (t, c) == ("Cashier", None)
    t, c, _, _ = search_hit_fields({"title": "Receptionist - Hotel Rana Palace | Shine.com",
                                    "url": "https://www.shine.com/jobs/receptionist/hotel-rana/123"})
    assert (t, c) == ("Receptionist", "Hotel Rana Palace")


def test_tolerant_response_shapes(tcfg):
    ad = FirecrawlJobsAdapter(tcfg)
    from coursedigi_scraper.firecrawl_seed import seed_to_raw
    base = {"format": "coursedigi.firecrawl_jobs.v1", "tool": "firecrawl_scrape", "fetched_at": "2026-09-20T00:00:00Z",
            "city": "jaipur", "page_url": "https://apna.co/jobs/telecaller-jobs-in-jaipur"}
    card = {"title": "Telecaller", "company": "X", "location": "Jaipur"}
    for resp in ({"data": {"json": {"postings": [card]}}}, {"postings": [card]}, json.dumps({"json": {"postings": [card]}})):
        raw = seed_to_raw(tcfg, {**base, "response": resp})
        assert [p.title_raw for p in ad.parse(raw)] == ["Telecaller"]
    raw = seed_to_raw(tcfg, {**base, "tool": "parallel_web_search", "response": {"results": [
        {"title": "Telecaller at Y Pvt Ltd", "url": "https://www.naukri.com/job-listings-telecaller-y-1",
         "excerpts": ["Jaipur, fresher"]}]}})
    assert [(p.title_raw, p.company, p.city) for p in ad.parse(raw)] == [("Telecaller", "Y Pvt Ltd", "Jaipur")]
    blocked = seed_to_raw(tcfg, {**base, "response": {"json": {"postings": [card]}, "metadata": {"statusCode": 403}}})
    assert ad.parse(blocked) == []


def test_skills_listed_tagging_and_demand_csv(tcfg, db, tmp_path):
    import_seed_dir(tcfg, db, SEED)
    parse_all(tcfg, db)
    run_dedupe(db, tcfg.dedupe.similarity_threshold, tcfg.dedupe.shingle_size)
    run_tagging(tcfg, db, load_taxonomy(tcfg.taxonomy_dir))
    p = postings(db)
    skills = {}
    for pid, sid, conf in db.con.execute("SELECT posting_id, skill_id, confidence FROM posting_skills").fetchall():
        skills.setdefault(pid, {})[sid] = conf
    # Hindi listed tags ("टाइपिंग", "एक्सेल") map through the tagger at listed_skill_confidence
    assert skills[p["डाटा एंट्री ऑपरेटर"]["id"]] == {"typing": 0.95, "excel_basic": 0.95}
    assert skills[p["Data Entry Operator"]["id"]]["excel_basic"] == 0.95
    assert skills[p["Tally Operator"]["id"]] == {"tally_gst": 1.0}    # title hit beats the listed tag
    roles = dict(db.con.execute("SELECT posting_id, role_id FROM posting_roles").fetchall())
    assert roles[p["Tally Operator"]["id"]] == "accounts_assistant"
    assert roles[p["Telecaller"]["id"]] == "customer_support_executive"

    skill_path, role_path, s = export_demand(tcfg, db, tmp_path / "exports", CityIndex.load(REFERENCE_DIR / "cities.json"))
    role_rows = {(r["city_id"], r["role_id"]): r for r in csv.DictReader(role_path.open(encoding="utf-8"))}
    assert {k: int(v["postings_total"]) for k, v in role_rows.items()} == {
        ("jaipur", "data_entry_operator"): 2, ("jaipur", "accounts_assistant"): 1,
        ("lucknow", "customer_support_executive"): 1, ("lucknow", "it_helpdesk"): 1}
    sk = {(r["city_id"], r["role_id"], r["skill_id"]): r for r in csv.DictReader(skill_path.open(encoding="utf-8"))}
    de = sk[("jaipur", "data_entry_operator", "excel_basic")]
    assert (de["postings_with_skill"], de["postings_total"], de["share"]) == ("2", "2", "1.0000")
    assert sk[("jaipur", "accounts_assistant", "tally_gst")]["share"] == "1.0000"
    assert s.window_start == "2026-09-21" and s.window_end == "2026-09-23"


def test_cli_import_then_full_flow(tcfg, tmp_path):
    data = tcfg.model_dump(mode="json")
    data.update(db_path=str(tmp_path / "cli.duckdb"), export_dir=str(tmp_path / "data_exports"),
                contract_export_dir="exports", config_dir=str(tmp_path))
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    seed = tmp_path / "seed" / "firecrawl_jobs"
    shutil.copytree(SEED, seed)
    runner = CliRunner()

    def run(*args):
        res = runner.invoke(app, ["--config", str(cfg_path), "--log-level", "ERROR", *args])
        assert res.exit_code == 0, res.output
        return res.output

    out = run("import-firecrawl-seed")   # default dir = seed/firecrawl_jobs next to the config
    assert "stored new: 2" in out and "malformed: 2" in out
    assert "stored new: 0; already stored: 2" in run("import-firecrawl-seed", str(seed))
    run("parse")
    run("tag")
    run("export")
    # contract exports land next to the config (scraper/exports in the real layout), not in the CWD
    rows = list(csv.DictReader((tmp_path / "exports" / "role_demand.csv").open(encoding="utf-8")))
    assert {(r["city_id"], r["role_id"]) for r in rows} >= {("jaipur", "data_entry_operator")}
    assert (tmp_path / "exports" / "skill_demand.csv").exists()


# ------------------------------------------------------------------- adapter ----


LISTING = "https://www.naukri.com/data-entry-jobs-in-jaipur"
LISTING2 = "https://www.naukri.com/data-entry-jobs-in-jaipur-2"


class Api:
    """Fake api.firecrawl.dev + target robots.txt. Records every request."""

    def __init__(self, robots=lambda r: httpx.Response(404), api_status=200, scrape=None):
        self.requests: list[httpx.Request] = []
        self.robots, self.api_status = robots, api_status
        self.scrape = scrape or (lambda body: {"success": True, "creditsUsed": 5, "data": {
            "json": {"postings": [{"title": "Data Entry Operator", "company": "A", "location": "Jaipur",
                                  "snippet": "call 9876543210", "job_url": body["url"] + "/job-listings-1"}]},
            "metadata": {"sourceURL": body["url"], "statusCode": 200}}})

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.requests.append(r)
        if r.url.path == "/robots.txt":
            return self.robots(r)
        assert r.url.host == "api.firecrawl.dev", f"unexpected host {r.url.host}"
        if self.api_status != 200:
            return httpx.Response(self.api_status, json={"success": False, "error": "nope"})
        body = json.loads(r.content)
        if r.url.path == "/v2/search":
            dom = re.match(r"site:(\S+)", body["query"]).group(1)
            web = [{"url": f"https://www.{dom}/data-entry-jobs-in-jaipur", "title": "Data Entry Jobs in Jaipur"},
                   {"url": f"https://www.{dom}/data-entry-jobs-in-jaipur-2", "title": "Data Entry Jobs in Jaipur p2"},
                   {"url": "https://elsewhere.com/data-entry-jobs-in-jaipur", "title": "off-domain"}]
            return httpx.Response(200, json={"success": True, "creditsUsed": 2, "data": {"web": web}})
        if r.url.path == "/v2/scrape":
            return httpx.Response(200, json=self.scrape(body))
        return httpx.Response(404)

    def api_calls(self):
        return [r for r in self.requests if r.url.host == "api.firecrawl.dev"]

    def bodies(self):
        return [(r.url.path, json.loads(r.content)) for r in self.api_calls()]


def setup(cfg, **overrides):
    opts = {"enabled": True, "domains": ["naukri.com"], "keywords": ["data entry"], **overrides}
    cfg.sources = {"firecrawl_jobs": SourceConfig(**opts)}
    cfg.cities = cfg.cities[:1]  # Jaipur
    return cfg


def fetcher_for(cfg, api):
    return Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(api)), sleep=lambda s: None)


def test_disabled_by_default_makes_no_requests(cfg, db, key):
    assert cfg.sources["firecrawl_jobs"].enabled is False
    api = Api()
    res = collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    assert res[0].status == "disabled" and api.requests == []


def test_no_key_no_requests(cfg, db, nokey):
    setup(cfg)
    api = Api()
    res = collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    assert api.requests == [] and "FIRECRAWL_API_KEY" in (res[0].message or "")


def test_bodies_are_safe_and_redact_pii(cfg, db, key):
    setup(cfg)
    api = Api()
    res = collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    paths = [p for p, _ in api.bodies()]
    assert paths == ["/v2/search", "/v2/scrape", "/v2/scrape"]   # 2 on-domain listing pages (scrape_per_search)
    for path, body in api.bodies():
        text = json.dumps(body)
        for bad in ("actions", "profile", "headers", "cookie", "mobile", "stealth", "enhanced", '"auto"'):
            assert bad not in text
        if path == "/v2/scrape":
            assert body["proxy"] == "basic" and body["redactPII"] is True and body["location"] == {"country": "IN"}
            assert body["formats"][0]["type"] == "json" and "postings" in body["formats"][0]["schema"]["properties"]
        else:
            assert body["query"] == "site:naukri.com data entry jobs in Jaipur" and set(body) <= {"query", "limit", "sources", "timeout"}
    for r in api.api_calls():
        assert r.headers["authorization"] == f"Bearer {KEY}"
    assert "credits used: 12" in res[0].message
    # stored raws are PII-free and parse into postings
    for (body,) in db.con.execute("SELECT body FROM raw_responses").fetchall():
        assert "9876543210" not in body and KEY not in body
    parse_all(cfg, db)
    assert db.count("postings") == 2


def test_assert_safe_job_body():
    ok = {"url": "https://x.in", "formats": [], "proxy": "basic", "redactPII": True, "location": {"country": "IN"}}
    assert_safe_job_body("scrape", ok)
    for bad in ({**ok, "redactPII": False}, {k: v for k, v in ok.items() if k != "redactPII"},
                {**ok, "proxy": "stealth"}, {**ok, "proxy": "auto"}, {**ok, "location": {"country": "US"}},
                {**ok, "location": {"country": "IN", "languages": ["hi"]}}, {**ok, "actions": []},
                {**ok, "mobile": True}, {**ok, "headers": {"Cookie": "x"}}, {**ok, "profile": {"name": "p"}}):
        with pytest.raises(UnsafeRequest):
            assert_safe_job_body("scrape", bad)
    with pytest.raises(UnsafeRequest):
        assert_safe_job_body("search", {"query": "q", "scrapeOptions": {}})
    with pytest.raises(UnsafeRequest):
        assert_safe_job_body("crawl", {"url": "x"})


def test_global_cap(cfg, db, key):
    setup(cfg, keywords=["data entry", "telecaller", "it support"], max_requests=4)
    api = Api()
    res = collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    assert len(api.api_calls()) == 4 and "max_requests=4" in res[0].message


def test_per_domain_cap(cfg, db, key):
    setup(cfg, keywords=["data entry", "telecaller", "it support"], max_scrapes_per_domain=1)
    api = Api()
    collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    assert [p for p, _ in api.bodies()].count("/v2/scrape") == 1


def test_target_block_drops_domain(cfg, db, key):
    setup(cfg, keywords=["data entry", "telecaller"], domains=["naukri.com", "apna.co"])
    blocked = lambda body: ({"success": False, "error": "blocked by captcha", "data": {"metadata": {"statusCode": 403}}}
                            if "naukri" in body["url"] else Api().scrape(body))
    api = Api(scrape=blocked)
    collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    naukri_scrapes = [b for p, b in api.bodies() if p == "/v2/scrape" and "naukri" in b["url"]]
    naukri_searches = [b for p, b in api.bodies() if p == "/v2/search" and "naukri" in b["query"]]
    assert len(naukri_scrapes) == 1 and len(naukri_searches) == 1   # stopped after the first block
    assert any("apna" in b["url"] for p, b in api.bodies() if p == "/v2/scrape")  # other domain continues


@pytest.mark.parametrize("status", [401, 402, 403, 429])
def test_api_refusal_stops_source(cfg, db, key, status):
    setup(cfg, keywords=["data entry", "telecaller"], domains=["naukri.com", "apna.co"])
    api = Api(api_status=status)
    collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    assert len(api.api_calls()) == 1


def test_target_robots_respected(cfg, db, key):
    setup(cfg)
    api = Api(robots=lambda r: httpx.Response(200, text="User-agent: *\nDisallow: /data-entry-jobs-in-jaipur-2\n"))
    collect(cfg, db, fetcher_for(cfg, api), sources=["firecrawl_jobs"])
    assert [b["url"] for p, b in api.bodies() if p == "/v2/scrape"] == [LISTING]


def test_keywords_default_from_taxonomy(tcfg):
    tcfg.sources["firecrawl_jobs"] = SourceConfig(enabled=True, max_keywords=3)
    assert FirecrawlJobsAdapter(tcfg).keywords() == ["it support", "manual testing", "data entry"]
    tcfg.sources["firecrawl_jobs"] = SourceConfig(enabled=True, roles=["accounts_assistant"])
    assert FirecrawlJobsAdapter(tcfg).keywords() == ["accounts assistant"]


def test_dry_run_plans_but_sends_nothing(cfg, key):
    setup(cfg)
    api = Api()
    f = Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(api)), dry_run=True)
    collect(cfg, Database(":memory:"), f, sources=["firecrawl_jobs"])
    assert api.requests == [] and f.planned_urls == ["POST https://api.firecrawl.dev/v2/search site:naukri.com data entry jobs in Jaipur"]


def test_registered(cfg):
    assert REGISTRY["firecrawl_jobs"] is FirecrawlJobsAdapter and FirecrawlJobsAdapter.tos_restricted
