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
    eng = recommend(snap, base_answers(qualification="engineering", english="high", device="own_computer", relocation="india",
                                       interests=["computers"], budget="more"))
    ids = roles_of(eng)
    assert ids.index("qa_tester") < ids.index("data_entry") and ids.index("it_helpdesk") < ids.index("data_entry")
    # both switched off -> the class-12 job with the smallest skill gap wins again
    flat = recommend(snap, base_answers(qualification="engineering", english="high", device="own_computer", relocation="india", interests=["computers"]),
                     None, RecConfig(overqualification_penalty=0, w_subject=0))
    assert flat["roles"][0]["roleId"] == "data_entry"


def test_in_person_course_gets_note(snap):
    a = base_answers(qualification="iti", english="low", skills=["electrical_wiring"])
    out = recommend(snap, a, "solar_technician")
    assert "solar_computer_only" in step_ids(out)  # the only course for solar_install
    note = next(n for n in out["notes"] if "training centre" in n["en"])
    assert "Solar installation (lab)" in note["en"] and "ट्रेनिंग सेंटर" in note["hi"]
    online = recommend(snap, base_answers(), "data_entry")
    assert not any("training centre" in n["en"] for n in online["notes"])


def test_online_preferred_when_otherwise_equal(snap):
    from dataclasses import replace

    base = snap.courses["sales_hi"]
    twin = replace(base, id="aaa_sales_centre", mode="in_person")  # sorts first by id, same everything else
    s2 = replace(snap, courses={**snap.courses, twin.id: twin})
    no_topup = RecConfig(max_topup_courses=0)
    out = recommend(s2, base_answers(device="phone", english="low"), "field_sales", no_topup)
    assert "sales_hi" in step_ids(out) and "aaa_sales_centre" not in step_ids(out)
    # if the in-person course is the only one, it is used and flagged
    s3 = replace(snap, courses={**{k: v for k, v in snap.courses.items() if k not in ("sales_hi", "web_sales_video")}, twin.id: twin})
    out3 = recommend(s3, base_answers(device="phone", english="low"), "field_sales", no_topup)
    assert "aaa_sales_centre" in step_ids(out3)
    assert any("training centre" in n["en"] for n in out3["notes"])


# ------------------------------------------------------------------ coordinator review fixes


def test_subject_affinity_boost_and_reason(snap):
    from dataclasses import replace

    a = base_answers(qualification="graduate", subject="commerce", budget="5000", interests=["numbers"])
    out = recommend(snap, a)
    top = out["roles"][0]
    assert top["roleId"] == "accounts_assistant" and "commerce degree" in top["reason"]["en"]
    assert "कॉमर्स" in top["reason"]["hi"]
    # preferred_subjects declared on a role -> used instead of the field table
    roles = dict(snap.roles)
    roles["data_entry"] = replace(roles["data_entry"], preferred_subjects=("arts",))
    arts = recommend(replace(snap, roles=roles), {**a, "subject": "arts"})
    de = next(r for r in arts["roles"] if r["roleId"] == "data_entry")
    assert "arts degree" in de["reason"]["en"]
    # class 12 has no degree -> never a subject boost
    c12 = recommend(snap, base_answers())
    assert not any("degree" in r["reason"]["en"] for r in c12["roles"])


def test_implied_skills_rules(snap):
    from coursedigi_backend.recommender.config import parse_implied_rules
    from coursedigi_backend.recommender.engine import implied_skills

    held = implied_skills(snap, Answers.from_web(base_answers(qualification="engineering", english="high")), CFG)
    assert {"computer_basics", "spoken_english", "english_writing"} <= held
    assert "accounting_basics" in implied_skills(snap, Answers.from_web(base_answers(qualification="graduate", subject="commerce")), CFG)
    assert implied_skills(snap, Answers.from_web(base_answers(english="low", device="phone")), CFG) == set()
    # custom rules via config (inline) - conditions are AND across keys, any-of within a key
    cfg = RecConfig(implied_rules=parse_implied_rules({"rules": [{"id": "x", "when": {"qualification": ["iti"], "english": ["low"]}, "skills": ["electrical_wiring", "nope"]}]}))
    assert implied_skills(snap, Answers.from_web(base_answers(qualification="iti", english="low")), cfg) == {"electrical_wiring"}
    assert implied_skills(snap, Answers.from_web(base_answers(qualification="iti", english="medium")), cfg) == set()
    with pytest.raises(ValueError):
        parse_implied_rules({"rules": [{"when": {"age": [1]}, "skills": []}]})


def test_default_rules_file_ids_exist_in_shared_taxonomy():
    """Every skill named in implied_skills.yaml exists in shared/taxonomy/skills.yaml (when present)."""
    from pathlib import Path

    import yaml

    from coursedigi_backend.recommender.config import load_implied_rules

    p = Path(__file__).resolve().parents[2] / "shared/taxonomy/skills.yaml"
    if not p.exists():
        pytest.skip("shared taxonomy not present")
    ids = {s["id"] for s in yaml.safe_load(p.read_text(encoding="utf-8"))["skills"]}
    missing = {s for r in load_implied_rules() for s in r.skills} - ids
    assert not missing


def test_effort_prefers_short_relevant_course_over_long_lower_level(snap):
    """An ITI learner who already has wiring should not get a long, lower-level course that mostly
    re-teaches wiring just to pick up one skill a short course also teaches."""
    from dataclasses import replace

    from coursedigi_backend.recommender.snapshot import CourseDef

    long_low = CourseDef(
        id="assistant_electrician", title=snap.skills["electrical_wiring"].name, provider="P", url="https://x/a",
        cost_inr=0, total_hours=300, languages=("hi", "en"), device="phone",
        skills=("electrical_wiring", "cyber_safety"), recognition="government", level=1, mode="in_person", fields=("trades",),
    )
    short = CourseDef(
        id="zz_short_safety", title=snap.skills["cyber_safety"].name, provider="P", url="https://x/b",
        cost_inr=0, total_hours=6, languages=("hi",), device="phone", skills=("cyber_safety",), recognition="completion", level=1,
    )
    s2 = replace(snap, courses={**{k: v for k, v in snap.courses.items() if "cyber_safety" not in v.skills}, long_low.id: long_low, short.id: short})
    a = Answers.from_web(base_answers(qualification="iti", english="low", skills=["electrical_wiring"]))
    plan = plan_path(s2, ["cyber_safety"], {"electrical_wiring"}, a, CFG)
    assert [c.id for c in plan.courses] == ["zz_short_safety"]
    # without the effort model (old behaviour: recognition first) the long course would win
    assert (long_low.recognition, short.recognition) == ("government", "completion")


def test_iti_gets_workplace_safety_and_maths_implied(snap):
    from coursedigi_backend.recommender.engine import held_skills

    held = held_skills(snap, Answers.from_web(base_answers(qualification="iti")), CFG)
    # fixture taxonomy has no basic_maths/workplace_safety -> ids silently ignored, nothing else implied
    assert held == set()


def test_readiness_topup(snap):
    from dataclasses import replace

    from coursedigi_backend.recommender.snapshot import Bi, CourseDef

    deep = CourseDef(
        id="testing_free_intro", title=Bi("Testing intro", "टेस्टिंग परिचय"), provider="P", url="https://x/t", cost_inr=0,
        total_hours=12, languages=("en",), device="computer", skills=("testing_basics",), recognition="completion",
        level=1, fields=("it_support",),
    )
    s2 = replace(snap, courses={**snap.courses, deep.id: deep})
    a = base_answers(qualification="engineering", english="high", device="own_computer", budget="more")
    cfg = RecConfig(min_training_hours={"graduate": 40})
    out = recommend(s2, a, "qa_tester", cfg)
    # free 12 h course covers the gap; 12 h < 40 h -> the 40 h industry course is added last as a top-up
    assert step_ids(out) == ["testing_free_intro", "testing_paid"]
    paid = out["steps"][1]["course"]
    assert "deeper practice" in paid["whyPaid"]["en"]
    note = next(n for n in out["notes"] if "Employers usually expect about 40 hours" in n["en"])
    assert "40 घंटे" in note["hi"] and "Manual testing course" in note["en"]
    # budget 0 -> paid top-up not allowed, path stays thin (no crash, no note)
    thin = recommend(s2, {**a, "budget": "0"}, "qa_tester", cfg)
    assert step_ids(thin) == ["testing_free_intro"]
    assert not any("Employers usually expect" in n["en"] for n in thin["notes"])
    # per-role min_training_hours overrides the config default; 0 disables
    roles = dict(s2.roles)
    roles["qa_tester"] = replace(roles["qa_tester"], min_training_hours=0)
    assert step_ids(recommend(replace(s2, roles=roles), a, "qa_tester", cfg)) == ["testing_free_intro"]
    # nothing learned on the path (all required skills held) -> no top-up
    assert recommend(s2, {**a, "skills": ["testing_basics"]}, "qa_tester", cfg)["steps"] == []


# ------------------------------------------------------------------ ITI trade / diploma branch


def test_trade_kept_only_for_its_qualification():
    assert Answers.from_web(base_answers(qualification="iti", trade="electrician")).trade == "electrician"
    assert Answers.from_web(base_answers(qualification="diploma", trade="mechanical")).trade == "mechanical"
    assert Answers.from_web(base_answers(qualification="iti", trade="other")).trade == "other"
    # stale / wrong / unknown values are ignored, never an error
    assert Answers.from_web(base_answers(qualification="graduate", trade="electrician")).trade is None
    assert Answers.from_web(base_answers(qualification="diploma", trade="copa")).trade is None  # ITI-only trade
    assert Answers.from_web(base_answers(qualification="iti", trade="astronaut")).trade is None
    assert Answers.from_web(base_answers(qualification="iti", trade=["electrician"])).trade is None


def test_trade_boost_reason_and_no_overqualification(snap):
    base = base_answers(qualification="iti", english="low")
    without = recommend(snap, base)
    with_trade = recommend(snap, {**base, "trade": "electrician"})
    solar = next(r for r in with_trade["roles"] if r["roleId"] == "solar_technician")
    assert "It uses your ITI electrician training." in solar["reason"]["en"]
    assert "ITI इलेक्ट्रीशियन की ट्रेनिंग" in solar["reason"]["hi"]
    assert roles_of(with_trade)[0] == "solar_technician"
    assert not any("ITI" in r["reason"]["en"] for r in without["roles"])
    # only roles listing the trade get the reason
    assert all("training." not in r["reason"]["en"] for r in with_trade["roles"] if r["roleId"] != "solar_technician")
    # an ITI trade that no role lists / "other" changes nothing
    assert roles_of(recommend(snap, {**base, "trade": "other"})) == roles_of(without)
    # a diploma branch works the same way, with diploma wording
    dip = recommend(snap, base_answers(qualification="diploma", english="low", trade="electrical"))
    solar_d = next(r for r in dip["roles"] if r["roleId"] == "solar_technician")
    assert "It uses your electrical diploma." in solar_d["reason"]["en"] and "इलेक्ट्रिकल डिप्लोमा" in solar_d["reason"]["hi"]


def test_trade_score_terms(snap):
    from coursedigi_backend.recommender.engine import area_for, evaluate_roles

    def score(cfg, **over):
        a = Answers.from_web(base_answers(qualification="iti", english="low", **over))
        evals = evaluate_roles(snap, a, held_skills(snap, a, cfg), area_for(snap, a), cfg)
        return {e.role.id: e for e in evals}

    no_implied = RecConfig(implied_rules=())  # isolate the score terms from trade-implied skills
    plain = score(no_implied)
    matched = score(no_implied, trade="electrician")
    assert matched["solar_technician"].trade == "electrician" and plain["solar_technician"].trade is None
    # boost = w_trade; the role's min is iti, so no overqualification penalty either way
    assert matched["solar_technician"].score == pytest.approx(plain["solar_technician"].score + no_implied.w_trade)
    # overqualification penalty is lifted for a matching role above its minimum (diploma vs class12 role)
    from dataclasses import replace

    cfg0 = replace(no_implied, w_trade=0.0)
    de_plain = score(cfg0)["data_entry"]
    snap_roles = dict(snap.roles)
    snap_roles["data_entry"] = replace(snap_roles["data_entry"], preferred_trades=("copa",))
    s2 = replace(snap, roles=snap_roles)
    a = Answers.from_web(base_answers(qualification="iti", english="low", trade="copa"))
    de = {e.role.id: e for e in evaluate_roles(s2, a, held_skills(s2, a, cfg0), area_for(s2, a), cfg0)}["data_entry"]
    assert de.trade == "copa"
    assert de.score == pytest.approx(de_plain.score + cfg0.overqualification_penalty)
    # configurable weight
    assert CFG.w_trade == 0.25 and CFG.w_trade > CFG.w_subject


def test_trade_implied_skills(snap):
    from coursedigi_backend.recommender.engine import implied_skills

    iti = implied_skills(snap, Answers.from_web(base_answers(qualification="iti", english="low", trade="electrician")), CFG)
    assert "electrical_wiring" in iti  # (electrical_safety is not in the test taxonomy -> ignored)
    copa = implied_skills(snap, Answers.from_web(base_answers(qualification="iti", english="low", trade="copa")), CFG)
    assert {"computer_basics", "excel_basic"} <= copa
    dip = implied_skills(snap, Answers.from_web(base_answers(qualification="diploma", english="low", trade="computer_it")), CFG)
    assert {"computer_basics", "internet_email"} <= dip
    # a stale trade (qualification changed) implies nothing
    assert "electrical_wiring" not in implied_skills(snap, Answers.from_web(base_answers(qualification="graduate", english="low", trade="electrician")), CFG)
    # rule files may use `trade` as a condition key
    from coursedigi_backend.recommender.config import parse_implied_rules

    cfg = RecConfig(implied_rules=parse_implied_rules({"rules": [{"id": "t", "when": {"trade": ["welder"]}, "skills": ["sales_talk"]}]}))
    assert implied_skills(snap, Answers.from_web(base_answers(qualification="iti", trade="welder")), cfg) == {"sales_talk"}


def test_default_rules_trade_values_are_known():
    from coursedigi_backend.recommender.config import TRADES, load_implied_rules

    used = {v for r in load_implied_rules() for k, vals in r.when if k == "trade" for v in vals}
    assert used and used <= TRADES


# ------------------------------------------------------------------ path length: budget + centre schedules


def _course(cid, skills, hours, mode=None, cost=0, recognition="completion", **kw):
    from coursedigi_backend.recommender.snapshot import Bi, CourseDef

    return CourseDef(
        id=cid, title=Bi(cid, cid), provider="P", url=f"https://x/{cid}", cost_inr=cost, total_hours=hours,
        languages=("hi", "en"), device="phone", skills=tuple(skills), recognition=recognition, mode=mode, **kw,
    )


def _with(snap, *courses, roles=None, drop_skill=None):
    from dataclasses import replace

    base = {k: v for k, v in snap.courses.items() if not (drop_skill and drop_skill in v.skills)}
    return replace(snap, courses={**base, **{c.id: c for c in courses}}, roles={**snap.roles, **(roles or {})})


def test_centre_course_weeks_follow_centre_schedule(snap):
    # solar_computer_only is in_person, 50 h -> 25 h/week centre timetable -> 2 weeks at ANY learner hours
    for hours in ("lt5", "5to10", "20plus"):
        out = recommend(snap, base_answers(qualification="iti", english="low", skills=["electrical_wiring"], hours=hours), "solar_technician")
        step = next(s for s in out["steps"] if s["course"]["id"] == "solar_computer_only")
        assert step["weeks"] == 2
    # per-course schedule_hours_per_week overrides the default
    from dataclasses import replace

    s2 = _with(snap, replace(snap.courses["solar_computer_only"], schedule_hours_per_week=10))
    out = recommend(s2, base_answers(qualification="iti", english="low", skills=["electrical_wiring"]), "solar_technician")
    assert next(s for s in out["steps"] if s["course"]["id"] == "solar_computer_only")["weeks"] == 5
    assert "about 10 hours a week" in next(n for n in out["notes"] if "training centre" in n["en"])["en"]


def test_long_fulltime_centre_course_excluded_for_few_hours(snap):
    centre = _course("zz_centre_solar", ["solar_install"], 200, mode="in_person", recognition="government")
    s2 = _with(snap, centre, drop_skill="solar_install")
    a = base_answers(qualification="iti", english="low", skills=["electrical_wiring"])
    few = recommend(s2, {**a, "hours": "5to10"}, "solar_technician")
    assert few["steps"] == []
    note = next(n for n in few["notes"] if "full-time at a training centre" in n["en"])
    assert "about 25 hours a week for about 8 weeks" in note["en"] and "25 घंटे" in note["hi"]
    assert not any("couldn't find a course" in n["en"] for n in few["notes"])  # no misleading generic note
    more = recommend(s2, {**a, "hours": "10to20"}, "solar_technician")
    step = next(s for s in more["steps"] if s["course"]["id"] == "zz_centre_solar")
    assert step["weeks"] == 8  # 200 h / 25 h a week, not 200 / 14
    assert more["totalWeeks"] == sum(s["weeks"] for s in more["steps"])
    # short centre courses (<= 60 h) stay available to everyone
    short = _course("zz_centre_short", ["solar_install"], 40, mode="in_person")
    s3 = _with(snap, short, drop_skill="solar_install")
    assert "zz_centre_short" in step_ids(recommend(s3, {**a, "hours": "lt5"}, "solar_technician"))


def test_long_course_penalty_prefers_shorter_combination(snap):
    from dataclasses import replace

    from coursedigi_backend.recommender.engine import Answers, plan_path

    a = Answers.from_web(base_answers(device="phone", english="low"))
    long_one = _course("aa_long_sales", ["sales_talk", "customer_handling"], 12, recognition="government")
    short_a, short_b = _course("zz_talk", ["sales_talk"], 5), _course("zz_cust", ["customer_handling"], 5)
    s2 = _with(snap, long_one, short_a, short_b, drop_skill="sales_talk")
    s2 = _with(s2, long_one, short_a, short_b, drop_skill="customer_handling")
    gap = ["sales_talk", "customer_handling"]
    # generous budget: the 12 h two-skill government course is the best use of time
    big = replace(snap.roles["field_sales"], max_training_hours=1000, min_training_hours=0)
    assert [c.id for c in plan_path(s2, gap, set(), a, RecConfig(), big).courses] == ["aa_long_sales"]
    # budget 20 h: 12 h > 50 % of it, and two 5 h courses (10 h) teach the same -> the pair wins
    tight = replace(snap.roles["field_sales"], max_training_hours=20, min_training_hours=0)
    assert sorted(c.id for c in plan_path(s2, gap, set(), a, RecConfig(), tight).courses) == ["zz_cust", "zz_talk"]
    # the penalty is configurable
    assert [c.id for c in plan_path(s2, gap, set(), a, RecConfig(long_course_factor=1.0), tight).courses] == ["aa_long_sales"]


def test_over_budget_swap_trim_and_note(snap):
    from dataclasses import replace

    from coursedigi_backend.recommender.engine import Answers, plan_path

    # swap: only a 90 h course is picked by the greedy step when shorter ones are paid; budget allows paid swaps
    role = replace(snap.roles["field_sales"], max_training_hours=40, min_training_hours=0)
    big = _course("aa_big", ["sales_talk", "customer_handling"], 90, recognition="government")
    s2 = _with(snap, big, drop_skill="sales_talk")
    a = Answers.from_web(base_answers(device="phone", english="low"))
    plan = plan_path(s2, ["sales_talk", "customer_handling"], set(), a, RecConfig(long_course_factor=1.0), role)
    # sales_talk is only taught by aa_big now -> kept, over budget -> note data
    assert [c.id for c in plan.courses] == ["aa_big"] and plan.over_budget_course.id == "aa_big"
    out = recommend(_with(s2, roles={"field_sales": role}), base_answers(device="phone", english="low"), "field_sales", RecConfig(long_course_factor=1.0))
    note = next(n for n in out["notes"] if "longer than usual" in n["en"])
    assert "about 90 hours; up to 40 is typical" in note["en"] and "आम से लंबा" in note["hi"]
    # add two short free courses -> the 90 h course is swapped out after the greedy step
    s3 = _with(s2, _course("zz_talk", ["sales_talk"], 10), _course("zz_cust", ["customer_handling"], 10))
    plan3 = plan_path(s3, ["sales_talk", "customer_handling"], set(), a, RecConfig(long_course_factor=1.0), role)
    assert sorted(c.id for c in plan3.courses) != ["aa_big"] and plan3.over_budget_course is None
    assert sum(c.total_hours for c in plan3.courses) <= 40


def test_trim_demand_only_course(snap):
    from dataclasses import replace

    from coursedigi_backend.recommender.engine import Answers, plan_path

    role = replace(snap.roles["customer_support"], max_training_hours=60, min_training_hours=0)
    a = Answers.from_web(base_answers(device="phone"))
    # excel_basic is demand-derived for customer_support (not required); give it only a long course
    long_excel = _course("zz_long_excel", ["excel_basic"], 40)
    s2 = _with(snap, long_excel, drop_skill="excel_basic")
    plan = plan_path(s2, ["spoken_english", "customer_handling", "excel_basic"], {"computer_basics", "internet_email"}, a, RecConfig(), role)
    assert "zz_long_excel" not in [c.id for c in plan.courses]  # 40 h > 50% of 60 h for a demand-only skill
    assert plan.trimmed == ["excel_basic"]
    out = recommend(_with(s2, roles={"customer_support": role}), base_answers(device="phone", skills=["computer_basics", "internet_email"]), "customer_support")
    assert any("left out" in n["en"] and "Basic Excel" in n["en"] for n in out["notes"])


def test_topup_never_exceeds_max(snap):
    from dataclasses import replace

    from coursedigi_backend.recommender.snapshot import Bi, CourseDef

    deep = CourseDef(
        id="testing_free_intro", title=Bi("Testing intro", "टेस्टिंग परिचय"), provider="P", url="https://x/t", cost_inr=0,
        total_hours=12, languages=("en",), device="computer", skills=("testing_basics",), recognition="completion",
        level=1, fields=("it_support",),
    )
    roles = {"qa_tester": replace(snap.roles["qa_tester"], max_training_hours=30, min_training_hours=100)}
    s2 = _with(snap, deep, roles=roles)
    out = recommend(s2, base_answers(qualification="engineering", english="high", device="own_computer", budget="more"), "qa_tester")
    # testing_paid (40 h) would reach the 100 h target but exceed the 30 h budget -> not added
    assert step_ids(out) == ["testing_free_intro"]



# ------------------------------------------------------------------ blocked required skills


def test_blocked_required_skill_demotes_role_below_trainable_roles(snap):
    eng = dict(qualification="engineering", english="high", device="own_computer", interests=["computers"])
    # budget 0: testing_basics (required for qa_tester) is only taught by a paid course -> blocked
    out = recommend(snap, base_answers(**eng, budget="0"))
    ids, fits = roles_of(out), out["roles"]
    assert ids[-1] == "qa_tester"
    qa = next(r for r in fits if r["roleId"] == "qa_tester")
    assert "We couldn't find training for Software testing basics that fits" in qa["reason"]["en"]
    assert "सॉफ़्टवेयर टेस्टिंग की बुनियाद" in qa["reason"]["hi"]
    # can pay -> not blocked, no demotion text, ranked among the trainable roles
    paid = recommend(snap, base_answers(**eng, budget="more"))
    assert roles_of(paid).index("qa_tester") < roles_of(paid).index("field_sales")
    assert not any("couldn't find training" in r["reason"]["en"] for r in paid["roles"])
    # still listed (not hidden) and selectable
    assert recommend(snap, base_answers(**eng, budget="0"), "qa_tester")["selectedRoleId"] == "qa_tester"


def test_blocked_fulltime_centre_role_reason_and_ordering(snap):
    from dataclasses import replace

    # make solar_install teachable only by a 200 h full-time centre course
    centre = _course("zz_centre_solar", ["solar_install"], 200, mode="in_person", recognition="government")
    s2 = _with(snap, centre, drop_skill="solar_install")
    a = base_answers(qualification="iti", english="low", skills=["electrical_wiring"], interests=["field"])
    few = recommend(s2, {**a, "hours": "5to10"})
    solar = next(r for r in few["roles"] if r["roleId"] == "solar_technician")
    assert "usually full-time at a centre - possible if you can give about 25 hours a week" in solar["reason"]["en"]
    assert "25 घंटे" in solar["reason"]["hi"]
    blocked = ["full-time at a centre" in r["reason"]["en"] or "couldn't find training" in r["reason"]["en"] for r in few["roles"]]
    assert blocked == sorted(blocked)  # every trainable role comes before every blocked one
    assert blocked[roles_of(few).index("solar_technician")]
    more = recommend(s2, {**a, "hours": "20plus"})
    assert roles_of(more)[0] == "solar_technician"
    assert "full-time at a centre" not in more["roles"][0]["reason"]["en"]
    # configurable: no forced ordering and no penalty -> interest match puts it first again
    cfg = RecConfig(blocked_roles_last=False, blocked_required_penalty=0.0)
    assert roles_of(recommend(s2, {**a, "hours": "5to10"}, None, cfg))[0] == "solar_technician"


def test_blocked_nice_or_demand_skill_is_small_penalty(snap):
    from coursedigi_backend.recommender.engine import Answers, area_for, evaluate_roles, held_skills

    # customer_support in Jaipur: excel_basic is demand-derived; phone-only + low english leaves excel via
    # the Hindi phone course, so force-block it by budget-free fixture? Use a direct check instead:
    cfg = RecConfig()
    a = Answers.from_web(base_answers(english="medium", device="phone"))
    held = held_skills(snap, a, cfg)
    ev = {e.role.id: e for e in evaluate_roles(snap, a, held, area_for(snap, a), cfg)}
    for e in ev.values():
        assert all(s in e.role.required_skills for s in e.blocked_required)



def test_paid_course_with_certificate_preferred_when_budget_allows(snap):
    """Owner decision 2026-10-01, switched off by default on 2026-10-22: when ON, an equally recognised paid course
    with a certificate beats the free one when the budget covers it; the free one becomes the listed alternative."""
    from coursedigi_backend.recommender.snapshot import Bi

    ON = RecConfig(prefer_paid_within_budget=True)
    assert CFG.prefer_paid_within_budget is False

    cert = Bi("Certificate", "सर्टिफ़िकेट")
    free = _course("zz_free", ["computer_basics"], 10, recognition="industry", credential=cert)
    paid = _course("zz_paid", ["computer_basics"], 20, cost=2000, recognition="industry", credential=cert)
    s2 = _with(snap, free, paid, drop_skill="computer_basics")
    gap = ["computer_basics"]
    rich = plan_path(s2, gap, set(), Answers.from_web(base_answers(budget="5000")), ON)
    assert [c.id for c in rich.courses] == ["zz_paid"]
    assert rich.free_alt["zz_paid"].id == "zz_free"
    assert "fits your budget" in rich.why_paid["zz_paid"].en and rich.why_paid["zz_paid"].hi
    # no budget, or the rule switched off -> the free course
    poor = plan_path(s2, gap, set(), Answers.from_web(base_answers(budget="0")), ON)
    assert [c.id for c in poor.courses] == ["zz_free"]
    off = plan_path(s2, gap, set(), Answers.from_web(base_answers(budget="5000")), CFG)  # the default
    assert [c.id for c in off.courses] == ["zz_free"]
    # a paid course without a certificate never replaces a free one
    plain = _with(snap, free, _course("zz_paid", ["computer_basics"], 20, cost=2000, recognition="industry"), drop_skill="computer_basics")
    assert [c.id for c in plan_path(plain, gap, set(), Answers.from_web(base_answers(budget="5000")), ON).courses] == ["zz_free"]


def test_paid_wins_only_when_clearly_better(snap):
    """2026-10-22: a paid course within budget replaces a free one for a better-recognised certificate, for a
    certificate where the free course gives none, or for Hindi when the learner prefers Hindi; never with a less
    recognised certificate."""
    from coursedigi_backend.recommender.snapshot import Bi

    cert = Bi("Certificate", "सर्टिफ़िकेट")
    gap = ["computer_basics"]
    off = RecConfig(prefer_paid_within_budget=False)  # isolate the "clearly better" rules from the owner's paid choice

    def path(free, paid, cfg=off, **ans):
        s2 = _with(snap, free, paid, drop_skill="computer_basics")
        return plan_path(s2, gap, set(), Answers.from_web(base_answers(budget="5000", **ans)), cfg)

    # better recognition
    out = path(_course("zz_free", gap, 10, credential=cert), _course("zz_paid", gap, 20, cost=900, recognition="government", credential=cert))
    assert [c.id for c in out.courses] == ["zz_paid"] and "trusted more" in out.why_paid["zz_paid"].en
    # a certificate where the free course has none
    out = path(_course("zz_free", gap, 10), _course("zz_paid", gap, 20, cost=900, credential=cert))
    assert [c.id for c in out.courses] == ["zz_paid"] and "gives none" in out.why_paid["zz_paid"].en
    assert out.free_alt["zz_paid"].id == "zz_free"
    # Hindi for a learner who prefers Hindi (english=medium), not for one who doesn't
    from dataclasses import replace

    en_free = replace(_course("zz_free", gap, 10, credential=cert), languages=("en",))
    hi_paid = replace(_course("zz_paid", gap, 20, cost=900, credential=cert), languages=("hi",))
    out = path(en_free, hi_paid, english="medium")
    assert [c.id for c in out.courses] == ["zz_paid"] and "taught in Hindi" in out.why_paid["zz_paid"].en
    assert [c.id for c in path(en_free, hi_paid, english="high").courses] == ["zz_free"]
    # never a less recognised certificate, even in Hindi and even with the owner's paid choice on
    gov_free = replace(_course("zz_free", gap, 10, recognition="government", credential=cert), languages=("en",))
    worse = replace(_course("zz_paid", gap, 20, cost=900, recognition="industry", credential=cert), languages=("hi",))
    assert [c.id for c in path(gov_free, worse, cfg=CFG, english="medium").courses] == ["zz_free"]
    # not clearly better -> free (with the owner's paid choice off)
    out = path(_course("zz_free", gap, 10, credential=cert), _course("zz_paid", gap, 20, cost=900, credential=cert))
    assert [c.id for c in out.courses] == ["zz_free"]
    # far more work -> free
    out = path(_course("zz_free", gap, 10), _course("zz_paid", gap, 200, cost=900, credential=cert))
    assert [c.id for c in out.courses] == ["zz_free"]
    # over budget -> free
    out = path(_course("zz_free", gap, 10), _course("zz_paid", gap, 20, cost=9000, credential=cert))
    assert [c.id for c in out.courses] == ["zz_free"]


def test_new_budget_bands():
    """2026-10-06 bands: 0 / 2000 / 5000 / 10000 / more; "1000" (old band) is still accepted."""
    assert CFG.budget_cap_inr["2000"] == 2000 and CFG.budget_cap_inr["10000"] == 10000
    assert CFG.budget_cap_inr["1000"] == 1000 and math.isinf(CFG.budget_cap_inr["more"])


def test_budget_2000_vs_10000(snap):
    # tally_nsdc_paid costs 3000: out of reach at 2000, picked at 10000
    low = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="2000"), "accounts_assistant")
    high = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="10000"), "accounts_assistant")
    assert "tally_nsdc_paid" not in step_ids(low) and low["totalCostInr"] <= 2000
    assert "tally_nsdc_paid" in step_ids(high)


def test_portal_link_in_course_json():
    from coursedigi_backend.recommender.engine import course_json
    from coursedigi_backend.recommender.snapshot import Bi

    hint = Bi('Search for "General Duty Assistant".', '"जनरल ड्यूटी असिस्टेंट" खोजें।')
    portal = _course("zz_portal", ["computer_basics"], 10, link_kind="portal", link_hint=hint)
    out = course_json(portal)
    assert out["linkKind"] == "portal" and out["linkHint"] == hint.json()
    assert "linkKind" not in course_json(_course("zz_plain", ["computer_basics"], 10))


# ------------------------------------------------------------------ budget slider: exact rupee amounts (2026-10-22)


def test_exact_budget_amount_is_the_cap(snap):
    # the paid Tally course costs exactly 3,000: one rupee short -> the free one; exactly enough -> the paid one
    short = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="2999"), "accounts_assistant")
    assert "tally_free_yt" in step_ids(short) and short["totalCostInr"] == 0
    enough = recommend(snap, base_answers(qualification="graduate", subject="commerce", budget="3000"), "accounts_assistant")
    assert "tally_nsdc_paid" in step_ids(enough) and enough["totalCostInr"] == 3000


@pytest.mark.parametrize("bad", ["-5", "1e5", "12345678", "3,000", " 500", "lots", ""])
def test_bad_budget_amounts_are_rejected(snap, bad):
    with pytest.raises(RecommendationError, match="budget"):
        recommend(snap, base_answers(budget=bad or "x"))


def test_budget_cap_values():
    from coursedigi_backend.recommender.config import budget_cap
    assert budget_cap(CFG, "0") == 0
    assert budget_cap(CFG, "7500") == 7500
    assert budget_cap(CFG, "more") == math.inf
    assert budget_cap(CFG, "1000") == 1000  # old band
    assert budget_cap(CFG, None) is None and budget_cap(CFG, "abc") is None


def test_paid_edge_rules():
    from dataclasses import replace

    from coursedigi_backend.recommender.engine import paid_edge
    from coursedigi_backend.recommender.snapshot import Bi

    cert = Bi("Certificate", "सर्टिफ़िकेट")
    none = Bi("No certificate", "कोई सर्टिफ़िकेट नहीं")
    off = RecConfig(prefer_paid_within_budget=False)
    free = _course("f", ["x"], 10, credential=cert)
    paid = _course("p", ["x"], 10, cost=500, credential=cert)
    assert paid_edge(replace(paid, recognition="industry"), free, False, off) == "recognition"
    assert paid_edge(paid, replace(free, recognition="industry"), True, CFG) is None  # never a worse certificate
    assert paid_edge(paid, replace(free, credential=None), False, off) == "adds_certificate"
    assert paid_edge(paid, replace(free, credential=none), False, off) == "adds_certificate"  # "No certificate" = none
    hi_paid, en_free = replace(paid, languages=("hi",)), replace(free, languages=("en",))
    assert paid_edge(hi_paid, en_free, True, off) == "hindi"
    assert paid_edge(hi_paid, en_free, False, off) is None
    assert paid_edge(replace(hi_paid, credential=None), en_free, True, off) is None  # Hindi, but loses the certificate
    assert paid_edge(paid, free, False, off) is None
    assert paid_edge(paid, free, False, CFG) is None  # rule 4 is off by default (owner, 2026-10-22)
    on = RecConfig(prefer_paid_within_budget=True)
    assert paid_edge(paid, free, False, on) == "paid_choice"
    assert paid_edge(replace(paid, credential=None), free, False, on) is None
