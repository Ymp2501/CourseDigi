from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from coursedigi_backend.config import DataPaths
from coursedigi_backend.db import make_engine, make_sessionmaker
from coursedigi_backend.loader import load_all
from coursedigi_backend.models import Base
from coursedigi_backend.recommender import load_snapshot

FIX = Path(__file__).parent / "fixtures"


def fixture_paths(**over) -> DataPaths:
    base = dict(
        skills=FIX / "skills.yaml", roles=FIX / "roles.yaml", cities=FIX / "cities.json",
        curated_courses=FIX / "courses.yaml", exports_dir=FIX,
    )
    base.update(over)
    return DataPaths(**base)


@pytest.fixture
def factory() -> sessionmaker[Session]:
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    return make_sessionmaker(engine)


@pytest.fixture
def loaded(factory):
    with factory() as s:
        reports = load_all(s, fixture_paths())
        s.commit()
    return factory, reports


@pytest.fixture
def snap(loaded):
    factory, _ = loaded
    with factory() as s:
        return load_snapshot(s)


def base_answers(**over) -> dict:
    a = {
        "qualification": "class12", "skills": [], "english": "medium", "device": "shared_computer",
        "cityId": "jaipur", "relocation": "city", "hours": "5to10", "budget": "0", "interests": [],
    }
    a.update(over)
    return a
