"""Pydantic v2 models mirroring web/src/api/types.ts (camelCase on the wire).

Requests are validated with these; responses are built as plain dicts by the recommender
and passed through the response models so OpenAPI documents the exact web shapes.
Optional fields that are absent are omitted (TS `field?: T`), never sent as null.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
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
Budget = Literal["0", "1000", "5000", "more"]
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


class RoleMatch(Camel):
    role_id: str
    title: Bilingual
    reason: Bilingual
    demand: Bilingual
    fit: Literal["good", "stretch"]


class SkillRef(Camel):
    id: str
    name: Bilingual


class Course(Camel):
    id: str
    title: Bilingual
    provider: str
    url: str
    cost_inr: int
    cost_note: Optional[Bilingual] = None
    total_hours: int | float
    languages: list[Literal["hi", "en"]]
    device: Literal["phone", "computer"]
    credential: Bilingual
    recognition: Literal["government", "industry", "university", "completion"]
    prerequisites: list[str]
    skills: list[str]
    why_paid: Optional[Bilingual] = None
    free_alternative_id: Optional[str] = None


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


class ApiErrorBody(Camel):
    code: Literal["offline", "timeout", "server", "unauthorized", "not_found", "invalid_otp", "otp_expired", "validation", "guest_mode"]
    message: Optional[str] = None
