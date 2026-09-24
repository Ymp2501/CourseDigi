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


def test_trade_personas_on_shared_data(shared):
    """The trade / branch answer steers ITI and diploma holders to roles that use it."""
    snap, _ = shared
    iti = recommend(snap, PERSONAS["iti_electrician_jaipur"]["answers"])
    assert iti["roles"][0]["roleId"] == "electrician"
    assert "ITI electrician training" in iti["roles"][0]["reason"]["en"]
    dip = recommend(snap, PERSONAS["diploma_mechanical_lucknow"]["answers"])
    top = dip["roles"][0]
    assert top["roleId"] != "electrician"
    assert "mechanical" in snap.roles[top["roleId"]].preferred_trades
    assert "It uses your mechanical diploma." in top["reason"]["en"]
    # every role in roles.yaml that lists trades uses known ids (validate.py checks the file too)
    from coursedigi_backend.recommender.config import TRADES

    assert all(set(r.preferred_trades) <= TRADES for r in snap.roles.values())


# ------------------------------------------------------------------ path-length regressions (real data)


def _sitapur(**over):
    return {**PERSONAS["class12_girl_sitapur_phone"]["answers"], **over}


def test_sitapur_telecaller_path_is_short(shared):
    snap, _ = shared
    out = recommend(snap, _sitapur(), "telecaller")
    assert out["selectedRoleId"] == "telecaller"
    assert out["totalWeeks"] <= 12, out["totalWeeks"]
    assert sum(s["course"]["totalHours"] for s in out["steps"]) <= 100
    ids = step_ids = [s["course"]["id"] for s in out["steps"]]
    assert "pmkvy_crm_domestic_voice" not in ids  # 300 h full-time centre course, she has 5-10 h a week
    for cid in step_ids:
        c = snap.courses[cid]
        assert not (c.mode == "in_person" and c.total_hours > 60)
    assert any("full-time at a training centre" in n["en"] for n in out["notes"])


def test_sitapur_with_fulltime_hours_can_take_centre_course(shared):
    snap, _ = shared
    out = recommend(snap, _sitapur(hours="20plus"), "telecaller")
    step = next(s for s in out["steps"] if s["course"]["id"] == "pmkvy_crm_domestic_voice")
    assert step["weeks"] == 12  # 300 h on the centre's 25 h/week timetable, not the learner's hours
    assert any("training centre, usually full-time" in n["en"] for n in out["notes"])


def test_trade_roles_keep_centre_courses_for_fulltime_learners(shared):
    """Trade roles whose skills only a full-time centre course teaches: available with 20+ h/week,
    excluded (with the full-time note) at 5-10 h/week."""
    from coursedigi_backend.recommender.config import RecConfig

    snap, _ = shared
    cfg = RecConfig()
    trade_roles = [r for r in snap.roles.values() if cfg.field_training_class.get(r.field) == "trade"]
    base = {"qualification": "iti", "skills": [], "english": "medium", "device": "shared_computer", "cityId": "lucknow",
            "relocation": "state", "budget": "5000", "interests": ["field"]}
    found = 0
    for r in trade_roles:
        full = recommend(snap, {**base, "hours": "20plus"}, r.id)
        if full["selectedRoleId"] != r.id:
            continue
        centre = [s for s in full["steps"] if snap.courses[s["course"]["id"]].mode == "in_person"
                  and s["course"]["totalHours"] > cfg.fulltime_exclude_hours]
        if not centre:
            continue
        found += 1
        part = recommend(snap, {**base, "hours": "5to10"}, r.id)
        part_ids = {s["course"]["id"] for s in part["steps"]}
        assert not part_ids & {s["course"]["id"] for s in centre}, r.id
        if part["selectedRoleId"] == r.id:
            assert any("full-time at a training centre" in n["en"] for n in part["notes"]) or part["steps"], r.id
    assert found >= 3, f"only {found} trade roles use a full-time centre course at 20+ h/week"


@pytest.mark.parametrize("name", sorted(PERSONAS))
def test_persona_paths_respect_budget_or_explain(shared, name):
    from coursedigi_backend.recommender.config import RecConfig
    from coursedigi_backend.recommender.engine import max_training_hours

    snap, _ = shared
    out = recommend(snap, PERSONAS[name]["answers"])
    if not out["selectedRoleId"]:
        return
    hours = sum(s["course"]["totalHours"] for s in out["steps"])
    budget = max_training_hours(snap.roles[out["selectedRoleId"]], RecConfig())
    assert hours <= budget or any("longer than usual" in n["en"] for n in out["notes"])
