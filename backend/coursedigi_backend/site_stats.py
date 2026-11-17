"""The home page's numbers (courses, skills, job cities, job posts), computed from the data in the repository.

The live site asks GET /stats, but the free API host sleeps, so until it answers the page shows a snapshot built
into the website: web/src/data/site-stats.json. This module writes that file from the same data the API serves
(shared/ + scraper/exports/, loaded into an in-memory SQLite database), so the snapshot is always the real size of
the data. `coursedigi-backend site-stats` rewrites it; tests/test_site_stats.py fails when it is out of date.

Job posts are counted in the 30-day window that ends on the newest date in the job data (catalog.window_end), so
the number does not depend on the day the command runs.

The data is loaded the way the live API loads it: with the job-board sources listable (LIVE_LISTABLE_SOURCES), not
the code default. The two modes count job posts slightly differently (2026-11-17: 4,073 live vs 4,132 default), and
a snapshot built the other way made the home page's number jump when the API woke up. Keep this list equal to
COURSEDIGI_LISTABLE_SOURCES on the API host. .github/workflows/site-stats.yml rewrites the file on every push that
changes the data.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import os
from pathlib import Path
from typing import Any, Iterator

from .config import DEFAULT_LISTABLE_SOURCES, REPO_ROOT, DataPaths

SITE_STATS_FILE = REPO_ROOT / "web" / "src" / "data" / "site-stats.json"

# What the live API host lists (its COURSEDIGI_LISTABLE_SOURCES): the defaults plus the job boards.
LIVE_LISTABLE_SOURCES = DEFAULT_LISTABLE_SOURCES + (
    "naukri", "indeed", "shine", "apna", "firecrawl_jobs", "parallel_jobs",
)


@contextlib.contextmanager
def _listable_sources(sources: tuple[str, ...]) -> Iterator[None]:
    """Set COURSEDIGI_LISTABLE_SOURCES while loading (config.listable_sources() reads it at call time)."""
    key = "COURSEDIGI_LISTABLE_SOURCES"
    old = os.environ.get(key)
    os.environ[key] = ",".join(sources)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = old


def compute(paths: DataPaths | None = None) -> dict[str, Any]:
    from .db import make_engine, make_sessionmaker
    from .loader import load_all
    from .models import Base
    from .recommender import load_snapshot
    from .recommender.catalog import stats_json

    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = make_sessionmaker(engine)
    with factory() as s, _listable_sources(LIVE_LISTABLE_SOURCES):
        load_all(s, paths or DataPaths())
        s.commit()
        snap = load_snapshot(s)
    as_of = snap.jobs_through or dt.date.today()
    return {**stats_json(snap, as_of), "jobsAsOf": as_of.isoformat()}


def render(stats: dict[str, Any]) -> str:
    return json.dumps(stats, indent=2) + "\n"


def write(path: Path = SITE_STATS_FILE, paths: DataPaths | None = None) -> dict[str, Any]:
    stats = compute(paths)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(stats), encoding="utf-8")
    return stats
