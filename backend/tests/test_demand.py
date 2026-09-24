from __future__ import annotations

from coursedigi_backend.recommender import RecConfig, recommend
from coursedigi_backend.recommender.engine import Answers, area_for, role_demand

from conftest import base_answers


def demand_of(out, role):
    return next(r["demand"] for r in out["roles"] if r["roleId"] == role)


def test_city_demand_text(snap):
    out = recommend(snap, base_answers())
    assert demand_of(out, "data_entry") == {"hi": "जयपुर: पिछले 60 दिनों में 120 नौकरियाँ", "en": "Jaipur: 120 job posts in the last 60 days"}


def test_relocation_widens_to_state_then_india(snap):
    cfg = RecConfig()
    for reloc, n_cities, total in (("city", 1, 30), ("state", 3, 150), ("india", 6, 150)):
        a = Answers.from_web(base_answers(cityId="jodhpur", relocation=reloc))
        area = area_for(snap, a)
        assert len(area.city_ids) == n_cities
        info = role_demand(snap, area, "data_entry", cfg)
        assert (info.local, info.total) == (30, total)
        assert info.weighted == 30 + 0.5 * (total - 30)
    out = recommend(snap, base_answers(cityId="jodhpur", relocation="state"))
    assert demand_of(out, "data_entry")["en"] == "Jodhpur: 30, Rajasthan: 150 job posts in the last 60 days"
    assert any("Rajasthan" in n["en"] for n in out["notes"])
    india = recommend(snap, base_answers(qualification="diploma", english="high", cityId="jodhpur", relocation="india"))
    assert "all of India: 240" in demand_of(india, "it_helpdesk")["en"]


def test_thin_data_is_honest(snap):
    out = recommend(snap, base_answers(cityId="jodhpur"))
    assert "not enough data" in demand_of(out, "customer_support")["en"]
    assert "no job posts" in demand_of(out, "field_sales")["en"]


def test_no_data_fallback_note_and_neutral_ranking(snap):
    out = recommend(snap, base_answers(cityId="lucknow"))
    assert out["notes"][0]["en"].startswith("We don't have job-post data for Lucknow yet")
    assert out["notes"][0]["hi"].startswith("लखनऊ के लिए अभी नौकरियों का डेटा नहीं है")
    assert all(r["demand"]["en"] == "Lucknow: no job data collected yet" for r in out["roles"])
    # widening to all of India brings data in, so no fallback note
    wide = recommend(snap, base_answers(cityId="lucknow", relocation="india"))
    assert not any("don't have job-post data" in n["en"] for n in wide["notes"])


def test_demanded_skills_join_the_gap(snap):
    # Jaipur customer_support postings: excel_basic in 37.5% (>= 25%) -> needed
    out = recommend(snap, base_answers(), "customer_support")
    need = [s["id"] for s in out["gap"]["need"]]
    assert "excel_basic" in need and "computer_basics" in need  # plus its prerequisite
    # threshold above the share -> not needed
    strict = recommend(snap, base_answers(), "customer_support", RecConfig(demand_share_threshold=0.5))
    assert "excel_basic" not in [s["id"] for s in strict["gap"]["need"]]
    # Jodhpur alone has only 5 postings (< min_postings_for_signal) -> demand ignored
    thin = recommend(snap, base_answers(cityId="jodhpur"), "customer_support")
    assert "excel_basic" not in [s["id"] for s in thin["gap"]["need"]]


def test_demand_volume_affects_ranking(snap):
    # Pune: it_helpdesk 200 postings, no data_entry -> it_helpdesk ranks above data_entry
    out = recommend(snap, base_answers(qualification="diploma", english="high", cityId="pune"))
    ids = [r["roleId"] for r in out["roles"]]
    assert ids.index("it_helpdesk") < ids.index("data_entry")
