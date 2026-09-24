from __future__ import annotations

import json
import math

import pytest

from coursedigi_backend.recommender import RecConfig, RecommendationError, recommend
from coursedigi_backend.recommender.engine import Answers, eligibility, held_skills, plan_path

from conftest import base_answers

CFG = RecConfig()


def roles_of(out):
    return [r["roleId"] for r in out["roles"]]


def step_ids(out):
    return [s["course"]["id"] for s in out["steps"]]


def elig(snap, role_id, **over):
    a = Answers.from_web(base_answers(**over))
    return eligibility(snap, snap.roles[role_id], a, held_skills(snap, a, CFG), CFG)


# ------------------------------------------------------------------ 1. eligibility


def test_qualification_rank(snap):
    assert elig(snap, "it_helpdesk", qualification="class12")[1] == "qualification"
    assert elig(snap, "it_helpdesk", qualification="diploma")[0] == "good"
    assert elig(snap, "it_helpdesk", qualification="iti")[0] == "good"  # iti == diploma rank
    assert elig(snap, "data_entry", qualification="other")[0] == "good"  # other == class12 rank


def test_accepted_subjects(snap):
    assert elig(snap, "accounts_assistant", qualification="graduate", subject="arts")[1] == "subject"
    assert elig(snap, "accounts_assistant", qualification="graduate", subject="commerce")[0] == "good"
    assert elig(snap, "accounts_assistant", qualification="postgraduate", subject="commerce")[0] == "good"
    # engineering counts as science/computer for accepted_subjects
    assert elig(snap, "qa_tester", qualification="engineering", english="high", device="own_computer")[0] == "good"
    assert elig(snap, "qa_tester", qualification="graduate", subject="arts", english="high", device="own_computer")[1] == "subject"


def test_teaching_qualification_any_of(snap):
    kw = dict(qualification="graduate", subject="education", english="low", device="phone")
    assert elig(snap, "primary_teacher", teachingQuals=["none"], **kw)[1] == "teaching_qual"
    assert elig(snap, "primary_teacher", teachingQuals=["stet"], **kw)[1] == "teaching_qual"
    assert elig(snap, "primary_teacher", teachingQuals=["ctet"], **kw)[0] == "good"
    assert elig(snap, "primary_teacher", teachingQuals=["deled", "stet"], **kw)[0] == "good"


def test_english_stretch_and_exclusion(snap):
    assert elig(snap, "customer_support", english="medium")[0] == "good"
    assert elig(snap, "customer_support", english="low")[0] == "stretch"  # one level short
    q = dict(qualification="engineering", device="own_computer")
    assert elig(snap, "qa_tester", english="medium", **q)[0] == "stretch"
    assert elig(snap, "qa_tester", english="low", **q)[1] == "english"  # two levels short


def test_device_rules(snap):
    # role needs a computer to train for
    assert elig(snap, "data_entry", device="phone")[1] == "device"
    assert elig(snap, "qa_tester", qualification="engineering", english="high", device="shared_computer")[1] == "device"
    # phone-only: solar_install is taught only by a computer course -> excluded
    assert elig(snap, "solar_technician", qualification="iti", device="phone", skills=["electrical_wiring"])[1] == "device_training"
    assert elig(snap, "solar_technician", qualification="iti", device="shared_computer", skills=["electrical_wiring"])[0] == "good"
    # phone-only and everything has a phone course -> fine
    assert elig(snap, "field_sales", device="phone")[0] == "good"


def test_stretch_is_ranked_below_equal_good(snap):
    out = recommend(snap, base_answers(english="low", device="phone", cityId="lucknow"))
    fits = {r["roleId"]: r["fit"] for r in out["roles"]}
    assert fits["customer_support"] == "stretch" and fits["field_sales"] == "good"
    assert roles_of(out).index("field_sales") < roles_of(out).index("customer_support")
    assert "English" in out["roles"][roles_of(out).index("customer_support")]["reason"]["en"]


def test_no_roles_gives_empty_roadmap_with_note(snap):
    out = recommend(snap, base_answers(qualification="other", english="low", device="phone", cityId="pune"))
    # field_sales is open to everyone; make it impossible via a config with no roles instead
    assert out["roles"]
    empty = recommend(_without_roles(snap), base_answers())
    assert empty["roles"] == [] and empty["selectedRoleId"] is None and empty["steps"] == []
    assert any("No job matched" in n["en"] for n in empty["notes"])


def _without_roles(snap):
    from dataclasses import replace

    return replace(snap, roles={})


# ------------------------------------------------------------------ 5. course path filters


def test_budget_zero_never_pays(snap):
    out = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="0"), "accounts_assistant")
    assert out["totalCostInr"] == 0
    assert "tally_free_yt" in step_ids(out)


def test_paid_course_when_recognition_higher_and_fits_budget(snap):
    out = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="5000"), "accounts_assistant")
    steps = {s["course"]["id"]: s for s in out["steps"]}
    assert "tally_nsdc_paid" in steps and "tally_free_yt" not in steps
    paid = steps["tally_nsdc_paid"]
    assert paid["freeAlternative"] == {"id": "tally_free_yt", "title": {"hi": "हिन्दी में टैली (मुफ़्त वीडियो)", "en": "Tally in Hindi (free videos)"}}
    assert paid["course"]["freeAlternativeId"] == "tally_free_yt"
    assert "government-recognised" in paid["course"]["whyPaid"]["en"]
    assert paid["course"]["whyPaid"]["hi"]
    assert out["totalCostInr"] == 3000
    # budget 1000 cannot afford it -> free course
    cheap = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="1000"), "accounts_assistant")
    assert "tally_free_yt" in step_ids(cheap) and cheap["totalCostInr"] == 0


def test_paid_only_when_no_free_option_gets_generated_why_paid(snap):
    a = base_answers(qualification="engineering", english="high", device="own_computer", budget="5000")
    out = recommend(snap, a, "qa_tester")
    step = next(s for s in out["steps"] if s["course"]["id"] == "testing_paid")
    assert "No free course" in step["course"]["whyPaid"]["en"]
    assert "freeAlternative" not in step
    # without budget: skill cannot be covered -> bilingual note naming the skill
    out0 = recommend(snap, {**a, "budget": "0"}, "qa_tester")
    assert "testing_paid" not in step_ids(out0)
    note = next(n for n in out0["notes"] if "Software testing basics" in n["en"])
    assert "सॉफ़्टवेयर टेस्टिंग की बुनियाद" in note["hi"]


def test_curated_why_paid_is_used_when_present(snap):
    from dataclasses import replace

    from coursedigi_backend.recommender.snapshot import Bi

    c = snap.courses["tally_nsdc_paid"]
    snap = replace(snap, courses={**snap.courses, c.id: replace(c, why_paid=Bi("Curated reason", "क्यूरेटेड कारण"))})
    out = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="more"), "accounts_assistant")
    step = next(s for s in out["steps"] if s["course"]["id"] == "tally_nsdc_paid")
    assert step["course"]["whyPaid"] == {"hi": "क्यूरेटेड कारण", "en": "Curated reason"}


def test_phone_only_gets_phone_courses(snap):
    out = recommend(snap, base_answers(device="phone", english="medium"), "customer_support")
    assert out["steps"] and all(s["course"]["device"] == "phone" for s in out["steps"])


def test_low_english_requires_hindi_courses(snap):
    out = recommend(snap, base_answers(english="low", device="shared_computer"), "data_entry")
    assert all("hi" in s["course"]["languages"] for s in out["steps"])
    # typing_english is only taught in English -> not covered, note explains
    assert "typing_tutor" not in step_ids(out)
    assert any("English typing" in n["en"] for n in out["notes"])


def test_medium_english_prefers_hindi_high_does_not(snap):
    med = recommend(snap, base_answers(english="medium"), "data_entry")
    assert "excel_free_hi_phone" in step_ids(med)
    high = recommend(snap, base_answers(english="high"), "data_entry")
    assert "excel_free_en" in step_ids(high)  # shorter, no Hindi preference


def test_free_first_and_recognition_tiebreak(snap):
    a = Answers.from_web(base_answers())
    plan = plan_path(snap, ["computer_basics", "internet_email"], set(), a, CFG)
    assert [c.id for c in plan.courses] == ["pmgdisha"]  # one government course covers both


# ------------------------------------------------------------------ prerequisites + order + weeks


def test_course_prerequisite_added_and_ordered(snap):
    out = recommend(snap, base_answers(english="high"), "data_entry")
    ids = step_ids(out)
    assert ids.index("pmgdisha") < ids.index("typing_tutor")
    typing = next(s for s in out["steps"] if s["course"]["id"] == "typing_tutor")
    assert typing["after"] == [{"hi": "डिजिटल साक्षरता (PMGDISHA)", "en": "Digital literacy (PMGDISHA)"}]


def test_prerequisite_skipped_when_skills_already_held(snap):
    out = recommend(snap, base_answers(english="high", skills=["computer_basics", "internet_email", "excel_basic"]), "data_entry")
    assert step_ids(out) == ["typing_tutor"]
    assert out["steps"][0]["after"] == []


def test_prerequisite_substituted_by_chosen_course(snap):
    """netacad needs hardware_phone; hardware_phone is already on the path -> edge, no duplicate."""
    out = recommend(snap, base_answers(qualification="diploma", english="high", skills=["computer_basics"]), "it_helpdesk")
    ids = step_ids(out)
    assert ids.count("hardware_phone") == 1 and ids.index("hardware_phone") < ids.index("netacad_networking")


def test_skill_gap_expands_prerequisites_transitively(snap):
    out = recommend(snap, base_answers(qualification="diploma", english="high"), "it_helpdesk")
    need = [s["id"] for s in out["gap"]["need"]]
    # networking -> hardware -> computer_basics, prerequisites first
    assert need.index("computer_basics") < need.index("hardware_basics") < need.index("networking_basics")


def test_have_includes_implied_skills(snap):
    out = recommend(snap, base_answers(qualification="engineering", english="high", device="own_computer"), "qa_tester")
    assert [s["id"] for s in out["gap"]["have"]] == ["computer_basics"]
    assert [s["id"] for s in out["gap"]["need"]] == ["testing_basics"]


@pytest.mark.parametrize("hours,weekly", [("lt5", 3), ("5to10", 7), ("10to20", 14), ("20plus", 20)])
def test_weeks_math(snap, hours, weekly):
    out = recommend(snap, base_answers(hours=hours, english="high"), "data_entry")
    assert out["weeklyHours"] == weekly
    for s in out["steps"]:
        assert s["weeks"] == max(1, math.ceil(s["course"]["totalHours"] / weekly))
    assert out["totalWeeks"] == sum(s["weeks"] for s in out["steps"])
    assert out["totalCostInr"] == sum(s["course"]["costInr"] for s in out["steps"])


def test_unknown_skill_ids_are_ignored(snap):
    a = recommend(snap, base_answers(skills=["computer_basics", "old_mock_skill_id"]))
    b = recommend(snap, base_answers(skills=["computer_basics"]))
    assert a == b


def test_validation_errors(snap):
    with pytest.raises(RecommendationError, match="unknown cityId"):
        recommend(snap, base_answers(cityId="old_mock_city"))
    with pytest.raises(RecommendationError, match="missing answers"):
        recommend(snap, {"qualification": "class12"})
    with pytest.raises(RecommendationError, match="budget"):
        recommend(snap, base_answers(budget="lots"))


def test_requested_role_selected_else_top(snap):
    out = recommend(snap, base_answers(), "field_sales")
    assert out["selectedRoleId"] == "field_sales"
    top = recommend(snap, base_answers(), "qa_tester")  # not eligible -> top role
    assert top["selectedRoleId"] == top["roles"][0]["roleId"]
    assert top["selectedRoleId"] in roles_of(top)


def test_deterministic(snap):
    a = base_answers(qualification="graduate", subject="commerce", budget="5000", interests=["numbers", "people"])
    outs = {json.dumps(recommend(snap, a), sort_keys=True, ensure_ascii=False) for _ in range(5)}
    assert len(outs) == 1
    # input order of skills/interests doesn't matter
    b = {**a, "interests": ["people", "numbers"], "skills": list(reversed(a["skills"]))}
    assert json.dumps(recommend(snap, b), sort_keys=True) == json.dumps(recommend(snap, a), sort_keys=True)


def test_overqualification_steers_graduates_to_degree_jobs(snap):
    bcom = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="5000", interests=["numbers"]))
    assert bcom["roles"][0]["roleId"] == "accounts_assistant"
    eng = recommend(snap, base_answers(qualification="engineering", english="high", device="own_computer", relocation="india", interests=["computers"]))
    assert eng["roles"][0]["roleId"] == "qa_tester"
    # switched off -> the class-12 job with no skill gap wins again
    flat = recommend(snap, base_answers(qualification="engineering", english="high", device="own_computer", relocation="india", interests=["computers"]),
                     None, RecConfig(overqualification_penalty=0))
    assert flat["roles"][0]["roleId"] == "data_entry"


def test_in_person_course_gets_note(snap):
    out = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="5000"), "accounts_assistant")
    assert "tally_nsdc_paid" in step_ids(out)
    note = next(n for n in out["notes"] if "training centre" in n["en"])
    assert "Tally Prime with GST (NSDC)" in note["en"] and "ट्रेनिंग सेंटर" in note["hi"]
    online = recommend(snap, base_answers(), "data_entry")
    assert not any("training centre" in n["en"] for n in online["notes"])


def test_online_preferred_when_otherwise_equal(snap):
    from dataclasses import replace

    base = snap.courses["sales_hi"]
    twin = replace(base, id="aaa_sales_centre", mode="in_person")  # sorts first by id, same everything else
    s2 = replace(snap, courses={**snap.courses, twin.id: twin})
    out = recommend(s2, base_answers(device="phone", english="low"), "field_sales")
    assert "sales_hi" in step_ids(out) and "aaa_sales_centre" not in step_ids(out)
    # if the in-person course is the only one, it is used and flagged
    s3 = replace(snap, courses={**{k: v for k, v in snap.courses.items() if k not in ("sales_hi", "web_sales_video")}, twin.id: twin})
    out3 = recommend(s3, base_answers(device="phone", english="low"), "field_sales")
    assert "aaa_sales_centre" in step_ids(out3)
    assert any("training centre" in n["en"] for n in out3["notes"])
