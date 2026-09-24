"""Integration smoke over the REAL shared/ data (skipped until those files exist).

Loads shared/taxonomy/*.yaml, shared/reference/cities.json, shared/curated/*.yaml and any
scraper exports into in-memory SQLite, then checks every persona gets a web-shaped Roadmap.
"""
from __future__ import annotations

import pytest

from coursedigi_backend.examples import PERSONAS, build_snapshot, shared_data_ready, shared_paths
from coursedigi_backend.recommender import recommend

from ts_shapes import TsTypes

pytestmark = pytest.mark.skipif(not shared_data_ready(), reason="shared/ taxonomy, cities or curated courses not present yet")


@pytest.fixture(scope="module")
def shared():
    return build_snapshot(shared_paths())


def test_shared_files_load(shared):
    snap, reports = shared
    for r in reports:
        if r.kind in ("skills", "roles", "cities", "courses_curated"):
            assert not r.missing and r.rows_loaded > 0, r.summary()
    assert snap.roles and snap.courses and snap.cities


@pytest.mark.parametrize("name", sorted(PERSONAS))
def test_personas_on_shared_data(shared, name):
    snap, _ = shared
    answers = dict(PERSONAS[name]["answers"])
    if answers["cityId"] not in snap.cities:
        pytest.fail(f"persona city {answers['cityId']!r} missing from shared/reference/cities.json")
    out = recommend(snap, answers)
    errs = TsTypes().check(out, "Roadmap")
    assert not errs, errs[:10]
