"""The home page's numbers (courses, skills, job cities, job posts), computed from the data in the repository.

The live site asks GET /stats, but the free API host sleeps, so until it answers the page shows a snapshot built
into the website: web/src/data/site-stats.json. This module writes that file from the same data the API serves
(shared/ + scraper/exports/, loaded into an in-memory SQLite database), so the snapshot is always the real size of
the data. `coursedigi-backend site-stats` rewrites it; tests/test_site_stats.py fails when it is out of date.

Job posts are counted in the 30-day window that ends on the newest date in the job data (catalog.window_end), so
the number does not depend on the day the command runs.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from .config import REPO_ROOT, DataPaths

SITE_STATS_FILE = REPO_ROOT / "web" / "src" / "data" / "site-stats.json"


def compute(paths: DataPaths | None = None) -> dict[str, Any]:
    from .db import make_engine, make_sessionmaker
    from .loader import load_all
    from .models import Base
    from .recommender import load_snapshot
    from .recommender.catalog import stats_json

    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = make_sessionmaker(engine)
    with factory() as s:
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
