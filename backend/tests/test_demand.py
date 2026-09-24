from __future__ import annotations

import pytest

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
    # Rajasthan has data only for Jodhpur + Jaipur (not Bhilwara) -> per-city breakdown, home first
    assert demand_of(out, "data_entry") == {"en": "Jodhpur: 30, Jaipur: 120 job posts in the last 60 days",
                                           "hi": "जोधपुर: 30, जयपुर: 120 - पिछले 60 दिनों में नौकरियाँ"}
    assert any("numbers include Jaipur" in n["en"] for n in out["notes"])
    india = recommend(snap, base_answers(qualification="diploma", english="high", cityId="jodhpur", relocation="india"))
    # it_helpdesk never searched in Jodhpur -> only the cities where it was searched are named
    assert demand_of(india, "it_helpdesk")["en"] == "Jaipur: 40, Pune: 200 job posts in the last 60 days"
    # a city with data but >3 data cities in the area would fall back to the area label (not in fixtures)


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



# ------------------------------------------------------------------ role coverage (sampled vs not searched)


def test_unsampled_role_is_unknown_not_zero(snap):
    out = recommend(snap, base_answers(qualification="graduate", subject="education", teachingQuals=["bed"], english="low",
                                       device="phone", interests=["teaching"]))
    # primary_teacher was never searched in Jaipur
    d = demand_of(out, "primary_teacher")
    assert d == {"en": "Jaipur: we haven't collected job posts for this role yet",
                 "hi": "जयपुर: इस नौकरी के विज्ञापन हमने अभी तक इकट्ठा नहीं किए हैं"}
    assert out["selectedRoleId"] == "primary_teacher"
    note = next(n for n in out["notes"] if "haven't collected job posts for" in n["en"])
    assert "Primary school teacher" in note["en"] and "प्राइमरी स्कूल शिक्षक" in note["hi"]


def test_sampled_with_zero_keeps_no_posts_text(snap):
    out = recommend(snap, base_answers(cityId="jodhpur"))
    assert "no job posts found" in demand_of(out, "field_sales")["en"]   # searched, found none
    assert "not enough data" in demand_of(out, "customer_support")["en"]  # min_postings_for_signal wording kept
    q = recommend(snap, base_answers(qualification="engineering", english="high", device="own_computer", budget="more"), "qa_tester")
    assert "no job posts found" in demand_of(q, "qa_tester")["en"]
    # no "not collected" note for a sampled role
    assert not any("haven't collected job posts for" in n["en"] for n in q["notes"])


def test_unsampled_demand_is_neutral_median(snap):
    from coursedigi_backend.recommender import RecConfig
    from coursedigi_backend.recommender.engine import area_for, evaluate_roles, held_skills, unsampled_demand

    cfg = RecConfig()
    a = Answers.from_web(base_answers(qualification="graduate", subject="education", teachingQuals=["bed"], english="medium"))
    held = held_skills(snap, a, cfg)
    evals = evaluate_roles(snap, a, held, area_for(snap, a), cfg)
    by = {e.role.id: e for e in evals}
    sampled = sorted(e.demand for e in evals if e.info.sampled)
    assert len(sampled) >= 3
    assert by["primary_teacher"].demand == pytest.approx(sampled[len(sampled) // 2] if len(sampled) % 2 else (sampled[len(sampled) // 2 - 1] + sampled[len(sampled) // 2]) / 2)
    assert 0 < by["primary_teacher"].demand < 1
    # fixed number / too few sampled roles
    assert unsampled_demand([0.2, 0.9], cfg) == 0.5
    assert unsampled_demand([0.1, 0.2, 0.9], cfg) == 0.2
    assert unsampled_demand([0.1, 0.2, 0.9], RecConfig(unsampled_demand=0.3)) == 0.3
    # before coverage existed, an unsampled role scored demand 0
    from dataclasses import replace

    legacy = replace(snap, role_coverage={})
    ev_legacy = {e.role.id: e for e in evaluate_roles(legacy, a, held, area_for(legacy, a), cfg)}
    assert ev_legacy["primary_teacher"].demand == 0.0 and ev_legacy["primary_teacher"].score < by["primary_teacher"].score


def test_no_coverage_file_falls_back_to_old_behaviour(snap):
    from dataclasses import replace

    legacy = replace(snap, role_coverage={})
    out = recommend(legacy, base_answers(qualification="graduate", subject="education", teachingQuals=["bed"], english="low",
                                         device="phone", interests=["teaching"]))
    assert "no job posts found" in demand_of(out, "primary_teacher")["en"]
    assert not any("haven't collected" in n["en"] for n in out["notes"])


def test_widened_area_does_not_print_zero_for_unsampled_home(snap):
    # Jodhpur never searched it_helpdesk; Jaipur (same state) found 40 -> "Rajasthan: 40 ...", not "Jodhpur: 0, ..."
    out = recommend(snap, base_answers(qualification="diploma", english="high", cityId="jodhpur", relocation="state"))
    assert demand_of(out, "it_helpdesk")["en"] == "Jaipur: 40 job posts in the last 60 days"
    # home sampled -> the split is shown
    assert demand_of(out, "data_entry")["en"] == "Jodhpur: 30, Jaipur: 120 job posts in the last 60 days"


def test_small_town_uses_named_data_city_and_no_false_widened_note(snap):
    # Bhilwara has no data; Rajasthan's data cities are Jaipur and Jodhpur
    out = recommend(snap, base_answers(cityId="bhilwara", relocation="state"))
    assert demand_of(out, "data_entry")["en"] == "Jaipur: 120, Jodhpur: 30 job posts in the last 60 days"
    # Jaipur user who may move within Rajasthan: Jodhpur also has data -> note names Jodhpur
    j = recommend(snap, base_answers(relocation="state"))
    assert any("numbers include Jodhpur" in n["en"] for n in j["notes"])
    # Pune user within Maharashtra: no other data city -> no "numbers include" note
    p = recommend(snap, base_answers(qualification="diploma", english="high", cityId="pune", relocation="state"))
    assert not any("numbers include" in n["en"] for n in p["notes"])
    assert demand_of(p, "it_helpdesk")["en"] == "Pune: 200 job posts in the last 60 days"
    # singular
    from coursedigi_backend.recommender import text as T
    from coursedigi_backend.recommender.snapshot import Bi

    assert "only 1 job post in" in T.demand_thin(Bi("X", "X"), 1, 60).en
