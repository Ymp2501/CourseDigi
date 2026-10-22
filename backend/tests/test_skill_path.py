""""Learn a skill" mode: loader fields (skill_groups, group, can_do, skill_depth), migration 0010,
recommender/skill_path.py and the /skills/catalog + /skill-roadmap/preview endpoints.

Fixture data: tests/fixtures/skill_path/ (with the new fields). The main fixtures (without them)
are used for the fallback tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from coursedigi_backend import models as m
from coursedigi_backend.api import create_app
from coursedigi_backend.db import make_engine, make_sessionmaker
from coursedigi_backend.loader import load_all
from coursedigi_backend.migrate import downgrade, upgrade
from coursedigi_backend.recommender import RecommendationError, load_snapshot
from coursedigi_backend.recommender.skill_path import SkillNotFound, has_certificate, skill_roadmap, skills_catalog
from coursedigi_backend.recommender.config import RecConfig
from coursedigi_backend.recommender.snapshot import infer_depth

from conftest import FIX, fixture_paths

SP = FIX / "skill_path"
STEP_KEYS = {"course", "weeks", "after", "depth"}
ROADMAP_KEYS = {"kind", "skill", "steps", "totalWeeks", "totalCostInr", "weeklyHours", "notes", "canDo", "prereqsAdded",
                "usedInRoles", "goalReached"}


def sp_paths():
    return fixture_paths(skills=SP / "skills.yaml", roles=SP / "roles.yaml", curated=SP / "curated", exports_dir=SP)


@pytest.fixture
def sp_loaded(factory):
    with factory() as s:
        reports = load_all(s, sp_paths())
        s.commit()
    return factory, reports


@pytest.fixture
def sp_snap(sp_loaded):
    factory, _ = sp_loaded
    with factory() as s:
        return load_snapshot(s)


@pytest.fixture
def sp_client(sp_loaded):
    factory, _ = sp_loaded
    return TestClient(create_app(session_factory=factory, origins=["http://localhost:5173"]))


def ans(**over) -> dict:
    a = {"level": "none", "goal": "basics", "device": "phone", "language": "any", "hours": "5to10", "budget": "0"}
    a.update(over)
    return a


def ids(r: dict) -> list[str]:
    return [s["course"]["id"] for s in r["steps"]]


def depths(r: dict) -> list[str]:
    return [s["depth"] for s in r["steps"]]


def notes_en(r: dict) -> str:
    return " | ".join(n["en"] for n in r["notes"])


# ============================================================ loader + snapshot


def test_loader_reads_groups_can_do_and_depth(sp_loaded):
    factory, reports = sp_loaded
    with factory() as s:
        groups = s.scalars(select(m.SkillGroup).order_by(m.SkillGroup.sort_order)).all()
        assert [g.id for g in groups] == ["computer", "language", "trade", "money", "life"]
        assert (groups[0].title_en, groups[0].title_hi) == ("Computer & office", "कंप्यूटर और ऑफ़िस")
        ex = s.get(m.Skill, "excel_basic")
        assert ex.group_id == "computer"
        assert ex.can_do == [{"en": "Make a simple sheet with totals", "hi": "जोड़ वाली आसान शीट बनाना"},
                             {"en": "Use SUM and filters", "hi": "SUM और फ़िल्टर लगाना"}]
        assert s.get(m.Skill, "cooking").group_id is None and s.get(m.Skill, "cooking").can_do is None
        assert s.get(m.Skill, "gardening").group_id is None  # unknown group dropped
        assert s.get(m.Course, "ex_inter_phone_paid").skill_depth == {"excel_basic": "intermediate"}
        assert s.get(m.Course, "ex_basic_en_pc").skill_depth is None
        assert s.get(m.Course, "first_aid_basic").skill_depth == {"first_aid": "basic"}  # untaught skill dropped
        assert s.get(m.Course, "cooking_basic").skill_depth is None  # bad depth dropped
    warnings = [w for r in reports for w in r.warnings]
    assert any("invalid skill group id 'Bad Group'" in w for w in warnings)
    assert any("unknown group 'garden'" in w for w in warnings)
    assert any("can_do[2]" in w for w in warnings)
    assert any("'expert' dropped" in w for w in warnings)
    assert any("doesn't teach ['cooking']" in w for w in warnings)


def test_group_removed_from_file_is_deactivated(sp_loaded, tmp_path):
    factory, _ = sp_loaded
    text = (SP / "skills.yaml").read_text(encoding="utf-8").replace("  - id: life\n", "  - id: life_new\n")
    (tmp_path / "skills.yaml").write_text(text, encoding="utf-8")
    with factory() as s:
        load_all(s, fixture_paths(skills=tmp_path / "skills.yaml", roles=SP / "roles.yaml", curated=SP / "curated", exports_dir=SP))
        s.commit()
        assert s.get(m.SkillGroup, "life").active is False
        snap = load_snapshot(s)
    assert "life" not in snap.skill_groups
    assert snap.skills["first_aid"].group == "other"  # its group is unknown now


def test_snapshot_fields(sp_snap):
    ex = sp_snap.skills["excel_basic"]
    assert ex.group == "computer" and [b.en for b in ex.can_do] == ["Make a simple sheet with totals", "Use SUM and filters"]
    assert sp_snap.skills["cooking"].group == "other"
    c = sp_snap.courses
    assert c["ex_inter_phone_paid"].depth("excel_basic") == "intermediate"  # explicit (level 1 would infer basic)
    assert c["ex_basic_en_pc"].depth("excel_basic") == "basic"  # inferred
    assert c["ex_inter_pc_en"].depth("excel_basic") == "intermediate"  # inferred: level 2, 30 h
    assert c["ex_adv_paid_gov"].depth("excel_basic") == "advanced"  # inferred: level 3
    assert c["eng_adv"].depth("spoken_english") == "advanced"  # inferred: 100 h


def test_infer_depth():
    assert infer_depth(1, 200) == "basic"
    assert infer_depth(2, 10) == "basic"
    assert infer_depth(2, 11) == "intermediate"
    assert infer_depth(2, 79) == "intermediate"
    assert infer_depth(2, 80) == "advanced"
    assert infer_depth(3, 20) == "advanced"


def test_has_certificate(sp_snap):
    c = sp_snap.courses
    assert has_certificate(c["cb_pmgdisha"])
    assert not has_certificate(c["ex_inter_pc_en"])  # "No certificate (learning only)"
    assert not has_certificate(c["cooking_basic"])  # no credential at all


# ============================================================ catalogue


def test_catalog_grouping_and_counts(sp_snap):
    cat = skills_catalog(sp_snap)
    assert [g["id"] for g in cat["groups"]] == ["computer", "language", "trade", "life", "other"]  # money: no courses
    comp = cat["groups"][0]
    assert comp["title"] == {"hi": "कंप्यूटर और ऑफ़िस", "en": "Computer & office"}
    assert [s["id"] for s in comp["skills"]] == ["excel_basic", "computer_basics", "smartphone_use", "excel_pivot"]
    assert comp["skills"][0] == {"id": "excel_basic", "label": {"hi": "एक्सेल", "en": "Excel"},
                                 "courseCount": 6, "freeCount": 4, "hindiCount": 3}
    assert "empty_skill" not in {s["id"] for g in cat["groups"] for s in g["skills"]}
    other = cat["groups"][-1]
    assert other["title"] == {"hi": "अन्य स्किल", "en": "Other skills"}
    assert [s["id"] for s in other["skills"]] == ["cooking", "gardening"]


def test_catalog_endpoint(sp_client):
    r = sp_client.get("/skills/catalog")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"groups"}
    for g in body["groups"]:
        assert set(g) == {"id", "title", "skills"} and g["skills"]
        for s in g["skills"]:
            assert set(s) == {"id", "label", "courseCount", "freeCount", "hindiCount"}
            assert s["courseCount"] >= 1


def test_catalog_fallback_without_new_fields(snap):
    """Main fixtures have no skill_groups / group / skill_depth: every skill is under 'other'."""
    cat = skills_catalog(snap)
    assert [g["id"] for g in cat["groups"]] == ["other"]
    assert cat["groups"][0]["title"] == {"hi": "अन्य स्किल", "en": "Other skills"}
    counts = [s["courseCount"] for s in cat["groups"][0]["skills"]]
    assert counts == sorted(counts, reverse=True) and min(counts) >= 1


# ============================================================ roadmap: levels and goals


def test_excel_from_nothing_on_phone_free_only(sp_snap):
    r = skill_roadmap(sp_snap, "excel_basic", ans(goal="confident", language="hi"))
    assert set(r) == ROADMAP_KEYS and r["kind"] == "skill"
    # prerequisites first: smartphone (depth 2) then computer basics (depth 1), then Excel basic
    # the only intermediate phone course costs 800 > budget 0, so (like the job roadmap) a free computer course
    # fills that step, with a note on where to find a computer
    assert ids(r) == ["phone_basics", "cb_pmgdisha", "ex_basic_hi_phone", "ex_inter_pc_en"]
    assert depths(r) == ["basic", "basic", "basic", "intermediate"]
    assert [p["en"] for p in r["prereqsAdded"]] == ["Using a smartphone", "Computer basics"]
    assert r["goalReached"] is True
    n = notes_en(r)
    assert "CSC centre" in n
    assert r["steps"][1]["after"] == [{"hi": "स्मार्टफ़ोन की बुनियाद", "en": "Smartphone basics"}]
    assert r["steps"][2]["after"] == [{"hi": "डिजिटल साक्षरता (PMGDISHA)", "en": "Digital literacy (PMGDISHA)"}]
    assert r["totalCostInr"] == 0 and r["weeklyHours"] == 7
    assert r["totalWeeks"] == sum(s["weeks"] for s in r["steps"])
    assert r["skill"] == {"id": "excel_basic", "label": {"hi": "एक्सेल", "en": "Excel"},
                          "group": {"id": "computer", "title": {"hi": "कंप्यूटर और ऑफ़िस", "en": "Computer & office"}}}
    assert len(r["canDo"]) == 2
    assert [x["roleId"] for x in r["usedInRoles"]] == ["data_entry", "accounts_assistant", "billing_clerk"]  # by demand


def test_budget_allows_paid_when_no_free_course(sp_snap):
    r = skill_roadmap(sp_snap, "excel_basic", ans(goal="confident", language="hi", budget="1000"))
    assert ids(r)[-1] == "ex_inter_phone_paid" and depths(r)[-1] == "intermediate"
    step = r["steps"][-1]
    assert set(step) == STEP_KEYS  # no free alternative usable on a phone
    assert "No free intermediate course for Excel" in step["course"]["whyPaid"]["en"]
    assert step["course"]["costType"] == "one_time"  # cost detail fields like the job roadmap
    assert r["goalReached"] is True and r["totalCostInr"] == 800
    assert step["after"] == [{"hi": "मोबाइल पर हिन्दी में एक्सेल", "en": "Excel in Hindi (mobile)"}]


def test_some_knowledge_skips_basics_and_prereqs(sp_snap):
    r = skill_roadmap(sp_snap, "excel_basic", ans(level="some", goal="confident", device="own_computer", language="en"))
    assert ids(r) == ["ex_inter_pc_en"] and depths(r) == ["intermediate"]
    assert r["prereqsAdded"] == [] and r["goalReached"] is True
    assert "skips the basics" in notes_en(r)
    assert r["steps"][0]["after"] == []


@pytest.mark.parametrize("level,goal,expected", [
    ("none", "basics", ["basic"]),
    ("none", "confident", ["basic", "intermediate"]),
    ("none", "certificate", ["basic", "intermediate"]),
    ("some", "basics", ["intermediate"]),  # already past the goal: one course at their level
    ("some", "confident", ["intermediate"]),
    ("some", "certificate", ["intermediate"]),
    ("confident", "basics", ["advanced"]),
    ("confident", "confident", ["advanced"]),
    ("confident", "certificate", ["advanced"]),
])
def test_every_level_goal_combination(sp_snap, level, goal, expected):
    r = skill_roadmap(sp_snap, "excel_basic", ans(level=level, goal=goal, device="own_computer", budget="more"))
    main = [s for s in r["steps"] if s["course"]["skills"] == ["excel_basic"]]
    assert [s["depth"] for s in main] == expected
    assert r["goalReached"] is True
    assert bool(r["prereqsAdded"]) == (level == "none")
    if level != "none":
        assert "skips the basics" in notes_en(r) or "more Excel than the goal" in notes_en(r)
    if goal == "certificate":
        assert "certificate at the end" in notes_en(r)


def test_past_goal_note(sp_snap):
    r = skill_roadmap(sp_snap, "excel_basic", ans(level="confident", goal="basics", device="own_computer"))
    assert ids(r) == ["ex_adv_nptel"]
    assert "more Excel than the goal you chose" in notes_en(r)


# ============================================================ certificate goal


def test_certificate_goal_without_budget_falls_back(sp_snap):
    # intermediate courses: free one has no certificate; the certified one costs 800
    r = skill_roadmap(sp_snap, "excel_basic", ans(goal="certificate", device="own_computer", budget="0"))
    assert ids(r)[-1] == "ex_inter_pc_en"
    assert r["goalReached"] is False
    assert "path ends without one" in notes_en(r)


def test_certificate_goal_picks_paid_certified_course(sp_snap):
    r = skill_roadmap(sp_snap, "excel_basic", ans(goal="certificate", device="own_computer", budget="1000"))
    last = r["steps"][-1]
    assert last["course"]["id"] == "ex_inter_phone_paid" and last["depth"] == "intermediate"
    assert last["freeAlternative"] == {"id": "ex_inter_pc_en", "title": {"hi": "एक्सेल फ़ॉर्मूले (मुफ़्त)", "en": "Excel formulas (free)"}}
    assert last["course"]["freeAlternativeId"] == "ex_inter_pc_en"
    assert "certificate is trusted more" in last["course"]["whyPaid"]["en"]
    assert r["goalReached"] is True


def test_certificate_goal_paid_within_budget_beats_free(sp_snap):
    # Owner decision 2026-10-01: the budget covers the paid government certificate, so it is picked;
    # the free university one stays listed as the alternative.
    r = skill_roadmap(sp_snap, "excel_basic", ans(level="confident", goal="certificate", device="own_computer", budget="more"))
    assert ids(r) == ["ex_adv_paid_gov"]
    assert r["totalCostInr"] == 3000 and r["goalReached"] is True
    step = r["steps"][0]
    assert step["freeAlternative"]["id"] == "ex_adv_nptel"
    # 2026-10-22: a government certificate over a university one is a clear edge, and the reason says so
    assert "trusted more" in step["course"]["whyPaid"]["en"]


def test_certificate_goal_free_when_budget_too_small(sp_snap):
    r = skill_roadmap(sp_snap, "excel_basic", ans(level="confident", goal="certificate", device="own_computer", budget="1000"))
    assert ids(r) == ["ex_adv_nptel"]  # ₹3,000 doesn't fit a ₹1,000 budget
    assert r["totalCostInr"] == 0 and r["goalReached"] is True


def test_certificate_goal_better_certificate_wins_even_when_switched_off(sp_snap):
    # 2026-10-22: with the owner's "paid by choice" rule off, a paid course still wins when it is clearly better —
    # here a government certificate over the free university one ...
    cfg = RecConfig(prefer_paid_within_budget=False)
    r = skill_roadmap(sp_snap, "excel_basic", ans(level="confident", goal="certificate", device="own_computer", budget="more"), cfg)
    assert ids(r) == ["ex_adv_paid_gov"]
    assert "trusted more" in r["steps"][0]["course"]["whyPaid"]["en"]
    # ... and with no budget the free one is used
    r = skill_roadmap(sp_snap, "excel_basic", ans(level="confident", goal="certificate", device="own_computer", budget="0"), cfg)
    assert ids(r) == ["ex_adv_nptel"] and r["totalCostInr"] == 0


# ============================================================ prerequisites


def test_prerequisites_not_beyond_depth_two(sp_snap):
    # excel_pivot <- excel_basic <- computer_basics <- smartphone_use (depth 3: not added)
    r = skill_roadmap(sp_snap, "excel_pivot", ans())
    assert ids(r) == ["cb_pmgdisha", "ex_basic_hi_phone", "pivot_basic"]
    assert [p["en"] for p in r["prereqsAdded"]] == ["Computer basics", "Excel"]
    assert r["steps"][1]["after"][0]["en"] == "Digital literacy (PMGDISHA)"
    assert [a["en"] for a in r["steps"][2]["after"]] == ["Excel in Hindi (mobile)"]
    assert "a basic course for each" in notes_en(r)


def test_prerequisite_from_trade_chain(sp_snap):
    r = skill_roadmap(sp_snap, "solar_install", ans())
    assert ids(r) == ["wiring_basic", "solar_basic"]
    assert [p["en"] for p in r["prereqsAdded"]] == ["Electrical wiring"]
    assert [x["roleId"] for x in r["usedInRoles"]] == ["solar_technician"]


# ============================================================ filters


def test_device_filter(sp_snap):
    phone = skill_roadmap(sp_snap, "excel_basic", ans(level="confident", goal="confident"))
    # both advanced courses need a computer: phone learners still get one, with the CSC-centre note
    assert ids(phone) == ["ex_adv_nptel"] and phone["goalReached"] is True
    assert "CSC centre" in notes_en(phone)
    pc = skill_roadmap(sp_snap, "excel_basic", ans(level="confident", goal="confident", device="shared_computer"))
    assert ids(pc) == ["ex_adv_nptel"]


def test_language_preference(sp_snap):
    en = skill_roadmap(sp_snap, "excel_basic", ans(level="none", device="own_computer", language="en"))
    assert ids(en)[-1] == "ex_basic_en_pc"
    hi = skill_roadmap(sp_snap, "excel_basic", ans(level="none", device="own_computer", language="hi"))
    assert ids(hi)[-1] == "ex_basic_hi_phone"
    anyl = skill_roadmap(sp_snap, "excel_basic", ans(level="none", device="own_computer", language="any"))
    assert ids(anyl)[-1] == "ex_basic_hi_phone"  # Hindi when available
    fallback = skill_roadmap(sp_snap, "excel_basic", ans(level="some", goal="confident", device="own_computer", language="hi"))
    assert ids(fallback) == ["ex_inter_pc_en"]
    assert "couldn't find a Hindi course" in notes_en(fallback)


def test_budget_filter_and_free_alternative(sp_snap):
    # spoken English advanced: only a ₹6000 course
    r = skill_roadmap(sp_snap, "spoken_english", ans(level="confident", device="own_computer", budget="5000"))
    assert r["steps"] == [] and "₹6,000" in notes_en(r)
    r = skill_roadmap(sp_snap, "spoken_english", ans(level="confident", device="own_computer", budget="more"))
    assert ids(r) == ["eng_adv"] and r["totalCostInr"] == 6000
    assert r["steps"][0]["weeks"] == 15  # 100 h at 7 h/week


def test_fulltime_centre_course_needs_hours(sp_snap):
    few = skill_roadmap(sp_snap, "electrical_wiring", ans(level="some", goal="certificate", device="shared_computer"))
    assert few["steps"] == [] and few["goalReached"] is False
    assert "full-time at a training centre" in notes_en(few)
    many = skill_roadmap(sp_snap, "electrical_wiring", ans(level="some", goal="certificate", device="shared_computer", hours="20plus"))
    assert ids(many) == ["wiring_iti"] and many["steps"][0]["weeks"] == 5  # 120 h at the centre's 25 h/week
    assert many["goalReached"] is True and "training centre" in notes_en(many)
    assert many["weeklyHours"] == 20


def test_no_duplicate_courses(sp_snap):
    for sid in ("excel_basic", "excel_pivot", "solar_install", "spoken_english"):
        for goal in ("basics", "confident", "certificate"):
            r = skill_roadmap(sp_snap, sid, ans(goal=goal, device="own_computer", budget="more"))
            assert len(ids(r)) == len(set(ids(r)))


def test_fallback_without_new_fields(snap):
    """Main fixtures: no depth data -> inferred; group 'other'; no can_do."""
    r = skill_roadmap(snap, "excel_basic", ans(goal="confident", device="own_computer"))
    assert r["skill"]["group"] == {"id": "other", "title": {"hi": "अन्य स्किल", "en": "Other skills"}}
    assert r["canDo"] == []
    main = [s for s in r["steps"] if "excel_basic" in s["course"]["skills"]]
    assert [s["depth"] for s in main] == ["basic"]  # both Excel courses are level 1 -> basic
    assert r["goalReached"] is False
    assert "We don't have an intermediate course for Basic Excel yet." in notes_en(r)
    assert [x["roleId"] for x in r["usedInRoles"]] == ["data_entry", "accounts_assistant"]


def test_errors(sp_snap):
    with pytest.raises(SkillNotFound):
        skill_roadmap(sp_snap, "nope", ans())
    with pytest.raises(SkillNotFound):
        skill_roadmap(sp_snap, "empty_skill", ans())  # no recommendable course
    with pytest.raises(RecommendationError):
        skill_roadmap(sp_snap, "excel_basic", ans(level="expert"))


# ============================================================ API


def test_skill_roadmap_endpoint_shape(sp_client):
    r = sp_client.post("/skill-roadmap/preview", json={"skillId": "excel_basic", "answers": ans(goal="certificate", device="own_computer", budget="1000")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == ROADMAP_KEYS
    assert body["kind"] == "skill" and body["goalReached"] is True
    for st in body["steps"]:
        assert STEP_KEYS <= set(st) <= STEP_KEYS | {"freeAlternative"}
        assert st["depth"] in ("basic", "intermediate", "advanced")
        assert {"id", "title", "provider", "url", "costInr", "totalHours", "languages", "device", "credential",
                "recognition", "prerequisites", "skills"} <= set(st["course"])
    assert body["steps"][-1]["freeAlternative"]["id"] == "ex_inter_pc_en"
    assert body["usedInRoles"][0] == {"roleId": "data_entry", "title": {"hi": "डेटा एंट्री ऑपरेटर", "en": "Data entry operator"}}


def test_skill_roadmap_endpoint_defaults_optional_answers(sp_client):
    r = sp_client.post("/skill-roadmap/preview", json={"skillId": "cooking", "answers": {"level": "none", "goal": "basics", "device": "phone"}})
    assert r.status_code == 200, r.text
    assert r.json()["weeklyHours"] == 7


def test_skill_roadmap_endpoint_errors(sp_client):
    post = lambda body: sp_client.post("/skill-roadmap/preview", json=body)  # noqa: E731
    r = post({"skillId": "nope", "answers": ans()})
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert post({"skillId": "empty_skill", "answers": ans()}).status_code == 404
    for bad in (ans(level="expert"), ans(goal="job"), ans(device="tablet"), ans(language="fr"), ans(hours="all"),
                ans(budget="a lot"), {"level": "none", "goal": "basics"}):
        r = post({"skillId": "excel_basic", "answers": bad})
        assert r.status_code == 422 and r.json()["code"] == "validation", bad
    assert post({"answers": ans()}).status_code == 422
    assert post({"skillId": "", "answers": ans()}).status_code == 422


# ============================================================ migration


def test_migration_0010_up_down_sqlite(tmp_path):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    upgrade(url)
    engine = make_engine(url)
    insp = inspect(engine)
    assert insp.has_table("skill_groups")
    assert {"group_id", "can_do"} <= {c["name"] for c in insp.get_columns("skills")}
    assert "skill_depth" in {c["name"] for c in insp.get_columns("courses")}
    with make_sessionmaker(engine)() as s:
        load_all(s, sp_paths())
        s.commit()
        assert s.get(m.Course, "ex_adv_nptel").skill_depth == {"excel_basic": "advanced"}
        assert len(skills_catalog(load_snapshot(s))["groups"]) == 5
    engine.dispose()
    downgrade(url, "0009")
    insp = inspect(make_engine(url))
    assert not insp.has_table("skill_groups")
    assert "group_id" not in {c["name"] for c in insp.get_columns("skills")}
    assert "skill_depth" not in {c["name"] for c in insp.get_columns("courses")}
    upgrade(url)
    assert inspect(make_engine(url)).has_table("skill_groups")


def test_admin_export_keeps_skill_depth(sp_loaded):
    from coursedigi_backend.admin.courses import contract_record, record

    factory, _ = sp_loaded
    with factory() as s:
        assert contract_record(record(s, s.get(m.Course, "ex_adv_nptel")))["skill_depth"] == {"excel_basic": "advanced"}
        assert "skill_depth" not in contract_record(record(s, s.get(m.Course, "ex_basic_en_pc")))


def test_shapes_match_web_types(sp_client):
    """Checked against web/src/api/types.ts when the web app declares the types (built in parallel)."""
    from ts_shapes import TsTypes

    ts = TsTypes()
    if not {"SkillCatalog", "SkillRoadmap"} <= set(ts.interfaces):
        pytest.skip("web types for learn-a-skill not declared yet")
    errs = ts.check(sp_client.get("/skills/catalog").json(), "SkillCatalog")
    assert not errs, errs[:10]
    for body in (
        {"skillId": "excel_basic", "answers": ans(goal="certificate", device="own_computer", budget="1000")},
        {"skillId": "excel_pivot", "answers": ans()},
        {"skillId": "electrical_wiring", "answers": ans(level="some", goal="certificate", hours="20plus")},
    ):
        errs = ts.check(sp_client.post("/skill-roadmap/preview", json=body).json(), "SkillRoadmap")
        assert not errs, errs[:10]


def test_long_programme_counts_only_for_its_main_skills():
    from coursedigi_backend.recommender.skill_path import side_skill_of_programme
    from coursedigi_backend.recommender.snapshot import Bi, CourseDef

    cfg = RecConfig()
    copa = CourseDef(
        id="copa", title=Bi("COPA", "COPA"), provider="ITI", url="https://x/copa", cost_inr=4000, total_hours=1200,
        languages=("hi", "en"), device="computer",
        skills=("computer_basics", "ms_word", "excel_basic", "internet_email"),
        skill_depth=(("computer_basics", "advanced"), ("excel_basic", "advanced"), ("internet_email", "intermediate"), ("ms_word", "advanced")),
    )
    assert side_skill_of_programme(copa, "internet_email", cfg)          # a side topic of a 1-year course
    assert not side_skill_of_programme(copa, "excel_basic", cfg)         # one of its main subjects
    short = CourseDef(**{**copa.__dict__, "id": "short", "total_hours": 60})
    assert not side_skill_of_programme(short, "internet_email", cfg)     # short courses are never excluded


def test_side_topic():
    from coursedigi_backend.recommender.skill_path import side_topic
    from coursedigi_backend.recommender.snapshot import Bi, CourseDef

    de = CourseDef(
        id="de", title=Bi("Data entry", "डेटा एंट्री"), provider="P", url="https://x/de", cost_inr=2779, total_hours=12,
        languages=("hi",), device="computer", skills=("data_entry", "internet_email"),
        skill_depth=(("data_entry", "intermediate"), ("internet_email", "basic")),
    )
    assert side_topic(de, "internet_email") and not side_topic(de, "data_entry")


def test_exact_budget_amounts_are_accepted(sp_snap):
    # any whole number of rupees is a valid budget for a skill path too
    r = skill_roadmap(sp_snap, "excel_basic", ans(goal="confident", language="hi", budget="1500"))
    assert r["steps"]
