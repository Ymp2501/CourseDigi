from __future__ import annotations

import shutil

from sqlalchemy import func, select

from coursedigi_backend import models as m
from coursedigi_backend.loader import load_all, load_courses, load_demand, load_taxonomy
from coursedigi_backend.loader.common import normalize_url
from coursedigi_backend.migrate import upgrade

from conftest import FIX, fixture_paths

TABLES = [
    m.RoleCoverage, m.Field, m.Skill, m.SkillPrerequisite, m.Role, m.RoleSkill, m.RoleKeyword, m.Course, m.CourseSkill,
    m.CoursePrerequisite, m.CourseField, m.City, m.SkillDemand, m.RoleDemand,
]


def counts(s):
    return {t.__tablename__: s.scalar(select(func.count()).select_from(t)) for t in TABLES}


def by_kind(reports):
    """kind -> report; curated reports are keyed by file name instead."""
    return {(r.source_file.rsplit("/", 1)[-1] if r.kind == "courses_curated" else r.kind): r for r in reports}


def test_load_counts_and_bad_rows_skipped(loaded):
    _, reports = loaded
    r = by_kind(reports)
    assert (r["skills"].rows_loaded, r["skills"].rows_skipped) == (19, 2)
    assert (r["roles"].rows_loaded, r["roles"].rows_skipped) == (8, 2)
    assert (r["cities"].rows_loaded, r["cities"].rows_skipped) == (6, 2)
    assert (r["courses.yaml"].rows_loaded, r["courses.yaml"].rows_skipped) == (17, 1)
    # courses_web.yaml: 4 records, 2 lose to courses.yaml (id / URL) -> 2 kept
    assert (r["courses_web.yaml"].rows_read, r["courses_web.yaml"].rows_loaded) == (4, 2)
    assert r["courses_web.yaml"].details["overridden_by_higher_precedence"] == 2
    # 7 lines: 1 bad JSON, 1 bad cost, 3 superseded by curated -> 2 kept
    assert (r["courses_scraped"].rows_read, r["courses_scraped"].rows_loaded, r["courses_scraped"].rows_skipped) == (7, 2, 2)
    assert r["courses_scraped"].details["overridden_by_higher_precedence"] == 3
    assert (r["skill_demand"].rows_loaded, r["skill_demand"].rows_skipped) == (7, 2)
    assert (r["role_demand"].rows_loaded, r["role_demand"].rows_skipped) == (10, 1)
    assert (r["role_coverage"].rows_loaded, r["role_coverage"].rows_skipped) == (24, 3)
    assert r["role_coverage"].details["sampled"] == 12


def test_load_is_idempotent(loaded):
    factory, _ = loaded
    with factory() as s:
        before = counts(s)
        snapshot_rows = {c.id: (c.title_en, c.is_complete, c.active, c.source) for c in s.scalars(select(m.Course))}
    with factory() as s:
        load_all(s, fixture_paths())
        s.commit()
    with factory() as s:
        assert counts(s) == before
        assert {c.id: (c.title_en, c.is_complete, c.active, c.source) for c in s.scalars(select(m.Course))} == snapshot_rows
        # one audit row per file per run: 11 files x 2 runs
        assert s.scalar(select(func.count()).select_from(m.DataLoad)) == 22
        load = s.scalars(select(m.DataLoad).where(m.DataLoad.kind == "skills")).first()
        assert len(load.sha256) == 64 and load.rows_loaded == 19


def test_merge_rule_curated_wins_by_id_and_url(loaded):
    factory, _ = loaded
    with factory() as s:
        # same id: curated fields win, provenance is curated
        tt = s.get(m.Course, "typing_tutor")
        assert (tt.title_en, tt.device, tt.source, tt.total_hours) == ("Typing tutor", "computer", "curated", 10)
        # same normalised URL, different id: scraped record is not loaded at all
        assert s.get(m.Course, "swayam_pmg_copy") is None
        assert normalize_url("http://pmgdisha.in") == normalize_url("https://www.pmgdisha.in/")
        # a genuinely new scraped course is loaded, unknown skill dropped
        cyber = s.get(m.Course, "swayam_cyber")
        assert cyber.source == "swayam" and cyber.is_complete
        assert [cs.skill_id for cs in s.scalars(select(m.CourseSkill).where(m.CourseSkill.course_id == "swayam_cyber"))] == ["cyber_safety"]
        assert cyber.url_normalized == "https://swayam.gov.in/cyber"  # utm_* dropped


def test_merge_rule_deactivates_previously_loaded_scraped_duplicate(factory, tmp_path):
    """A scraped course loaded earlier is retired once a curated record with the same URL appears."""
    with factory() as s:
        load_taxonomy(s, FIX / "skills.yaml", FIX / "roles.yaml")
        scraped = tmp_path / "courses.jsonl"
        scraped.write_text(
            '{"id": "src_excel", "title": "Excel", "provider": "P", "url": "https://example.org/excel-hi/", '
            '"cost_inr": 0, "total_hours": 3, "languages": ["hi"], "device": "phone", "skills": ["excel_basic"]}\n',
            encoding="utf-8",
        )
        load_courses(s, tmp_path / "missing.yaml", scraped)
        s.commit()
        assert s.get(m.Course, "src_excel").active
        load_courses(s, FIX / "curated" / "courses.yaml", None)  # curated has https://example.org/excel-hi
        s.commit()
        assert not s.get(m.Course, "src_excel").active


def test_multi_file_curated_precedence(loaded):
    """courses.yaml > courses_web.yaml > scraped courses.jsonl, by id or normalised URL."""
    factory, _ = loaded
    with factory() as s:
        excel = s.get(m.Course, "excel_free_en")  # id in both curated files
        assert (excel.title_en, excel.origin) == ("Excel for beginners", "curated:courses.yaml")
        assert s.get(m.Course, "web_pmgdisha") is None  # same URL as courses.yaml pmgdisha
        sales = s.get(m.Course, "web_sales_video")  # id in courses_web.yaml and in the scraped export
        assert (sales.title_en, sales.origin, sales.source) == ("Sales basics videos", "curated:courses_web.yaml", "web_search")
        coursera = s.get(m.Course, "web_coursera_excel")  # non-INR price -> stored, not recommendable
        assert coursera.cost_inr is None and coursera.is_complete is False and coursera.active
        assert s.get(m.Course, "swayam_cyber").origin == "scraped:courses.jsonl"


def test_curated_file_order(tmp_path):
    from coursedigi_backend.config import curated_files

    for n in ("a_extra.yaml", "courses_web.yaml", "courses.yaml", "notes.txt"):
        (tmp_path / n).write_text("courses: []\n", encoding="utf-8")
    assert [p.name for p in curated_files(tmp_path)] == ["courses.yaml", "a_extra.yaml", "courses_web.yaml"]


def test_removed_curated_file_deactivates_its_rows(loaded, tmp_path):
    factory, _ = loaded
    shutil.copy(FIX / "curated" / "courses.yaml", tmp_path / "courses.yaml")  # courses_web.yaml gone
    with factory() as s:
        load_courses(s, tmp_path, FIX / "courses.jsonl")
        s.commit()
        assert s.get(m.Course, "web_coursera_excel").active is False
        # the scraped duplicate of web_sales_video is still overridden by id? no: the curated
        # record is gone, so the scraped record now takes the id
        assert s.get(m.Course, "web_sales_video").origin == "scraped:courses.jsonl"
        assert s.get(m.Course, "web_sales_video").active is True


def test_is_complete_flags(loaded):
    factory, _ = loaded
    with factory() as s:
        assert s.get(m.Course, "incomplete_curated").is_complete is False
        assert s.get(m.Course, "swayam_no_hours").is_complete is False
        assert s.get(m.Course, "pmgdisha").is_complete is True


def test_references_validated(loaded):
    factory, _ = loaded
    with factory() as s:
        assert s.get(m.Role, "ghost_role") is None
        assert s.get(m.Course, "tally_nsdc_paid").free_alternative_id == "tally_free_yt"
        prereqs = {(p.course_id, p.prerequisite_id) for p in s.scalars(select(m.CoursePrerequisite))}
        assert ("typing_tutor", "pmgdisha") in prereqs
        role_req = [r.skill_id for r in s.scalars(select(m.RoleSkill).where(m.RoleSkill.role_id == "data_entry", m.RoleSkill.importance == "required"))]
        assert sorted(role_req) == ["computer_basics", "excel_basic", "typing_english"]


def test_removed_rows_are_deactivated_and_demand_pruned(loaded, tmp_path):
    factory, _ = loaded
    skills = (FIX / "skills.yaml").read_text(encoding="utf-8").replace("  - id: sales_talk", "  - id: sales_talk_renamed")
    (tmp_path / "skills.yaml").write_text(skills, encoding="utf-8")
    csv = (FIX / "role_demand.csv").read_text(encoding="utf-8").splitlines()
    (tmp_path / "role_demand.csv").write_text("\n".join(csv[:3]) + "\n", encoding="utf-8")
    shutil.copy(FIX / "skill_demand.csv", tmp_path / "skill_demand.csv")
    with factory() as s:
        load_taxonomy(s, tmp_path / "skills.yaml", FIX / "roles.yaml")
        reports = load_demand(s, tmp_path / "skill_demand.csv", tmp_path / "role_demand.csv")
        s.commit()
        assert s.get(m.Skill, "sales_talk").active is False
        assert s.get(m.Skill, "sales_talk_renamed").active is True
        assert s.scalar(select(func.count()).select_from(m.RoleDemand)) == 2
        assert reports[1].details["pruned"] == 8


def test_skill_prerequisite_cycle_dropped(factory, tmp_path):
    (tmp_path / "skills.yaml").write_text(
        """version: 1
skills:
  - {id: a_skill, name: {en: A, hi: A}, category: digital, prerequisites: [b_skill]}
  - {id: b_skill, name: {en: B, hi: B}, category: digital, prerequisites: [a_skill]}
""",
        encoding="utf-8",
    )
    with factory() as s:
        rep = load_taxonomy(s, tmp_path / "skills.yaml", tmp_path / "none.yaml")[0]
        s.commit()
        edges = list(s.scalars(select(m.SkillPrerequisite)))
    assert len(edges) == 1
    assert any("cycle" in w for w in rep.warnings)


def test_missing_files_are_reported_not_fatal(factory, tmp_path):
    with factory() as s:
        reports = load_all(s, fixture_paths(skills=tmp_path / "x.yaml", roles=tmp_path / "y.yaml", exports_dir=tmp_path))
        s.commit()
    kinds = {r.kind: r.missing for r in reports}
    assert kinds["skills"] and kinds["roles"] and kinds["skill_demand"] and kinds["role_demand"]


def test_alembic_migration_runs_on_sqlite(tmp_path):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    upgrade(url)  # 0001 + 0002
    from coursedigi_backend.db import make_engine, make_sessionmaker

    engine = make_engine(url)
    with make_sessionmaker(engine)() as s:
        reports = load_all(s, fixture_paths())
        s.commit()
        assert s.scalar(select(func.count()).select_from(m.Course)) == 21
        for t in ("users", "user_answers", "course_progress", "outcomes"):
            assert s.execute(select(func.count()).select_from(m.Base.metadata.tables[t])).scalar() == 0
    assert all(not r.missing for r in reports)
    with make_sessionmaker(engine)() as s:  # 0004: roles.preferred_trades
        assert s.get(m.Role, "solar_technician").preferred_trades == ["electrician", "wireman", "electrical"]
    from coursedigi_backend.migrate import downgrade

    downgrade(url, "0003")  # drop roles.preferred_trades (batch mode on SQLite)
    downgrade(url, "0001")  # drop courses.mode (batch mode on SQLite)
    downgrade(url, "base")


def test_free_text_subjects_mapped_to_web_values(factory, tmp_path):
    roles = (FIX / "roles.yaml").read_text(encoding="utf-8").replace(
        "accepted_subjects: [computer, science]", 'accepted_subjects: ["computer science", "bca", "zoology"]'
    ).replace("accepted_subjects: [commerce]", 'accepted_subjects: ["astrology"]')
    (tmp_path / "roles.yaml").write_text(roles, encoding="utf-8")
    with factory() as s:
        rep = load_taxonomy(s, FIX / "skills.yaml", tmp_path / "roles.yaml")[1]
        s.commit()
        assert s.get(m.Role, "qa_tester").accepted_subjects == ["computer", "science"]
        assert s.get(m.Role, "accounts_assistant").accepted_subjects == []
    assert any("restriction DROPPED" in w for w in rep.warnings)


def test_course_mode_parsed(loaded):
    factory, reports = loaded
    with factory() as s:
        assert s.get(m.Course, "solar_computer_only").mode == "in_person"
        assert s.get(m.Course, "excel_advanced_nptel").mode is None  # invalid value
        assert s.get(m.Course, "pmgdisha").mode is None  # absent = online
    assert any("unknown mode 'teleport'" in w for r in reports for w in r.warnings)


def test_url_fragment_keeps_courses_on_one_catalogue_page_apart(factory, tmp_path):
    assert normalize_url("https://www.nsdc.example/catalogue/#iti_fitter") != normalize_url("https://nsdc.example/catalogue#iti_welder")
    assert normalize_url("https://www.nsdc.example/catalogue/#iti_fitter") == normalize_url("http://nsdc.example/catalogue#iti_fitter")
    rec = lambda cid: (  # noqa: E731
        f"  - {{id: {cid}, title: {{en: {cid}, hi: {cid}}}, provider: NSDC, url: 'https://nsdc.example/catalogue#{cid}', "
        "cost_inr: 0, total_hours: 10, languages: [hi], device: phone, skills: [sales_talk]}\n"
    )
    (tmp_path / "courses.yaml").write_text("courses:\n" + rec("iti_fitter") + rec("iti_welder"), encoding="utf-8")
    (tmp_path / "courses.jsonl").write_text(
        '{"id": "scr_fitter", "title": "F", "provider": "P", "url": "https://www.nsdc.example/catalogue/#iti_fitter", "skills": []}\n'
        '{"id": "scr_page", "title": "P", "provider": "P", "url": "https://nsdc.example/catalogue", "skills": []}\n',
        encoding="utf-8",
    )
    with factory() as s:
        load_taxonomy(s, FIX / "skills.yaml", FIX / "roles.yaml")
        reports = load_courses(s, tmp_path, tmp_path / "courses.jsonl")
        s.commit()
        assert s.get(m.Course, "iti_fitter") and s.get(m.Course, "iti_welder")
        assert s.get(m.Course, "scr_fitter") is None  # same page + same fragment -> curated wins
        assert s.get(m.Course, "scr_page") is not None  # the bare page is a different URL
    assert reports[-1].details["overridden_by_higher_precedence"] == 1


def test_role_preferred_subjects_and_min_training_hours(factory, tmp_path):
    roles = (FIX / "roles.yaml").read_text(encoding="utf-8").replace(
        "    required_skills: [accounting_basics, tally_gst, excel_basic]",
        "    required_skills: [accounting_basics, tally_gst, excel_basic]\n"
        "    preferred_subjects: [commerce, \"b.com\", astrology]\n    min_training_hours: 80",
    ).replace("    required_skills: [sales_talk, customer_handling]", "    required_skills: [sales_talk, customer_handling]\n    min_training_hours: lots")
    (tmp_path / "roles.yaml").write_text(roles, encoding="utf-8")
    with factory() as s:
        rep = load_taxonomy(s, FIX / "skills.yaml", tmp_path / "roles.yaml")[1]
        s.commit()
        acc = s.get(m.Role, "accounts_assistant")
        assert (acc.preferred_subjects, acc.min_training_hours) == (["commerce"], 80)
        assert s.get(m.Role, "data_entry").preferred_subjects is None  # not declared
        assert s.get(m.Role, "field_sales") is None  # bad min_training_hours -> row skipped
    assert any("astrology" in w for w in rep.warnings)


def test_role_preferred_trades(factory):
    from coursedigi_backend.recommender import load_snapshot

    with factory() as s:
        rep = load_taxonomy(s, FIX / "skills.yaml", FIX / "roles.yaml")[1]
        s.commit()
        assert s.get(m.Role, "solar_technician").preferred_trades == ["electrician", "wireman", "electrical"]
        assert s.get(m.Role, "data_entry").preferred_trades is None  # not declared
        snap = load_snapshot(s)
    assert snap.roles["solar_technician"].preferred_trades == ("electrician", "wireman", "electrical")
    assert snap.roles["data_entry"].preferred_trades == ()
    assert any("not_a_trade" in w for w in rep.warnings)  # unknown trade id dropped with a warning


def test_role_coverage_loader(factory, tmp_path):
    (tmp_path / "role_coverage.csv").write_text(
        "city_id,role_id,sampled,postings_found,window_start,window_end\n"
        "jaipur,tailor_x,1,0,,\n"                              # unknown role
        "jaipur,data_entry,0,5,2026-07-26,2026-09-24\n"         # postings but sampled=0 -> sampled + warning
        "jaipur,field_sales,true,0,,\n"                         # true/false accepted, empty window ok
        "jaipur,qa_tester,0,0,2026-07-26,2026-09-24\n",
        encoding="utf-8",
    )
    with factory() as s:
        load_taxonomy(s, FIX / "skills.yaml", FIX / "roles.yaml")
        from coursedigi_backend.loader import load_cities
        from coursedigi_backend.loader.demand import load_role_coverage

        load_cities(s, FIX / "cities.json")
        rep = load_role_coverage(s, tmp_path / "role_coverage.csv")
        s.commit()
        rows = {(r.city_id, r.role_id): (r.sampled, r.postings_found, r.window_start) for r in s.scalars(select(m.RoleCoverage))}
    assert rows[("jaipur", "data_entry")][:2] == (True, 5)
    assert rows[("jaipur", "field_sales")] == (True, 0, None)
    assert rows[("jaipur", "qa_tester")][:2] == (False, 0)
    assert rep.rows_skipped == 1 and any("treated as sampled" in w for w in rep.warnings)
    with factory() as s:  # absent file: reported, nothing deleted
        rep2 = load_role_coverage(s, tmp_path / "nope.csv")
        s.commit()
        assert rep2.missing and s.scalar(select(func.count()).select_from(m.RoleCoverage)) == 3


def test_max_training_hours_and_schedule_loaded(factory, tmp_path):
    roles = (FIX / "roles.yaml").read_text(encoding="utf-8").replace(
        "    required_skills: [sales_talk, customer_handling]",
        "    required_skills: [sales_talk, customer_handling]\n    max_training_hours: 90",
    ).replace(
        "    required_skills: [computer_basics, testing_basics]",
        "    required_skills: [computer_basics, testing_basics]\n    min_training_hours: 50\n    max_training_hours: 20",
    )
    (tmp_path / "roles.yaml").write_text(roles, encoding="utf-8")
    courses = (FIX / "curated" / "courses.yaml").read_text(encoding="utf-8").replace(
        "    mode: in_person", "    mode: in_person\n    schedule_hours_per_week: 30"
    ).replace("  - id: sales_hi\n", "  - id: sales_hi\n    schedule_hours_per_week: 99\n")
    (tmp_path / "courses.yaml").write_text(courses, encoding="utf-8")
    with factory() as s:
        rep = load_taxonomy(s, FIX / "skills.yaml", tmp_path / "roles.yaml")[1]
        crep = load_courses(s, tmp_path / "courses.yaml", None)[0]
        s.commit()
        assert s.get(m.Role, "field_sales").max_training_hours == 90
        assert s.get(m.Role, "qa_tester") is None  # min > max -> row skipped
        assert s.get(m.Course, "solar_computer_only").schedule_hours_per_week == 30
        assert s.get(m.Course, "sales_hi") is None  # schedule out of range -> row skipped
    assert any("min_training_hours 50 > max_training_hours 20" in w for w in rep.warnings)
    assert any("schedule_hours_per_week" in w for w in crep.warnings)
