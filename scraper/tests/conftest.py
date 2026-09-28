"""Shared test helpers. No test touches the network."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from coursedigi_scraper.config import AppConfig, SourceConfig, load_config
from coursedigi_scraper.models import RawResponse

FIXTURES = Path(__file__).parent / "fixtures"
CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"
FETCHED_AT = datetime(2026, 9, 24, 6, 0, 0)

# URLs matching the fake boards configured in `cfg` below.
GREENHOUSE_URL = "https://boards-api.greenhouse.io/v1/boards/examplecorp/jobs?content=true"
LEVER_URL = "https://api.lever.co/v0/postings/samplelever?mode=json"
ASHBY_URL = "https://api.ashbyhq.com/posting-api/job-board/sampleashby?includeCompensation=true"
SCHEMA_URL = "https://careers.example-retail.in/jobs"


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def make_raw(source: str, fixture: str, url: str, city: str | None = None, query: str | None = None,
             fetched_at: datetime = FETCHED_AT, status: int = 200) -> RawResponse:
    ctype = "application/json" if fixture.endswith(".json") else "text/html; charset=utf-8"
    return RawResponse(source=source, url=url, status=status, content_type=ctype, body=fixture_text(fixture),
                       city=city, query=query, fetched_at=fetched_at)


@pytest.fixture
def cfg() -> AppConfig:
    """The real config.yaml, with sources pointed at the fake fixture boards."""
    c = load_config(CONFIG_PATH)
    c.sources["greenhouse"] = SourceConfig(enabled=True, boards=[{"token": "examplecorp", "company": "ExampleCorp"}])
    c.sources["lever"] = SourceConfig(enabled=True, companies=[{"token": "samplelever", "company": "Sample Lever Co"}])
    c.sources["ashby"] = SourceConfig(enabled=True, boards=[{"token": "sampleashby", "company": "Sample Ashby Co"}])
    c.sources["schema_org"] = SourceConfig(enabled=True, pages=[{"url": SCHEMA_URL, "company": "Example Retail"}])
    c.http.min_delay_seconds = c.http.max_delay_seconds = 0.0
    c.http.per_host_delay = {}
    c.http.backoff_base_seconds = 0.01
    # Fixture postings span months; tests that need a window set it explicitly.
    c.demand.window_days = None
    # Fixtures treat Mumbai/Bengaluru etc. as "other cities"; keep tests on the original two.
    c.cities = [x for x in c.cities if x.name in ("Jaipur", "Lucknow")]
    # Tests exercise the listing filter itself, independent of the owner's current choice in config.yaml.
    from coursedigi_scraper.config import DEFAULT_LISTABLE_SOURCES
    c.exports.listable_sources = list(DEFAULT_LISTABLE_SOURCES)
    return c


# ---------------------------------------------------------------- courses / tagging ----

COURSE_FIXTURES = FIXTURES / "courses"
TAXONOMY_DIR = FIXTURES / "taxonomy"      # small test taxonomy - never the real shared/ files
REFERENCE_DIR = FIXTURES / "reference"


def make_course_raw(source: str, fixture: str, url: str, query: str | None = None,
                    fetched_at: datetime = FETCHED_AT, status: int = 200) -> RawResponse:
    ctype = "application/json" if fixture.endswith(".json") else "text/html; charset=utf-8"
    return RawResponse(source=source, url=url, status=status, content_type=ctype,
                       body=(COURSE_FIXTURES / fixture).read_text(encoding="utf-8"), query=query, fetched_at=fetched_at)


@pytest.fixture
def tcfg(cfg) -> AppConfig:
    """`cfg` pointed at the test taxonomy + cities fixtures."""
    cfg.taxonomy_dir = str(TAXONOMY_DIR)
    cfg.reference_dir = str(REFERENCE_DIR)
    return cfg
