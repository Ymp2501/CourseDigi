"""Runs only against a real MySQL 8 when COURSEDIGI_TEST_MYSQL_URL is set, e.g.
COURSEDIGI_TEST_MYSQL_URL='mysql+pymysql://coursedigi:coursedigi@127.0.0.1:3306/coursedigi_test?charset=utf8mb4'
The database is migrated down to empty at the end. Never point it at a database you care about.
"""
from __future__ import annotations

import os

import pytest
from sqlalchemy import func, select, text

from coursedigi_backend import models as m
from coursedigi_backend.db import make_engine, make_sessionmaker
from coursedigi_backend.loader import load_all
from coursedigi_backend.migrate import downgrade, upgrade
from coursedigi_backend.recommender import load_snapshot, recommend

from conftest import base_answers, fixture_paths

URL = os.environ.get("COURSEDIGI_TEST_MYSQL_URL")
pytestmark = [pytest.mark.mysql, pytest.mark.skipif(not URL, reason="COURSEDIGI_TEST_MYSQL_URL not set")]


def test_mysql_migrate_load_twice_recommend():
    downgrade(URL, "base")
    upgrade(URL)
    engine = make_engine(URL)
    factory = make_sessionmaker(engine)
    try:
        with engine.connect() as c:
            rows = c.execute(
                text("SELECT table_name, engine, table_collation FROM information_schema.tables WHERE table_schema = DATABASE()")
            ).all()
            assert rows and all(r[1] == "InnoDB" and r[2] == "utf8mb4_0900_ai_ci" for r in rows)
        for _ in range(2):  # idempotent upserts via INSERT ... ON DUPLICATE KEY UPDATE
            with factory() as s:
                load_all(s, fixture_paths())
                s.commit()
        with factory() as s:
            assert s.scalar(select(func.count()).select_from(m.Course)) == 21
            assert s.scalar(select(func.count()).select_from(m.SkillDemand)) == 7
            assert s.get(m.City, "bhilwara").name_hi == "भीलवाड़ा"  # Devanagari round trip
            assert s.get(m.Course, "excel_free_en").origin == "curated:courses.yaml"
            snap = load_snapshot(s)
        out = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="5000"), "accounts_assistant")
        assert out["totalCostInr"] == 3000 and out["roles"][0]["demand"]["hi"].startswith("जयपुर")
    finally:
        engine.dispose()
        downgrade(URL, "base")
