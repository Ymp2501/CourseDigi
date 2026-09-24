"""Course collection safety: opt-in defaults, credentials, robots, stop-on-block, no retries,
request cap, >= 10 s spacing, and the ordinary enabled-source pipeline. No real network."""
import base64

import httpx
import pytest

from coursedigi_scraper.config import SourceConfig
from coursedigi_scraper.courses.pipeline import RAW_TABLE, RUNS_TABLE, collect_courses, parse_courses
from coursedigi_scraper.db import Database
from coursedigi_scraper.fetcher import Fetcher

from .conftest import COURSE_FIXTURES


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "courses.duckdb")
    yield d
    d.close()


@pytest.fixture(autouse=True)
def no_api_creds(monkeypatch):
    for k in ("EDX_CLIENT_ID", "EDX_CLIENT_SECRET", "UDEMY_CLIENT_ID", "UDEMY_CLIENT_SECRET"):
        monkeypatch.delenv(k, raising=False)


class Recorder:
    """MockTransport handler that records every request and answers from a routing function."""

    def __init__(self, route):
        self.route, self.requests = route, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.route(request)

    def paths(self, host=None):
        return [r.url.path for r in self.requests if host is None or r.url.host == host]


def make_fetcher(cfg, route, sleeps=None):
    rec = Recorder(route)
    sleep = (lambda s: sleeps.append(s)) if sleeps is not None else (lambda s: None)
    return Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(rec)), sleep=sleep), rec


def only(cfg, *names, **overrides):
    """Enable exactly these course sources (others removed) with optional config overrides."""
    keep = {n: cfg.courses.sources[n] for n in names}
    for n in names:
        extra = {**(keep[n].model_extra or {}), **overrides}
        keep[n] = SourceConfig(enabled=True, **extra)
    cfg.courses.sources = keep
    cfg.courses.search_terms = ["excel", "tally", "customer service"]
    return cfg


def json_ok(fixture):
    return httpx.Response(200, text=(COURSE_FIXTURES / fixture).read_text(), headers={"content-type": "application/json"})


# ------------------------------------------------------------ defaults / creds ----

def test_opt_in_sources_disabled_by_default_and_never_contacted(cfg, db):
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(500))
    cfg.courses.sources = {k: v for k, v in cfg.courses.sources.items() if k in ("coursera", "edx", "udemy")}
    results = {r.source: r for r in collect_courses(cfg, db, fetcher)}
    for name in ("coursera", "edx", "udemy"):
        assert results[name].status == "disabled" and "opt-in" in results[name].message
    assert rec.requests == []
    assert db.con.execute(f"SELECT COUNT(*) FROM {RUNS_TABLE} WHERE status='disabled'").fetchone()[0] == 3


@pytest.mark.parametrize("name", ["edx", "udemy"])
def test_credential_adapters_do_nothing_without_env(cfg, db, name):
    only(cfg, name)
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(200, text="{}"))
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "skipped" and "no credentials" in res.message
    assert rec.requests == []  # not even robots.txt


# ------------------------------------------------------------------ robots ----

def test_opt_in_refuses_when_robots_disallows_even_if_respect_robots_off(cfg, db):
    only(cfg, "coursera")
    cfg.http.respect_robots = False  # global switch off - opt-in sources still obey robots.txt
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(200, text="User-agent: *\nDisallow: /api/\n")
                                if r.url.path == "/robots.txt" else json_ok("coursera_search.json"))
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "robots_disallowed"
    assert rec.paths() == ["/robots.txt"]
    assert db.count(RAW_TABLE) == 0


def test_opt_in_unreadable_robots_counts_as_disallow(cfg, db):
    only(cfg, "coursera")
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(503) if r.url.path == "/robots.txt"
                                else json_ok("coursera_search.json"))
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "robots_disallowed" and rec.paths() == ["/robots.txt"]


# ------------------------------------------------------------ stop on block ----

@pytest.mark.parametrize("status", [403, 429])
def test_opt_in_stops_on_first_403_or_429_without_retry(cfg, db, status):
    only(cfg, "coursera")
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(404) if r.url.path == "/robots.txt"
                                else httpx.Response(status, text="{}", headers={"Retry-After": "1"}))
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "blocked" and res.requests == 1
    assert rec.paths("api.coursera.org").count("/api/courses.v1") == 1  # no retry, no further terms
    assert db.count(RAW_TABLE) == 1  # the blocking response itself is kept (raw-first)


def test_opt_in_stops_on_cloudflare_challenge_page(cfg, db, monkeypatch):
    monkeypatch.setenv("UDEMY_CLIENT_ID", "id123")
    monkeypatch.setenv("UDEMY_CLIENT_SECRET", "s3cret")
    only(cfg, "udemy")
    challenge = (COURSE_FIXTURES / "cloudflare_challenge.html").read_text()
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(404) if r.url.path == "/robots.txt"
                                else httpx.Response(200, text=challenge, headers={"content-type": "text/html"}))
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "blocked" and res.requests == 1
    api_calls = [r for r in rec.requests if r.url.path.startswith("/api-2.0/")]
    assert len(api_calls) == 1
    # credentials were sent as Basic auth but never stored
    assert api_calls[0].headers["Authorization"] == "Basic " + base64.b64encode(b"id123:s3cret").decode()
    body, url = db.con.execute(f"SELECT body, url FROM {RAW_TABLE}").fetchone()
    assert "s3cret" not in body and "s3cret" not in url and "id123" not in url


def test_html_where_json_expected_counts_as_block(cfg, db):
    only(cfg, "coursera")
    fetcher, _ = make_fetcher(cfg, lambda r: httpx.Response(404) if r.url.path == "/robots.txt"
                              else httpx.Response(200, text="<html><body>Please sign in</body></html>",
                                                  headers={"content-type": "text/html"}))
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "blocked"


def test_opt_in_server_error_is_not_retried_and_stops(cfg, db):
    only(cfg, "coursera")
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(404) if r.url.path == "/robots.txt"
                                else httpx.Response(502, text="bad gateway"))
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "failed" and rec.paths("api.coursera.org").count("/api/courses.v1") == 1


# --------------------------------------------------------------- cap + delay ----

def test_opt_in_request_cap_and_min_spacing(cfg, db):
    only(cfg, "coursera", max_requests=2)
    sleeps: list[float] = []
    fetcher, rec = make_fetcher(cfg, lambda r: httpx.Response(404) if r.url.path == "/robots.txt"
                                else json_ok("coursera_search.json"), sleeps=sleeps)
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "capped" and res.requests == 2 and "cap 2" in res.message
    assert rec.paths("api.coursera.org").count("/api/courses.v1") == 2  # 3 terms planned, 2 made
    lo, hi = fetcher.limiter.per_host["api.coursera.org"]
    assert lo >= 10.0 and hi >= lo
    # robots + 2 API calls on one host -> two waits, each >= 10 s minus the tiny real elapsed time
    assert len(sleeps) == 2 and all(s >= 9.9 for s in sleeps)


def test_opt_in_default_cap_is_50_and_config_cannot_go_faster(cfg):
    from coursedigi_scraper.courses.coursera import CourseraAdapter
    from coursedigi_scraper.courses.pipeline import apply_opt_in_politeness
    cfg.courses.sources["coursera"] = SourceConfig(enabled=True, min_delay_seconds=1, max_delay_seconds=2)
    a = CourseraAdapter(cfg, cfg.courses.sources["coursera"])
    assert a.max_requests() == 50
    fetcher, _ = make_fetcher(cfg, lambda r: httpx.Response(404))
    assert apply_opt_in_politeness(a, fetcher, cfg) == (10.0, 15.0)


def test_edx_token_refused_stops_source(cfg, db, monkeypatch):
    monkeypatch.setenv("EDX_CLIENT_ID", "cid")
    monkeypatch.setenv("EDX_CLIENT_SECRET", "topsecret")
    only(cfg, "edx")

    def route(r):
        if r.url.path == "/robots.txt":
            return httpx.Response(404)
        if r.method == "POST":
            return httpx.Response(401, text='{"error": "invalid_client"}')
        return json_ok("edx_courses.json")

    fetcher, rec = make_fetcher(cfg, route)
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.status == "blocked" and "token" in res.message
    assert [r.method for r in rec.requests if r.url.path != "/robots.txt"] == ["POST"]
    assert db.count(RAW_TABLE) == 0


def test_edx_with_token_fetches_and_parses(cfg, db, monkeypatch):
    monkeypatch.setenv("EDX_CLIENT_ID", "cid")
    monkeypatch.setenv("EDX_CLIENT_SECRET", "topsecret")
    only(cfg, "edx", max_requests=1)

    def route(r):
        if r.url.path == "/robots.txt":
            return httpx.Response(404)
        if r.method == "POST":
            return httpx.Response(200, json={"access_token": "tok-abc", "token_type": "JWT"})
        assert r.headers["Authorization"] == "JWT tok-abc"
        return json_ok("edx_courses.json")

    fetcher, _ = make_fetcher(cfg, route)
    (res,) = collect_courses(cfg, db, fetcher)
    assert res.requests == 1 and res.raw_new == 1
    assert "tok-abc" not in db.con.execute(f"SELECT body || url FROM {RAW_TABLE}").fetchone()[0]
    assert parse_courses(cfg, db).courses_kept == 2


# ------------------------------------------------------ ordinary enabled sources ----

def test_enabled_sources_collect_parse_and_blocked_source_is_skipped(cfg, db):
    only(cfg, "microsoft_learn", "nptel", "swayam")
    cfg.courses.sources["microsoft_learn"] = SourceConfig(enabled=True, locales=["en-us"], filters=[{"product": "excel"}])

    def route(r):
        if r.url.path == "/robots.txt":
            return httpx.Response(404)
        if r.url.host == "learn.microsoft.com":
            return json_ok("microsoft_learn_catalog.json")
        if r.url.host == "nptel.ac.in":
            return httpx.Response(200, text=(COURSE_FIXTURES / "nptel_courses.html").read_text(),
                                  headers={"content-type": "text/html"})
        return httpx.Response(403, text="<html>Access Denied</html>", headers={"content-type": "text/html"})

    fetcher, rec = make_fetcher(cfg, route)
    results = {r.source: r for r in collect_courses(cfg, db, fetcher)}
    assert results["microsoft_learn"].status == "ok" and results["microsoft_learn"].requests == 1
    assert results["nptel"].status == "ok" and results["nptel"].requests == 3  # one per search term
    assert results["nptel"].raw_new == 3  # same body, different URLs -> three raw rows
    assert results["swayam"].status == "blocked" and results["swayam"].requests == 1
    assert all(r.headers["User-Agent"].startswith("CourseDigiResearchBot") for r in rec.requests)
    s = parse_courses(cfg, db)
    assert s.courses_kept == 5  # 3 MS Learn + 2 NPTEL (swayam's 403 page parses to nothing)


def test_dry_run_makes_no_requests(cfg, db):
    only(cfg, "nptel")
    rec_fetcher = Fetcher(cfg.http, client=httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("network"))),
                          dry_run=True)
    (res,) = collect_courses(cfg, db, rec_fetcher)
    assert res.status == "dry_run" and len(rec_fetcher.planned_urls) == 3
    assert db.count(RAW_TABLE) == 0
