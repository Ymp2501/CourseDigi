from __future__ import annotations

import shutil

from sqlalchemy import func, select

from coursedigi_backend import models as m
from coursedigi_backend.loader import load_all, load_courses, load_demand, load_taxonomy
from coursedigi_backend.loader.common import normalize_url
from coursedigi_backend.migrate import upgrade

from conftest import FIX, fixture_paths

TABLES = [
    m.Field, m.Skill, m.SkillPrerequisite, m.Role, m.RoleSkill, m.RoleKeyword, m.Course, m.CourseSkill,
    m.CoursePrerequisite, m.CourseField, m.City, m.SkillDemand, m.RoleDemand,
]


def counts(s):
    return {t.__tablename__: s.scalar(select(func.count()).select_from(t)) for t in TABLES}


def by_kind(reports):
    return {r.kind: r for r in reports}


def test_load_counts_and_bad_rows_skipped(loaded):
    _, reports = loaded
    r = by_kind(reports)
    assert (r["skills"].rows_loaded, r["skills"].rows_skipped) == (19, 2)
    assert (r["roles"].rows_loaded, r["roles"].rows_skipped) == (8, 2)
    assert (r["cities"].rows_loaded, r["cities"].rows_skipped) == (6, 2)
    assert (r["courses_curated"].rows_loaded, r["courses_curated"].rows_skipped) == (17, 1)
    # 6 lines: 1 bad JSON, 1 bad cost, 2 superseded by curated -> 2 kept
    assert (r["courses_scraped"].rows_read, r["courses_scraped"].rows_loaded, r["courses_scraped"].rows_skipped) == (6, 2, 2)
    assert r["courses_scraped"].details["superseded_by_curated"] == 2
    assert (r["skill_demand"].rows_loaded, r["skill_demand"].rows_skipped) == (7, 2)
    assert (r["role_demand"].rows_loaded, r["role_demand"].rows_skipped) == (10, 1)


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
        # one audit row per file per run: 7 files x 2 runs
        assert s.scalar(select(func.count()).select_from(m.DataLoad)) == 14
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
        load_courses(s, FIX / "courses.yaml", None)  # curated has https://example.org/excel-hi
        s.commit()
        assert not s.get(m.Course, "src_excel").active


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
    upgrade(url)
    from coursedigi_backend.db import make_engine, make_sessionmaker

    engine = make_engine(url)
    with make_sessionmaker(engine)() as s:
        reports = load_all(s, fixture_paths())
        s.commit()
        assert s.scalar(select(func.count()).select_from(m.Course)) == 19
        for t in ("users", "user_answers", "course_progress", "outcomes"):
            assert s.execute(select(func.count()).select_from(m.Base.metadata.tables[t])).scalar() == 0
    assert all(not r.missing for r in reports)
