"""Cost detail (CONTRACT §3): how a paid course's TOTAL cost_inr is made up — loader, course JSON, admin edits,
and the real shared/ data (every paid course states it)."""
from __future__ import annotations

import pytest
import yaml
from sqlalchemy import select

from coursedigi_backend.cost_detail import cost_json, parse_lenient
from coursedigi_backend.examples import shared_data_ready, shared_paths
from coursedigi_backend.models import Course
from coursedigi_backend.recommender import recommend

from conftest import base_answers
from ts_shapes import TsTypes


def test_parse_lenient_subscription_ok():
    raw = {"cost_type": "subscription", "cost_estimate": True, "monthly_inr": 4100, "months": [3, 6],
           "free_trial_days": 7, "financial_aid": True, "audit_free": True}
    values, warns = parse_lenient(raw, 16400)
    assert warns == []
    assert values["months"] == [3, 6] and values["monthly_inr"] == 4100 and values["cost_type"] == "subscription"


def test_parse_lenient_drops_bad_or_inapplicable_values():
    # free course: nothing kept
    values, warns = parse_lenient({"cost_type": "one_time", "cost_estimate": True}, 0)
    assert all(v is None for v in values.values()) and warns
    # unknown cost (null) behaves the same
    values, _ = parse_lenient({"audit_free": True}, None)
    assert values["audit_free"] is None
    # bad enum / types
    values, warns = parse_lenient({"cost_type": "weekly", "cost_estimate": "yes", "months": [6, 3]}, 1000)
    assert values["cost_type"] is None and values["cost_estimate"] is None and values["months"] is None
    assert len(warns) >= 3
    # subscription keys on a one-time course are dropped; a total that does not match is reported
    values, warns = parse_lenient({"cost_type": "one_time", "monthly_inr": 500}, 1000)
    assert values["monthly_inr"] is None and any("only applies" in w for w in warns)
    _, warns = parse_lenient({"cost_type": "subscription", "monthly_inr": 1000, "months": [1, 2]}, 9000)
    assert any("not monthly price x months" in w for w in warns)
    _, warns = parse_lenient({"cost_type": "per_year", "yearly_inr": 4000, "years": 2}, 8000)
    assert warns == []


def test_cost_json_only_for_paid_courses():
    class C:
        cost_inr = 0
        cost_type = cost_estimate = monthly_inr = months = yearly_inr = years = free_trial_days = financial_aid = audit_free = None
    assert cost_json(C) == {}
    C.cost_inr = 500
    assert cost_json(C) == {"costType": "one_time", "costEstimate": False}  # defaults for a paid course
    C.cost_type, C.yearly_inr, C.years, C.monthly_inr = "per_year", 250, 2, 99
    assert cost_json(C) == {"costType": "per_year", "costEstimate": False, "yearlyInr": 250, "years": 2}  # monthly ignored


def test_loader_stores_cost_detail(loaded):
    factory, _ = loaded
    with factory() as s:
        c = s.get(Course, "testing_paid")
        assert (c.cost_type, c.cost_estimate, c.monthly_inr, c.months, c.free_trial_days, c.financial_aid, c.audit_free) == (
            "subscription", True, 1000, [2, 3], 7, True, True)
        free = s.scalars(select(Course).where(Course.cost_inr == 0)).first()
        assert free.cost_type is None and free.cost_estimate is None


def test_roadmap_course_json_has_cost_detail(snap):
    a = base_answers(qualification="engineering", english="high", device="own_computer", budget="5000")
    out = recommend(snap, a, "qa_tester")
    course = next(s["course"] for s in out["steps"] if s["course"]["id"] == "testing_paid")
    assert course["costInr"] == 2000
    assert course["costType"] == "subscription" and course["costEstimate"] is True
    assert course["monthlyInr"] == 1000 and course["months"] == [2, 3]
    assert course["freeTrialDays"] == 7 and course["financialAid"] is True and course["auditFree"] is True
    assert not TsTypes().check(out, "Roadmap")
    for step in out["steps"]:
        assert ("costType" in step["course"]) == (step["course"]["costInr"] > 0)


def test_field_course_json_has_cost_detail(snap):
    from coursedigi_backend.recommender.catalog import field_courses_json

    import dataclasses

    # the fixture's paid courses have no field: list testing_paid under it_support for this check
    snap.courses["testing_paid"] = dataclasses.replace(snap.courses["testing_paid"], fields=("it_support",))
    page = field_courses_json(snap, "it_support")
    assert any(c["costInr"] > 0 for c in page["courses"])
    for c in page["courses"]:
        assert ("costType" in c) == (c["costInr"] > 0)


# ------------------------------------------------------------------ admin


@pytest.fixture
def admin_client(loaded):
    from fastapi.testclient import TestClient

    from coursedigi_backend.api import create_app
    from test_admin import add_admin, login, settings

    factory, _ = loaded
    add_admin(factory)
    c = TestClient(create_app(session_factory=factory, origins=["http://localhost:5173"], admin_settings=settings()))
    assert login(c).status_code == 200
    return c


def test_admin_edit_cost_detail(admin_client):
    from test_admin import H

    c = admin_client
    ok = c.patch("/admin/api/courses/testing_paid", json={"months": [2, 4], "free_trial_days": 14}, headers=H)
    assert ok.status_code == 200, ok.text
    assert ok.json()["course"]["months"] == [2, 4]
    bad = c.patch("/admin/api/courses/testing_paid", json={"monthly_inr": 5000}, headers=H)
    assert bad.status_code == 422 and "cost_inr" in bad.json()["errors"]  # 2000 is not 5000 x 2-4
    bad = c.patch("/admin/api/courses/testing_paid", json={"cost_type": "weekly"}, headers=H)
    assert bad.status_code == 422 and "cost_type" in bad.json()["errors"]
    bad = c.patch("/admin/api/courses/testing_paid", json={"months": [5, 1]}, headers=H)
    assert bad.status_code == 422 and "months" in bad.json()["errors"]
    # making it free clears the breakdown
    free = c.patch("/admin/api/courses/testing_paid", json={"cost_inr": 0}, headers=H)
    assert free.status_code == 200, free.text
    rec = free.json()["course"]
    assert rec["cost_type"] is None and rec["months"] is None and rec["audit_free"] is None
    # the YAML export carries the fields (admin_overrides.yaml must not lose them)
    c.patch("/admin/api/courses/tally_nsdc_paid", json={"cost_estimate": True, "why_paid_en": "x", "why_paid_hi": "कारण"}, headers=H)
    text = c.get("/admin/api/overrides/export", headers=H)
    assert text.status_code == 200, text.text
    recs = {r["id"]: r for r in yaml.safe_load(text.text)["courses"]}
    assert recs["tally_nsdc_paid"]["cost_type"] == "one_time" and recs["tally_nsdc_paid"]["cost_estimate"] is True


# ------------------------------------------------------------------ real shared/ data


@pytest.mark.skipif(not shared_data_ready(), reason="shared/ data not present")
def test_every_paid_shared_course_states_its_cost_detail():
    from coursedigi_backend.examples import build_snapshot

    snap, _ = build_snapshot(shared_paths())
    paid = [c for c in snap.courses.values() if c.cost_inr > 0]
    assert paid
    for c in paid:
        assert c.cost_type in ("one_time", "subscription", "per_exam", "per_year"), c.id
        assert c.cost_estimate is not None, c.id
    g = snap.courses["google_it_support_coursera"]
    j = cost_json(g)
    assert j["costType"] == "subscription" and j["costEstimate"] is True
    assert j["monthlyInr"] * j["months"][0] <= g.cost_inr <= j["monthlyInr"] * j["months"][1]
    assert j["freeTrialDays"] == 7 and j["financialAid"] and j["auditFree"]
