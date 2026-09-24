"""Firecrawl adapter: mapping, caps, no key -> zero requests, forbidden options never sent,
stop-on-block, target robots.txt, raw storage + idempotent re-parse. No real network."""
import json

import httpx
import pytest

from coursedigi_scraper.config import SourceConfig
from coursedigi_scraper.courses.firecrawl import FirecrawlAdapter, UnsafeRequest, assert_safe_body
from coursedigi_scraper.courses.pipeline import RAW_TABLE, collect_courses, parse_courses
from coursedigi_scraper.db import Database
from coursedigi_scraper.fetcher import Fetcher

from .conftest import COURSE_FIXTURES

KEY = "fc-test-key-123"
EXCEL = "https://www.coursera.org/learn/excel-basics-data-analysis-ibm"
CSF = "https://www.coursera.org/learn/customer-service-fundamentals"
BLOCKED = "https://www.coursera.org/learn/excel-intermediate"


def fx(name):
    return (COURSE_FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "fc.duckdb")
    yield d
    d.close()


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", KEY)


def setup(cfg, terms=("excel",), **overrides):
    opts = {"domains": ["coursera.org"], **overrides}
    cfg.courses.sources = {"firecrawl": SourceConfig(enabled=True, **opts)}
    cfg.courses.search_terms = list(terms)
    return cfg


class Api:
    """Fake api.firecrawl.dev + target robots.txt. Records every request."""

    def __init__(self, robots=lambda r: httpx.Response(404), scrape_map=None, api_status=200):
        self.requests: list[httpx.Request] = []
        self.robots = robots
        self.scrape_map = scrape_map or {EXCEL: "firecrawl_scrape_course.json", CSF: "firecrawl_scrape_course_usd.json",
                                         BLOCKED: "firecrawl_scrape_blocked.json"}
        self.api_status = api_status

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.requests.append(r)
        if r.url.path == "/robots.txt":
            return self.robots(r)
        assert r.url.host == "api.firecrawl.dev", f"unexpected host {r.url.host}"
        if self.api_status != 200:
            return httpx.Response(self.api_status, json={"success": False, "error": "Payment required"})
        body = json.loads(r.content)
        if r.url.path == "/v2/search":
            return httpx.Response(200, text=fx("firecrawl_search.json"), headers={"content-type": "application/json"})
        if r.url.path == "/v2/scrape":
            return httpx.Response(200, text=fx(self.scrape_map[body["url"]]), headers={"content-type": "application/json"})
        return httpx.Response(404)

    def api_calls(self):
        return [r for r in self.requests if r.url.host == "api.firecrawl.dev"]

    def bodies(self):
        return [(r.url.path, json.loads(r.content)) for r in self.api_calls()]


def fetcher_for(cfg, api, sleeps=None):
    return Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(api)),
                   sleep=(sleeps.append if sleeps is not None else (lambda s: None)))


def test_disabled_by_default_in_config(cfg):
    assert cfg.courses.sources["firecrawl"].enabled is False


def test_no_key_means_zero_requests(cfg, db, monkeypatch):
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    setup(cfg)
    api = Api()
    (res,) = collect_courses(cfg, db, fetcher_for(cfg, api))
    assert res.status == "skipped" and "FIRECRAWL_API_KEY" in res.message
    assert api.requests == []


def test_full_flow_mapping_credits_and_raw_first(cfg, db, key):
    setup(cfg)
    api = Api()
    (res,) = collect_courses(cfg, db, fetcher_for(cfg, api))
    paths = [p for p, _ in api.bodies()]
    # 1 search; 3 course URLs (article filtered by url_pattern, other domain dropped, #fragment stripped)
    assert paths == ["/v2/search", "/v2/scrape", "/v2/scrape", "/v2/scrape"]
    assert [b["url"] for p, b in api.bodies() if p == "/v2/scrape"] == [EXCEL, CSF, BLOCKED]
    assert res.status == "ok" and res.requests == 4
    assert "search=1 scrape=3" in res.message and "credits used: 13" in res.message
    assert "coursera.org" in res.message  # domain stopped after the blocked result

    # raw-first: every API response stored; scrape raws under the TARGET url, endpoint + domain in query
    raws = db.con.execute(f"SELECT url, query, body FROM {RAW_TABLE} ORDER BY url").fetchall()
    assert len(raws) == 4
    by_url = {u: json.loads(q) for u, q, _ in raws}
    assert by_url[EXCEL] == {"endpoint": "/v2/scrape", "domain": "coursera.org", "term": "excel"}
    assert any(u.startswith("https://api.firecrawl.dev/v2/search?q=site%3Acoursera.org") for u in by_url)
    assert all(KEY not in (u + q + b) for u, q, b in raws)  # the API key is never stored

    s1 = parse_courses(cfg, db)
    rows1 = [c.model_dump() for c in db.iter_courses()]
    s2 = parse_courses(cfg, db)
    assert s1.courses_kept == s2.courses_kept == 2 and rows1 == [c.model_dump() for c in db.iter_courses()]
    recs = {c.url: c for c in db.iter_courses()}
    ex = recs[EXCEL]
    assert ex.source == "firecrawl" and ex.id.startswith("firecrawl_") and ex.id.isascii()
    assert ex.title.en == "Excel Basics for Data Analysis" and ex.provider == "IBM (Coursera)"
    assert ex.recognition == "industry" and ex.level == 1 and ex.languages == ["en"]
    assert ex.total_hours == 12.0                      # 4 weeks x 3 h/week, both stated
    assert ex.cost_inr is None and ex.cost_note is None  # no price stated -> unknown
    assert ex.credential.en == "Shareable career certificate"
    assert "Skills: Data Cleansing, Spreadsheet, VLOOKUP" in ex.description
    assert ex.search_term == "excel" and ex.source_url == EXCEL
    assert "domain=coursera.org" in ex.notes and "subtitles: Hindi, Spanish" in ex.notes
    csf = recs[CSF]
    assert csf.cost_inr is None and "USD" in csf.cost_note.en    # never converted
    assert csf.total_hours is None and csf.languages is None     # range / nothing stated


def test_forbidden_options_are_never_sent(cfg, db, key):
    setup(cfg, terms=("excel", "tally"))
    api = Api()
    collect_courses(cfg, db, fetcher_for(cfg, api))
    assert api.api_calls()
    for r in api.api_calls():
        assert r.method == "POST" and r.url.path in ("/v2/search", "/v2/scrape")  # no crawl/map/extract/batch
        assert r.headers["Authorization"] == f"Bearer {KEY}"
        body = json.loads(r.content)
        text = json.dumps(body).lower()
        for forbidden in ('"actions"', '"profile"', '"headers"', '"location"', '"mobile"', "stealth", "enhanced"):
            assert forbidden not in text, forbidden
        if r.url.path == "/v2/scrape":
            assert body["proxy"] == "basic"          # explicit: the API default "auto" can escalate
            assert set(body) <= {"url", "formats", "onlyMainContent", "proxy", "maxAge", "blockAds", "timeout"}
            assert body["formats"][0]["type"] == "json" and "schema" in body["formats"][0]
        else:
            assert "scrapeOptions" not in body and body["query"].startswith("site:coursera.org ")


@pytest.mark.parametrize("bad", [
    {"url": "u", "formats": [], "proxy": "stealth"},
    {"url": "u", "formats": [], "proxy": "enhanced"},
    {"url": "u", "formats": [], "proxy": "auto"},
    {"url": "u", "formats": []},                                   # proxy missing -> API default "auto"
    {"url": "u", "formats": [], "proxy": "basic", "actions": [{"type": "click"}]},
    {"url": "u", "formats": [], "proxy": "basic", "profile": {"name": "x"}},
    {"url": "u", "formats": [], "proxy": "basic", "headers": {"Cookie": "a=b"}},
    {"url": "u", "formats": [], "proxy": "basic", "location": {"country": "US"}},
])
def test_assert_safe_body_rejects(bad):
    with pytest.raises(UnsafeRequest):
        assert_safe_body("scrape", bad)
    with pytest.raises(UnsafeRequest):
        assert_safe_body("search", {"query": "x", "scrapeOptions": {"proxy": "stealth"}})


def test_blocked_target_stops_only_that_domain(cfg, db, key):
    setup(cfg, terms=("excel", "tally"), domains=["coursera.org", "edx.org"])
    api = Api()
    (res,) = collect_courses(cfg, db, fetcher_for(cfg, api))
    searches = [b["query"] for p, b in api.bodies() if p == "/v2/search"]
    # coursera blocked during the first search's scrapes -> its second search is never sent;
    # edx searches still run (their results are coursera URLs, so nothing is scraped for edx)
    assert searches == ["site:coursera.org excel", "site:edx.org excel", "site:edx.org tally"]
    assert res.status == "ok" and "domains stopped" in res.message


def test_api_level_refusal_stops_source(cfg, db, key):
    setup(cfg, terms=("excel", "tally"))
    api = Api(api_status=402)
    (res,) = collect_courses(cfg, db, fetcher_for(cfg, api))
    assert res.status == "blocked" and res.requests == 1 and "402" in res.message and "credits" in res.message
    assert len(api.api_calls()) == 1


def test_caps_per_search_per_domain_and_global(cfg, db, key):
    setup(cfg, terms=("a", "b", "c"), scrape_per_search=1, max_scrapes_per_domain=2)
    api = Api(scrape_map={EXCEL: "firecrawl_scrape_course.json", CSF: "firecrawl_scrape_course_usd.json",
                          BLOCKED: "firecrawl_scrape_course.json"})
    collect_courses(cfg, db, fetcher_for(cfg, api))
    paths = [p for p, _ in api.bodies()]
    assert paths.count("/v2/scrape") == 2 and paths.count("/v2/search") == 3

    db.con.execute(f"DELETE FROM {RAW_TABLE}")
    setup(cfg, terms=("a", "b", "c"), max_requests=3)
    api = Api(scrape_map={EXCEL: "firecrawl_scrape_course.json", CSF: "firecrawl_scrape_course_usd.json",
                          BLOCKED: "firecrawl_scrape_course.json"})
    (res,) = collect_courses(cfg, db, fetcher_for(cfg, api))
    assert len(api.api_calls()) == 3 and "request cap 3" in res.message


@pytest.mark.parametrize("robots", [
    lambda r: httpx.Response(200, text="User-agent: *\nDisallow: /learn/\n"),
    lambda r: (_ for _ in ()).throw(httpx.ConnectError("CONNECT 403")),   # unreachable = disallow
])
def test_target_robots_checked_before_scrape(cfg, db, key, robots):
    setup(cfg)
    api = Api(robots=robots)
    (res,) = collect_courses(cfg, db, fetcher_for(cfg, api))
    assert [p for p, _ in api.bodies()] == ["/v2/search"]  # nothing sent to /v2/scrape
    assert any(r.url.host == "www.coursera.org" and r.url.path == "/robots.txt" for r in api.requests)
    assert "skipped by target robots.txt" in res.message


def test_pacing_and_dry_run(cfg, db, key):
    setup(cfg, min_delay_seconds=0.1, max_delay_seconds=0.2)
    sleeps: list[float] = []
    api = Api()
    fetcher = fetcher_for(cfg, api, sleeps)
    collect_courses(cfg, db, fetcher)
    assert fetcher.limiter.per_host["api.firecrawl.dev"] == (1.0, 1.0)  # 0.1-0.2 s requested -> clamped to 1 s
    assert sleeps and all(s >= 0.9 for s in sleeps if s > 0)

    setup(cfg, terms=("excel", "tally"))
    dry = Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("network"))),
                  dry_run=True)
    (res,) = collect_courses(cfg, Database(":memory:"), dry)
    assert res.status == "dry_run"
    assert dry.planned_urls == ["POST https://api.firecrawl.dev/v2/search site:coursera.org excel",
                                "POST https://api.firecrawl.dev/v2/search site:coursera.org tally"]


def test_parse_ignores_search_and_failed_scrapes(cfg):
    from coursedigi_scraper.models import RawResponse
    a = FirecrawlAdapter(cfg)
    q = json.dumps({"endpoint": "/v2/scrape", "domain": "coursera.org", "term": "excel"})
    blocked = RawResponse(source="firecrawl", url=BLOCKED, status=200, body=fx("firecrawl_scrape_blocked.json"), query=q)
    assert a.parse(blocked) == []
    search = RawResponse(source="firecrawl", url="https://api.firecrawl.dev/v2/search?q=x", status=200,
                         body=fx("firecrawl_search.json"),
                         query=json.dumps({"endpoint": "/v2/search", "domain": "coursera.org", "term": "x"}))
    assert a.parse(search) == []
