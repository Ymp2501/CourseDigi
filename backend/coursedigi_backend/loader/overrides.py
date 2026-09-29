"""Admin course overrides (table `course_overrides`, written by PATCH /admin/api/courses/{id}).

`load courses` loads the files first and then re-applies every override, so reloading data never
wipes an admin edit. Overrides for course ids that are not in the database are kept and reported.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import delete, inspect, select
from sqlalchemy.orm import Session

from ..cost_detail import COST_FIELDS
from ..models import Course, CourseField, CourseOverride, CoursePrerequisite, CourseSkill, Field, Skill
from .common import LoadReport, normalize_url, record_load, url_hash

# Everything an admin may edit. Link lists (skills, fields, prerequisites) live in link tables.
SCALAR_FIELDS = (
    "title_en", "title_hi", "url", "cost_inr", "cost_note_en", "cost_note_hi", *COST_FIELDS, "total_hours", "languages", "device",
    "mode", "schedule_hours_per_week", "credential_en", "credential_hi", "recognition", "level", "free_alternative_id",
    "why_paid_en", "why_paid_hi", "verified", "verified_at", "notes", "active",
)
LINK_FIELDS = ("skills", "fields", "prerequisites")
EDITABLE_FIELDS = SCALAR_FIELDS + LINK_FIELDS


def links(session: Session, course_id: str) -> dict[str, list[str]]:
    return {
        "skills": list(session.scalars(select(CourseSkill.skill_id).where(CourseSkill.course_id == course_id).order_by(CourseSkill.skill_id))),
        "fields": list(session.scalars(select(CourseField.field_id).where(CourseField.course_id == course_id).order_by(CourseField.field_id))),
        "prerequisites": list(session.scalars(
            select(CoursePrerequisite.prerequisite_id).where(CoursePrerequisite.course_id == course_id).order_by(CoursePrerequisite.prerequisite_id)
        )),
    }


def compute_complete(course: Course, skill_ids: list[str], known_skills: set[str]) -> bool:
    """Same rule as the loader: cost, hours, languages, device and >= 1 known skill."""
    return bool(
        course.cost_inr is not None and course.total_hours is not None and course.languages and course.device
        and any(s in known_skills for s in skill_ids)
    )


def apply_fields(session: Session, course: Course, values: dict[str, Any]) -> list[str]:
    """Write override values onto a live course row (+ link tables) and recompute is_complete.
    Unknown references (skills, fields, courses) are dropped with a warning, like the loader does."""
    warnings: list[str] = []
    known_skills = set(session.scalars(select(Skill.id).where(Skill.active.is_(True))))
    for k, v in values.items():
        if k not in SCALAR_FIELDS:
            continue
        if k == "verified_at":
            v = dt.date.fromisoformat(v) if isinstance(v, str) and v else None
        elif k == "free_alternative_id" and v is not None and (v == course.id or session.get(Course, v) is None):
            warnings.append(f"{course.id}: free_alternative_id {v!r} is not a known course (dropped)")
            v = None
        elif k == "url":
            course.url_normalized = normalize_url(v)
            course.url_hash = url_hash(v)
        setattr(course, k, v)
    if "skills" in values:
        keep = [s for s in dict.fromkeys(values["skills"] or []) if s in known_skills]
        warnings += [f"{course.id}: unknown skill {s!r} dropped" for s in values["skills"] or [] if s not in known_skills]
        session.execute(delete(CourseSkill).where(CourseSkill.course_id == course.id))
        _insert(session, CourseSkill, [dict(course_id=course.id, skill_id=s) for s in keep])
    if "fields" in values:
        known_fields = set(session.scalars(select(Field.id)))
        keep = [f for f in dict.fromkeys(values["fields"] or []) if f in known_fields]
        warnings += [f"{course.id}: unknown field {f!r} dropped" for f in values["fields"] or [] if f not in known_fields]
        session.execute(delete(CourseField).where(CourseField.course_id == course.id))
        _insert(session, CourseField, [dict(course_id=course.id, field_id=f) for f in keep])
    if "prerequisites" in values:
        wanted = list(dict.fromkeys(values["prerequisites"] or []))
        known = set(session.scalars(select(Course.id).where(Course.id.in_(wanted or [""]))))
        keep = [p for p in wanted if p in known and p != course.id]
        warnings += [f"{course.id}: unknown prerequisite course {p!r} dropped" for p in wanted if p not in keep]
        session.execute(delete(CoursePrerequisite).where(CoursePrerequisite.course_id == course.id))
        _insert(session, CoursePrerequisite, [dict(course_id=course.id, prerequisite_id=p) for p in keep])
    session.flush()
    course.is_complete = compute_complete(course, links(session, course.id)["skills"], known_skills)
    session.flush()
    return warnings


def _insert(session: Session, model, rows: list[dict[str, Any]]) -> None:
    if rows:
        session.execute(model.__table__.insert(), rows)


def overrides_table_exists(session: Session) -> bool:
    return inspect(session.connection()).has_table(CourseOverride.__tablename__)


def apply_course_overrides(session: Session) -> LoadReport | None:
    """Re-apply every stored override after a course load. Returns None when there are none."""
    if not overrides_table_exists(session):
        return None
    overrides = list(session.scalars(select(CourseOverride).order_by(CourseOverride.course_id)))
    if not overrides:
        return None
    rep = LoadReport("course_overrides", "db:course_overrides")
    unknown: list[str] = []
    for ov in overrides:
        rep.rows_read += 1
        course = session.get(Course, ov.course_id)
        if course is None:
            unknown.append(ov.course_id)
            rep.warn(f"override for unknown course id {ov.course_id!r} kept (not applied)")
            continue
        for w in apply_fields(session, course, dict(ov.fields or {})):
            rep.warn(w)
        rep.rows_loaded += 1
    rep.rows_skipped = len(unknown)
    rep.details["unknown_course_ids"] = len(unknown)
    record_load(session, rep)
    return rep
