"""The home page's built-in numbers (web/src/data/site-stats.json) must match the data in the repository."""
from __future__ import annotations

import json

import pytest

from coursedigi_backend.config import DataPaths
from coursedigi_backend.site_stats import SITE_STATS_FILE, compute


def test_site_stats_file_matches_the_data():
    paths = DataPaths()
    if not (paths.skills.exists() and paths.curated.exists()):
        pytest.skip("shared/ data not available")
    expected = compute(paths)
    assert SITE_STATS_FILE.exists(), "missing web/src/data/site-stats.json: run `coursedigi-backend site-stats`"
    got = json.loads(SITE_STATS_FILE.read_text(encoding="utf-8"))
    assert got == expected, (
        "web/src/data/site-stats.json is out of date with shared/ and scraper/exports/: "
        "run `.venv/bin/coursedigi-backend site-stats` and commit the file"
    )
