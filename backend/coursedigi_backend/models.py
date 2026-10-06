"""SQLAlchemy 2.0 typed ORM models.

The same models run on MySQL 8 (production) and SQLite (tests), so only portable column
types are used. MySQL-specific table options (InnoDB, utf8mb4 / utf8mb4_0900_ai_ci) are
passed as dialect kwargs, which other dialects ignore.

Bilingual text is stored as separate `<name>_en` / `<name>_hi` columns.
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

MYSQL_TABLE_ARGS: dict[str, Any] = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_0900_ai_ci",
}

ID = String(64)  # all taxonomy ids are lowercase snake_case ASCII
COURSE_ID = String(191)  # scraped ids are "<source>_<source_course_id>", can be longer
NAME = String(255)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


def _args(*items: Any) -> tuple[Any, ...]:
    return (*items, MYSQL_TABLE_ARGS)


# ---------------------------------------------------------------- taxonomy


class Field(Base):
    __tablename__ = "fields"
    __table_args__ = _args()

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name_en: Mapped[str] = mapped_column(NAME)
    name_hi: Mapped[str] = mapped_column(NAME)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class SkillGroup(Base):
    """skills.yaml `skill_groups` (migration 0010): headings for the "learn a skill" catalogue, in file order."""

    __tablename__ = "skill_groups"
    __table_args__ = _args()

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    title_en: Mapped[str] = mapped_column(NAME)
    title_hi: Mapped[str] = mapped_column(NAME)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Skill(Base):
    __tablename__ = "skills"
    __table_args__ = _args(Index("ix_skills_onboarding", "onboarding", "sort_order"))

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name_en: Mapped[str] = mapped_column(NAME)
    name_hi: Mapped[str] = mapped_column(NAME)
    # Optional onboarding-checklist wording; falls back to name_* when empty.
    label_en: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    label_hi: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    hint_en: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    hint_hi: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    category: Mapped[str] = mapped_column(String(16))
    level: Mapped[int] = mapped_column(Integer, default=1)
    onboarding: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    keywords: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # "learn a skill" mode (migration 0010): skill_groups id (NULL / unknown = "other") and
    # "after this you can ..." lines [{en, hi}, ...] (NULL = none)
    group_id: Mapped[Optional[str]] = mapped_column(ID, nullable=True)
    can_do: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)


class SkillPrerequisite(Base):
    __tablename__ = "skill_prerequisites"
    __table_args__ = _args(Index("ix_skill_prereq_prereq", "prerequisite_id"))

    skill_id: Mapped[str] = mapped_column(ID, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    prerequisite_id: Mapped[str] = mapped_column(ID, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = _args(Index("ix_roles_field", "field_id"))

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    field_id: Mapped[str] = mapped_column(ID, ForeignKey("fields.id"))
    title_en: Mapped[str] = mapped_column(NAME)
    title_hi: Mapped[str] = mapped_column(NAME)
    summary_en: Mapped[str] = mapped_column(Text)
    summary_hi: Mapped[str] = mapped_column(Text)
    min_qualification: Mapped[str] = mapped_column(String(16))
    accepted_subjects: Mapped[list[Any]] = mapped_column(JSON, default=list)
    # soft preference (migration 0003): boosts the role when the user's subject matches
    preferred_subjects: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)
    # soft preference (migration 0004): boosts the role when the user's ITI trade / diploma branch matches
    preferred_trades: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)
    # minimum training hours a roadmap should reach for this role (NULL = config default)
    min_training_hours: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # training-hours budget for a sensible path (NULL = config default by field; migration 0006)
    max_training_hours: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    requires_teaching_qual: Mapped[list[Any]] = mapped_column(JSON, default=list)
    english_min: Mapped[str] = mapped_column(String(8))
    device_min: Mapped[str] = mapped_column(String(16))
    interests: Mapped[list[Any]] = mapped_column(JSON, default=list)
    salary_min_inr: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    salary_max_inr: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # short English job-search words for external job-search links (NULL = derived from title; migration 0008)
    search_phrase: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class RoleSkill(Base):
    __tablename__ = "role_skills"
    __table_args__ = _args(Index("ix_role_skills_skill", "skill_id"))

    role_id: Mapped[str] = mapped_column(ID, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ID, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    importance: Mapped[str] = mapped_column(String(8))  # required | nice
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class RoleKeyword(Base):
    __tablename__ = "role_keywords"
    __table_args__ = _args()

    role_id: Mapped[str] = mapped_column(ID, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    lang: Mapped[str] = mapped_column(String(2), primary_key=True)
    keyword: Mapped[str] = mapped_column(String(191), primary_key=True)


# ---------------------------------------------------------------- courses


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = _args(
        Index("ix_courses_url_hash", "url_hash"),
        Index("ix_courses_recommendable", "active", "is_complete"),
        Index("ix_courses_source", "source"),
        Index("ix_courses_origin", "origin"),
    )

    id: Mapped[str] = mapped_column(COURSE_ID, primary_key=True)
    title_en: Mapped[str] = mapped_column(String(512))
    title_hi: Mapped[str] = mapped_column(String(512))
    provider: Mapped[str] = mapped_column(NAME)
    url: Mapped[str] = mapped_column(Text)
    url_normalized: Mapped[str] = mapped_column(Text)
    url_hash: Mapped[str] = mapped_column(String(64))  # sha256 of url_normalized (indexable)
    cost_inr: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_note_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cost_note_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # how cost_inr (always the TOTAL) is made up; paid courses only, NULL otherwise (migration 0009, CONTRACT §3)
    cost_type: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # one_time|subscription|per_exam|per_year
    cost_estimate: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)  # true = our estimate, not a published price
    monthly_inr: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # subscription
    months: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)  # subscription: [min, max]
    yearly_inr: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # per_year
    years: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # per_year
    free_trial_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    financial_aid: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    audit_free: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    total_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    languages: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)
    device: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    # delivery: online | in_person (training centre) | blended ; NULL = online (migration 0002)
    mode: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    # centre timetable for in_person/blended courses (NULL = config default; migration 0006)
    schedule_hours_per_week: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    credential_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    credential_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recognition: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    free_alternative_id: Mapped[Optional[str]] = mapped_column(COURSE_ID, nullable=True)
    why_paid_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    why_paid_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # NULL = the url opens the course itself; "portal" = a site where link_hint says what to do (migration 0011)
    link_kind: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    link_hint_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    link_hint_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    level: Mapped[int] = mapped_column(Integer, default=1)
    # how deep the course teaches each of its skills: {skill_id: basic|intermediate|advanced} (migration 0010).
    # NULL / missing skill = inferred from level + total_hours (recommender/snapshot.py infer_depth)
    skill_depth: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    skills_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # provenance
    source: Mapped[str] = mapped_column(String(64))  # record's `source` (curated | <scraper source>)
    # which input file the row came from: "curated:courses.yaml", "curated:courses_web.yaml", "scraped:courses.jsonl"
    origin: Mapped[str] = mapped_column(String(191))
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_at: Mapped[Optional[dt.date]] = mapped_column(Date, nullable=True)
    fetched_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    raw_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # computed by the loader: cost, hours, languages, device and >=1 known skill are all present
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    # false when the course vanished from its source file or was superseded by a curated record
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class CourseSkill(Base):
    __tablename__ = "course_skills"
    __table_args__ = _args(Index("ix_course_skills_skill", "skill_id"))

    course_id: Mapped[str] = mapped_column(COURSE_ID, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ID, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)


class CoursePrerequisite(Base):
    __tablename__ = "course_prerequisites"
    __table_args__ = _args(Index("ix_course_prereq_prereq", "prerequisite_id"))

    course_id: Mapped[str] = mapped_column(COURSE_ID, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    prerequisite_id: Mapped[str] = mapped_column(COURSE_ID, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)


class CourseField(Base):
    __tablename__ = "course_fields"
    __table_args__ = _args(Index("ix_course_fields_field", "field_id"))

    course_id: Mapped[str] = mapped_column(COURSE_ID, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    field_id: Mapped[str] = mapped_column(ID, ForeignKey("fields.id", ondelete="CASCADE"), primary_key=True)


# ---------------------------------------------------------------- places & demand


class City(Base):
    __tablename__ = "cities"
    __table_args__ = _args(Index("ix_cities_state", "state_en"))

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name_en: Mapped[str] = mapped_column(NAME)
    name_hi: Mapped[str] = mapped_column(NAME)
    state_en: Mapped[str] = mapped_column(NAME)
    state_hi: Mapped[str] = mapped_column(NAME)
    aliases: Mapped[list[Any]] = mapped_column(JSON, default=list)
    tier: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class SkillDemand(Base):
    __tablename__ = "skill_demand"
    __table_args__ = _args(
        UniqueConstraint("city_id", "role_id", "skill_id", name="uq_skill_demand_city_role_skill"),
        Index("ix_skill_demand_role", "role_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    city_id: Mapped[str] = mapped_column(ID, ForeignKey("cities.id", ondelete="CASCADE"))
    role_id: Mapped[str] = mapped_column(ID, ForeignKey("roles.id", ondelete="CASCADE"))
    skill_id: Mapped[str] = mapped_column(ID, ForeignKey("skills.id", ondelete="CASCADE"))
    postings_with_skill: Mapped[int] = mapped_column(Integer)
    postings_total: Mapped[int] = mapped_column(Integer)
    share: Mapped[float] = mapped_column(Float)
    window_start: Mapped[dt.date] = mapped_column(Date)
    window_end: Mapped[dt.date] = mapped_column(Date)


class RoleDemand(Base):
    __tablename__ = "role_demand"
    __table_args__ = _args(Index("ix_role_demand_role", "role_id"))

    city_id: Mapped[str] = mapped_column(ID, ForeignKey("cities.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[str] = mapped_column(ID, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    postings_total: Mapped[int] = mapped_column(Integer)
    window_start: Mapped[dt.date] = mapped_column(Date)
    window_end: Mapped[dt.date] = mapped_column(Date)


class RoleCoverage(Base):
    """Which roles the scraper actually looked for in each city (exports/role_coverage.csv).
    sampled = False means "never searched": its absence from role_demand is unknown, not zero."""

    __tablename__ = "role_coverage"
    __table_args__ = _args(Index("ix_role_coverage_role", "role_id"))

    city_id: Mapped[str] = mapped_column(ID, ForeignKey("cities.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[str] = mapped_column(ID, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    sampled: Mapped[bool] = mapped_column(Boolean)
    postings_found: Mapped[int] = mapped_column(Integer, default=0)
    window_start: Mapped[Optional[dt.date]] = mapped_column(Date, nullable=True)
    window_end: Mapped[Optional[dt.date]] = mapped_column(Date, nullable=True)


class JobListing(Base):
    """Recent individual job postings (scraper exports/job_listings.csv, CONTRACT §4b; migration 0008).
    ONLY from reuse-friendly sources (government NCS, employer career pages / ATS APIs) - never job boards.
    Text is copied verbatim from the source (PII-scrubbed by the scraper, re-checked by the loader).
    `listed_on` = posted_on, else seen_on: the date the 30-day window of /jobs is applied to."""

    __tablename__ = "job_listings"
    __table_args__ = _args(
        Index("ix_job_listings_city_role", "city_id", "role_id", "listed_on"),
        Index("ix_job_listings_role", "role_id", "listed_on"),
        Index("ix_job_listings_listed_on", "listed_on"),
    )

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    city_id: Mapped[str] = mapped_column(ID, ForeignKey("cities.id", ondelete="CASCADE"))
    role_id: Mapped[str] = mapped_column(ID, ForeignKey("roles.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(512))
    company: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    locality: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    salary_text: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    experience_text: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    employment_type: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    posted_on: Mapped[Optional[dt.date]] = mapped_column(Date, nullable=True)
    seen_on: Mapped[dt.date] = mapped_column(Date)
    listed_on: Mapped[dt.date] = mapped_column(Date)
    url: Mapped[str] = mapped_column(Text)
    source_domain: Mapped[str] = mapped_column(NAME)
    source: Mapped[str] = mapped_column(ID)  # scraper source name (ncs | schema_org | greenhouse | lever | ashby)


class JobPostCount(Base):
    """Postings per city, role and day from ALL sources (scraper exports/job_post_counts.csv; migration 0008).
    Counts only - no titles, employers or links. `day` = posted date, else the date first seen."""

    __tablename__ = "job_post_counts"
    __table_args__ = _args(Index("ix_job_post_counts_role", "role_id", "day"))

    city_id: Mapped[str] = mapped_column(ID, ForeignKey("cities.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[str] = mapped_column(ID, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    count: Mapped[int] = mapped_column(Integer)


class DataLoad(Base):
    """Audit row for every file a loader reads. The recommender cache keys on max(id)."""

    __tablename__ = "data_loads"
    __table_args__ = _args(Index("ix_data_loads_kind", "kind", "loaded_at"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(32))  # skills | roles | cities | courses_curated | courses_scraped | skill_demand | role_demand | job_listings | job_post_counts
    source_file: Mapped[str] = mapped_column(String(1024))
    sha256: Mapped[str] = mapped_column(String(64))
    rows_read: Mapped[int] = mapped_column(Integer, default=0)
    rows_loaded: Mapped[int] = mapped_column(Integer, default=0)
    rows_skipped: Mapped[int] = mapped_column(Integer, default=0)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    loaded_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())


# ---------------------------------------------------------------- user tables (PLACEHOLDERS)
# Created empty so the schema matches web/src/api/types.ts. Auth, accounts and progress
# endpoints are NOT implemented in v1 (they return 501); nothing writes these tables yet.


class User(Base):
    __tablename__ = "users"
    __table_args__ = _args(UniqueConstraint("contact_kind", "contact_value", name="uq_users_contact"))

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    contact_kind: Mapped[str] = mapped_column(String(8))  # phone | email
    contact_value: Mapped[str] = mapped_column(String(191))
    year_of_birth: Mapped[int] = mapped_column(Integer)
    consent_status: Mapped[str] = mapped_column(String(16))  # not_needed|required|pending|approved|declined
    parent_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    selected_role_id: Mapped[Optional[str]] = mapped_column(ID, ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    reminders_on: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())


class UserAnswers(Base):
    __tablename__ = "user_answers"
    __table_args__ = _args()

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    answers: Mapped[dict[str, Any]] = mapped_column(JSON)  # web `Answers` object as-is (camelCase)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class CourseProgressRow(Base):
    __tablename__ = "course_progress"
    __table_args__ = _args(Index("ix_course_progress_course", "course_id"))

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    course_id: Mapped[str] = mapped_column(COURSE_ID, ForeignKey("courses.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))  # not_started|in_progress|finished|stopped
    stop_reason: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    certificate_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_checkin_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)


class OutcomeRow(Base):
    __tablename__ = "outcomes"
    __table_args__ = _args(Index("ix_outcomes_user", "user_id"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"))
    got_interview: Mapped[bool] = mapped_column(Boolean)
    got_job: Mapped[bool] = mapped_column(Boolean)
    role_id: Mapped[Optional[str]] = mapped_column(ID, ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    other_role: Mapped[Optional[str]] = mapped_column(NAME, nullable=True)
    monthly_salary_inr: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    submitted_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())


# ---------------------------------------------------------------- admin area (migration 0007)
# Password-protected admin UI (admin/) + /admin/api. Passwords are scrypt hashes; sessions store
# only sha256(token). See coursedigi_backend/admin/ and admin/README.md.


class AdminUser(Base):
    __tablename__ = "admin_users"
    __table_args__ = _args(UniqueConstraint("username", name="uq_admin_users_username"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(191))
    password_hash: Mapped[str] = mapped_column(String(255))  # scrypt$n$r$p$salt_b64$hash_b64
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    last_login_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)


class AdminSession(Base):
    __tablename__ = "admin_sessions"
    __table_args__ = _args(
        UniqueConstraint("token_hash", name="uq_admin_sessions_token_hash"),
        Index("ix_admin_sessions_admin", "admin_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64))  # sha256 hex of the cookie token; the token itself is never stored
    admin_id: Mapped[int] = mapped_column(Integer, ForeignKey("admin_users.id", ondelete="CASCADE"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime)  # absolute limit (24h)
    last_seen_at: Mapped[dt.datetime] = mapped_column(DateTime)  # idle limit (8h) counts from here
    ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class AdminAudit(Base):
    __tablename__ = "admin_audit"
    __table_args__ = _args(Index("ix_admin_audit_entity", "entity", "entity_id"), Index("ix_admin_audit_at", "at"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admin_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(64))  # login | logout | course.update | course.override_removed | user.* ...
    entity: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(191), nullable=True)
    before: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    after: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())


class CourseOverride(Base):
    """Admin edits to a course, re-applied by `load courses` after the files are loaded.
    No FK to courses on purpose: an override survives its course disappearing from the files."""

    __tablename__ = "course_overrides"
    __table_args__ = _args()

    course_id: Mapped[str] = mapped_column(COURSE_ID, primary_key=True)
    fields: Mapped[dict[str, Any]] = mapped_column(JSON)  # {field: value} in PATCH form (snake_case)
    updated_by: Mapped[Optional[str]] = mapped_column(String(191), nullable=True)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
