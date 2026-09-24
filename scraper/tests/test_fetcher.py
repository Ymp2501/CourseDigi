"""Fetcher, rate limiter and robots.txt handling - all via httpx.MockTransport (no network)."""
import random
import threading

import httpx
import pytest

from coursedigi_scraper.config import HttpConfig
from coursedigi_scraper.fetcher import Fetcher, FetchError, HostRateLimiter, RobotsDisallowed


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s

    def __call__(self):
        return self.now


def make_fetcher(handler, **cfg_kw):
    cfg = HttpConfig(min_delay_seconds=0, max_delay_seconds=0, backoff_base_seconds=1, contact_email="test@example.org",
                     **cfg_kw)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    sleeps: list[float] = []
    return Fetcher(cfg, client=client, sleep=sleeps.append, rng=random.Random(0)), sleeps


def test_robots_disallow_blocks_fetch():
    seen = []

    def handler(req):
        seen.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private\n")
        return httpx.Response(200, text="ok")

    f, _ = make_fetcher(handler)
    assert f.get("https://ex.com/public", source="t").status == 200
    with pytest.raises(RobotsDisallowed):
        f.get("https://ex.com/private/1", source="t")
    assert seen.count("/robots.txt") == 1  # cached per host
    assert "/private/1" not in seen


def test_robots_missing_allows_and_error_disallows():
    def handler(req):
        if req.url.host == "nobots.com" and req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.host == "broken.com" and req.url.path == "/robots.txt":
            return httpx.Response(503)
        return httpx.Response(200, text="ok")

    f, _ = make_fetcher(handler, max_retries=0)
    assert f.get("https://nobots.com/x", source="t").status == 200
    with pytest.raises(RobotsDisallowed):
        f.get("https://broken.com/x", source="t")


def test_robots_can_be_turned_off():
    def handler(req):
        assert req.url.path != "/robots.txt"
        return httpx.Response(200, text="ok")

    f, _ = make_fetcher(handler, respect_robots=False)
    assert f.get("https://ex.com/x", source="t").status == 200


def test_user_agent_is_honest():
    agents = []

    def handler(req):
        agents.append(req.headers["user-agent"])
        return httpx.Response(200, text="ok")

    f, _ = make_fetcher(handler, respect_robots=False)
    f.get("https://ex.com/x", source="t")
    assert agents[0].startswith("CourseDigiResearchBot/0.1") and "test@example.org" in agents[0]


def test_backoff_on_429_then_success_honours_retry_after():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        if calls["n"] == 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"jobs": []})

    f, sleeps = make_fetcher(handler, respect_robots=False)
    raw = f.get("https://api.ex.com/jobs", source="t", query="q", city="Jaipur")
    assert raw.status == 200 and raw.query == "q" and raw.city == "Jaipur"
    assert sleeps[0] == 7  # Retry-After
    assert 2 <= sleeps[1] <= 3  # base 1 * 2**1 + jitter
    assert raw.content_hash and raw.id


def test_retries_exhausted_returns_last_response():
    f, sleeps = make_fetcher(lambda req: httpx.Response(500), respect_robots=False, max_retries=2)
    raw = f.get("https://ex.com/x", source="t")
    assert raw.status == 500 and len(sleeps) == 2


def test_network_errors_raise_fetch_error():
    def handler(req):
        raise httpx.ConnectError("boom")

    f, _ = make_fetcher(handler, respect_robots=False, max_retries=1)
    with pytest.raises(FetchError):
        f.get("https://ex.com/x", source="t")


def test_dry_run_makes_no_requests():
    def handler(req):
        raise AssertionError("network used in dry run")

    f = Fetcher(HttpConfig(), client=httpx.Client(transport=httpx.MockTransport(handler)), dry_run=True)
    assert f.get("https://ex.com/x", source="t") is None


def test_params_are_part_of_stored_url():
    f, _ = make_fetcher(lambda req: httpx.Response(200, text="{}"), respect_robots=False)
    raw = f.get("https://ex.com/search", source="t", params={"keyword": "data entry", "pageNo": 1})
    assert raw.url == "https://ex.com/search?keyword=data+entry&pageNo=1"


def test_rate_limiter_spaces_requests_per_host():
    clock = FakeClock()
    lim = HostRateLimiter(3, 5, sleep=clock.sleep, clock=clock, rng=random.Random(1))
    for _ in range(3):
        with lim.acquire("a.com"):
            pass
    with lim.acquire("b.com"):  # another host is not delayed
        pass
    assert len(clock.sleeps) == 2 and all(3 <= s <= 5 for s in clock.sleeps)


def test_rate_limiter_per_host_override():
    clock = FakeClock()
    lim = HostRateLimiter(3, 5, per_host={"slow.gov.in": (10, 10)}, sleep=clock.sleep, clock=clock)
    with lim.acquire("slow.gov.in"):
        pass
    with lim.acquire("slow.gov.in"):
        pass
    assert clock.sleeps == [10]


def test_rate_limiter_never_overlaps_same_host():
    lim = HostRateLimiter(0, 0)
    active, max_active = [0], [0]
    guard = threading.Lock()

    def work():
        with lim.acquire("same.com"):
            with guard:
                active[0] += 1
                max_active[0] = max(max_active[0], active[0])
            threading.Event().wait(0.01)
            with guard:
                active[0] -= 1

    threads = [threading.Thread(target=work) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert max_active[0] == 1


def test_unreachable_host_is_a_fetch_error_not_a_robots_block():
    calls = []

    def handler(req):
        calls.append(req.url.path)
        raise httpx.ProxyError("403 Forbidden")

    f, _ = make_fetcher(handler, max_retries=0)
    for _ in range(2):
        with pytest.raises(FetchError, match="unreachable"):
            f.get("https://blocked.example/x", source="t")
    assert calls == ["/robots.txt"]  # robots failure is cached; the page itself is never requested
