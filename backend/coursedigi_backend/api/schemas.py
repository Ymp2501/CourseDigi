"""Pydantic v2 models mirroring web/src/api/types.ts (camelCase on the wire).

Requests are validated with these; responses are built as plain dicts by the recommender
and passed through the response models so OpenAPI documents the exact web shapes.
Optional fields that are absent are omitted (TS `field?: T`), never sent as null.
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel


class Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")


class Bilingual(Camel):
    hi: str
    en: str


# ---------------------------------------------------------------- requests

Qualification = Literal["class12", "iti", "diploma", "graduate", "engineering", "postgraduate", "other"]
Subject = Literal["commerce", "arts", "science", "computer", "education", "other"]
TeachingQual = Literal["bed", "deled", "ctet", "stet", "none"]
EnglishLevel = Literal["low", "medium", "high"]
Device = Literal["phone", "shared_computer", "own_computer"]
Relocation = Literal["city", "state", "india"]
Hours = Literal["lt5", "5to10", "10to20", "20plus"]
# rupees for 6 months as digits ("0", "1500", "7500"; the web slider) or "more" (no limit). Older band values fit too.
Budget = Annotated[str, StringConstraints(pattern=r"^(\d{1,7}|more)$")]
Interest = Literal["computers", "people", "numbers", "teaching", "field"]


class AnswersIn(Camel):
    """web `Answers`. Unknown skill ids are accepted and ignored by the recommender."""

    qualification: Optional[Qualification] = None
    subject: Optional[Subject] = None
    # ITI trade / diploma branch (shared/CONTRACT.md §2). Free string on purpose: an unknown value
    # (e.g. a trade added in a newer web build) is ignored by the recommender, not rejected.
    trade: Optional[str] = None
    teaching_quals: Optional[list[TeachingQual]] = None
    skills: Optional[list[str]] = None
    english: Optional[EnglishLevel] = None
    device: Optional[Device] = None
    city_id: Optional[str] = None
    relocation: Optional[Relocation] = None
    hours: Optional[Hours] = None
    budget: Optional[Budget] = None
    interests: Optional[list[Interest]] = None


class RoadmapPreviewIn(Camel):
    answers: AnswersIn
    role_id: Optional[str] = None


# ---------------------------------------------------------------- responses


class SkillOption(Camel):
    id: str
    label: Bilingual
    hint: Optional[Bilingual] = None


class SkillsConfig(Camel):
    version: int
    skills: list[SkillOption]


class City(Camel):
    id: str
    name: Bilingual
    state: Bilingual


class RoleSummary(Camel):
    id: str
    title: Bilingual


class JobListing(Camel):
    """A recent posting from a reuse-friendly source (GET /jobs, roadmap `roles[].recentJobs`): government NCS or
    an employer's own career page / ATS. Free text is verbatim (not translated); null = unknown."""

    id: str
    title: str
    company: Optional[str]
    locality: Optional[str]
    city_id: str
    city_name: Bilingual
    salary_text: Optional[str]
    experience_text: Optional[str]
    employment_type: Optional[str]
    date: str  # ISO date: posted, else first seen by the scraper
    date_kind: Literal["posted", "seen"]
    days_ago: int
    url: str
    source_domain: str
    role_id: str
    role_title: Bilingual
    source_kind: Optional[Literal["official", "employer", "board"]] = None  # "board" when job-board sources are listable
    source_name: Optional[str] = None  # "National Career Service", else the employer


class SearchLink(Camel):
    """A link to an external job-search page for a role/field + city (nothing is copied from the site)."""

    site: str
    label: Bilingual
    url: str


class RoleMatch(Camel):
    role_id: str
    title: Bilingual
    reason: Bilingual
    demand: Bilingual
    fit: Literal["good", "stretch"]
    # up to 3 recent postings for this role near the learner (last 30 days) + how many there are there
    recent_jobs: Optional[list[JobListing]] = None
    jobs_count: Optional[int] = None
    jobs_as_of: Optional[str] = None  # YYYY-MM-DD, last day of the 30-day job window
    search_links: Optional[list[SearchLink]] = None


class SkillRef(Camel):
    id: str
    name: Bilingual


class Course(Camel):
    id: str
    title: Bilingual
    provider: str
    url: str
    cost_inr: int  # always the TOTAL cost for the whole course
    # how the total is made up (paid courses only; CONTRACT §3 "Cost detail")
    cost_type: Optional[Literal["one_time", "subscription", "per_exam", "per_year"]] = None
    cost_estimate: Optional[bool] = None
    monthly_inr: Optional[int] = None
    months: Optional[list[int]] = None
    yearly_inr: Optional[int] = None
    years: Optional[int] = None
    free_trial_days: Optional[int] = None
    financial_aid: Optional[bool] = None
    audit_free: Optional[bool] = None
    cost_note: Optional[Bilingual] = None
    # "portal": url is a website, not the course page; link_hint says what to do there
    link_kind: Optional[Literal["portal"]] = None
    link_hint: Optional[Bilingual] = None
    total_hours: int | float
    languages: list[Literal["hi", "en"]]
    device: Literal["phone", "computer"]
    credential: Bilingual
    recognition: Literal["government", "industry", "university", "completion"]
    prerequisites: list[str]
    skills: list[str]
    why_paid: Optional[Bilingual] = None
    free_alternative_id: Optional[str] = None


class FieldSummary(Camel):
    """GET /fields item."""

    id: str
    title: Bilingual
    course_count: int
    free_count: int
    role_count: int


class FieldRef(Camel):
    id: str
    title: Bilingual


class FieldCourse(Course):
    """A course in a field list: the roadmap Course, but `skills` = names of the field skills it teaches
    (most-wanted first, max 5) and `relevance` = how many distinct field skills it teaches."""

    skills: list[Bilingual]  # type: ignore[assignment]
    relevance: int


class FieldCourses(Camel):
    field: FieldRef
    total: int
    courses: list[FieldCourse]


class JobsPage(Camel):
    total: int  # all posts in the window (counts from every source)
    window_days: int
    as_of: str
    jobs: list[JobListing]  # listable postings only (government / employer sources; never job boards)
    search_links: list[SearchLink]


class Stats(Camel):
    """GET /stats: live numbers for the landing page (backend addition, used by the web hybrid mode)."""

    courses: int
    free_courses: int
    paid_courses: int
    hindi_courses: int
    skills: int
    roles: int
    fields: int
    job_cities: int
    job_posts: int


class JobCity(Camel):
    city_id: str
    name: Bilingual
    count: int


class CourseTitle(Camel):
    """GET /courses?ids= item (backend addition, used by the web hybrid mode)."""

    id: str
    title: Bilingual


class FreeAlternative(Camel):
    id: str
    title: Bilingual


class RoadmapStep(Camel):
    course: Course
    weeks: int
    after: list[Bilingual]
    free_alternative: Optional[FreeAlternative] = None


class Gap(Camel):
    have: list[SkillRef]
    need: list[SkillRef]


class Roadmap(Camel):
    roles: list[RoleMatch]
    selected_role_id: Optional[str] = Field(...)
    gap: Gap
    steps: list[RoadmapStep]
    total_weeks: int
    total_cost_inr: int
    weekly_hours: int
    notes: list[Bilingual]


# ---------------------------------------------------------------- "learn a skill" mode (backend addition)

SkillLevel = Literal["none", "some", "confident"]
SkillGoal = Literal["basics", "confident", "certificate"]
SkillLanguage = Literal["hi", "en", "any"]
Depth = Literal["basic", "intermediate", "advanced"]


class SkillAnswersIn(Camel):
    """Answers only - no personal data. language/hours/budget default to any / 5to10 / 0."""

    level: SkillLevel
    goal: SkillGoal
    device: Device
    language: SkillLanguage = "any"
    hours: Hours = "5to10"
    budget: Budget = "0"


class SkillRoadmapPreviewIn(Camel):
    skill_id: str = Field(..., min_length=1, max_length=64)
    answers: SkillAnswersIn


class CatalogSkill(Camel):
    id: str
    label: Bilingual
    course_count: int
    free_count: int
    hindi_count: int


class SkillGroupOut(Camel):
    id: str
    title: Bilingual
    skills: list[CatalogSkill]


class SkillsCatalog(Camel):
    groups: list[SkillGroupOut]


class SkillGroupRef(Camel):
    id: str
    title: Bilingual


class SkillInfo(Camel):
    id: str
    label: Bilingual
    group: SkillGroupRef


class SkillRoadmapStep(RoadmapStep):
    depth: Depth


class RoleRef(Camel):
    role_id: str
    title: Bilingual


class SkillRoadmap(Camel):
    kind: Literal["skill"]
    skill: SkillInfo
    steps: list[SkillRoadmapStep]
    total_weeks: int
    total_cost_inr: int
    weekly_hours: int
    notes: list[Bilingual]
    can_do: list[Bilingual]
    prereqs_added: list[Bilingual]
    used_in_roles: list[RoleRef]
    goal_reached: bool


class ApiErrorBody(Camel):
    code: Literal["offline", "timeout", "server", "unauthorized", "not_found", "invalid_otp", "otp_expired", "validation", "guest_mode"]
    message: Optional[str] = None
