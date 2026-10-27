"""In-memory, read-only snapshot of everything the recommender needs.

The engine is a set of pure functions over a `Snapshot`, so it can be unit-tested without
a database (build a Snapshot by hand, or load one from SQLite). `SnapshotCache` reloads the
snapshot from the DB only when `max(data_loads.id)` changes, i.e. after a loader run.
"""
from __future__ import annotations

import datetime as dt
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from .. import models as m
from .config import RecConfig


@dataclass(frozen=True)
class Bi:
    en: str
    hi: str

    def json(self) -> dict[str, str]:
        return {"hi": self.hi, "en": self.en}

    @staticmethod
    def of(en: str | None, hi: str | None, fallback: str = "") -> "Bi":
        en = en or hi or fallback
        return Bi(en=en, hi=hi or en)


DEPTHS = ("basic", "intermediate", "advanced")
OTHER_GROUP = "other"  # skills without a (known) skills.yaml `group`


def infer_depth(level: int, total_hours: float) -> str:
    """Depth of a course without an explicit `skill_depth` entry: level <= 1 or <= 10 h -> basic;
    >= 80 h or level >= 3 -> advanced; else intermediate."""
    if level <= 1 or total_hours <= 10:
        return "basic"
    if total_hours >= 80 or level >= 3:
        return "advanced"
    return "intermediate"


@dataclass(frozen=True)
class SkillGroupDef:
    id: str
    title: Bi
    sort_order: int = 0


@dataclass(frozen=True)
class SkillDef:
    id: str
    name: Bi
    category: str
    level: int
    prerequisites: tuple[str, ...] = ()
    onboarding: bool = False
    sort_order: int = 0
    label: Bi | None = None
    hint: Bi | None = None
    group: str = OTHER_GROUP  # skill_groups id ("other" when absent / unknown)
    can_do: tuple[Bi, ...] = ()


@dataclass(frozen=True)
class RoleDef:
    id: str
    field: str
    title: Bi
    summary: Bi
    min_qualification: str = "other"
    accepted_subjects: tuple[str, ...] = ()
    requires_teaching_qual: tuple[str, ...] = ()
    english_min: str = "low"
    device_min: str = "phone"
    interests: tuple[str, ...] = ()
    required_skills: tuple[str, ...] = ()
    nice_skills: tuple[str, ...] = ()
    sort_order: int = 0
    preferred_subjects: tuple[str, ...] = ()
    preferred_trades: tuple[str, ...] = ()
    min_training_hours: int | None = None
    max_training_hours: int | None = None
    search_phrase: str | None = None  # external job-search words (None = derived from the title)


@dataclass(frozen=True)
class CourseDef:
    id: str
    title: Bi
    provider: str
    url: str
    cost_inr: int
    total_hours: float
    languages: tuple[str, ...]
    device: str  # phone | computer
    skills: tuple[str, ...]
    credential: Bi | None = None
    recognition: str | None = None
    cost_note: Bi | None = None
    prerequisites: tuple[str, ...] = ()
    fields: tuple[str, ...] = ()
    free_alternative_id: str | None = None
    why_paid: Bi | None = None
    level: int = 1
    link_kind: str | None = None  # None = url opens the course; "portal" = a site (see link_hint)
    link_hint: Bi | None = None
    mode: str | None = None  # online | in_person | blended ; None = online
    schedule_hours_per_week: float | None = None  # centre timetable (in_person / blended)
    # how cost_inr (the total) is made up — CONTRACT §3 "Cost detail"; paid courses only
    cost_type: str | None = None  # one_time | subscription | per_exam | per_year ; None = one_time
    cost_estimate: bool | None = None
    monthly_inr: int | None = None
    months: tuple[int, ...] | None = None
    yearly_inr: int | None = None
    years: int | None = None
    free_trial_days: int | None = None
    financial_aid: bool | None = None
    audit_free: bool | None = None
    # explicit depth per taught skill (courses `skill_depth`); ((skill_id, depth), ...)
    skill_depth: tuple[tuple[str, str], ...] = ()

    @property
    def in_person(self) -> bool:
        return self.mode in ("in_person", "blended")

    def depth(self, skill_id: str) -> str:
        """basic | intermediate | advanced for one skill the course teaches (explicit, else inferred)."""
        for s, d in self.skill_depth:
            if s == skill_id:
                return d
        return infer_depth(self.level, self.total_hours)


@dataclass(frozen=True)
class CityDef:
    id: str
    name: Bi
    state: Bi
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class FieldDef:
    id: str
    name: Bi
    sort_order: int = 0


@dataclass(frozen=True)
class JobDef:
    """One row of job_listings (scraper exports/job_listings.csv). `listed_on` = posted_on, else seen_on."""

    id: str
    city_id: str
    role_id: str
    title: str
    url: str
    source_domain: str
    listed_on: dt.date
    posted_on: dt.date | None = None
    seen_on: dt.date | None = None
    company: str | None = None
    locality: str | None = None
    salary_text: str | None = None
    experience_text: str | None = None
    employment_type: str | None = None
    source: str = ""


@dataclass(frozen=True)
class RoleDemandRow:
    postings_total: int
    window_start: dt.date
    window_end: dt.date


@dataclass(frozen=True)
class SkillDemandRow:
    postings_with_skill: int
    postings_total: int
    window_start: dt.date
    window_end: dt.date


@dataclass
class Snapshot:
    skills: dict[str, SkillDef]
    roles: dict[str, RoleDef]
    courses: dict[str, CourseDef]  # only active + complete (recommendable) courses
    cities: dict[str, CityDef]
    # (city_id, role_id) -> RoleDemandRow
    role_demand: dict[tuple[str, str], RoleDemandRow] = field(default_factory=dict)
    # (city_id, role_id) -> {skill_id: SkillDemandRow}
    skill_demand: dict[tuple[str, str], dict[str, SkillDemandRow]] = field(default_factory=dict)
    # (city_id, role_id) -> sampled? (exports/role_coverage.csv). Cities absent here have no coverage
    # info: every role there counts as searched when the city has demand rows (pre-coverage behaviour).
    role_coverage: dict[tuple[str, str], bool] = field(default_factory=dict)
    skills_version: int = 1
    data_version: int = 0  # max(data_loads.id) this snapshot was built from
    # active fields (roles.yaml `fields`), in file order. Empty -> derived from the roles' field ids.
    fields: dict[str, FieldDef] = field(default_factory=dict)
    # listable job postings (exports/job_listings.csv; never job boards), newest first; the 30-day filter is
    # applied per request
    jobs: tuple[JobDef, ...] = ()
    # posting counts from ALL sources (exports/job_post_counts.csv): (city_id, role_id) -> ((day, count), ...)
    job_counts: dict[tuple[str, str], tuple[tuple[dt.date, int], ...]] = field(default_factory=dict)
    # skills.yaml `skill_groups` (active, file order). "other" is added by skill_groups_ordered() when used.
    skill_groups: dict[str, SkillGroupDef] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # the newest date in the job data (the last collection run): the 30-day job window ends here when the
        # data is older than today (catalog.window_end), so an ageing export never reads as "no posts"
        dates = [d for j in self.jobs for d in (j.posted_on, j.seen_on, j.listed_on) if d is not None]
        dates += [d for days in self.job_counts.values() for d, _ in days]
        self.jobs_through: dt.date | None = max(dates) if dates else None
        # ... and per city: each city's window ends on ITS newest date, so one city collected a day later (or a few
        # cards dated the day they were found) never shifts every other city's window
        by_city: dict[str, dt.date] = {}
        for j in self.jobs:
            for d in (j.posted_on, j.seen_on, j.listed_on):
                if d is not None and d > by_city.get(j.city_id, dt.date.min):
                    by_city[j.city_id] = d
        for (c, _r), days in self.job_counts.items():
            for d, _n in days:
                if d > by_city.get(c, dt.date.min):
                    by_city[c] = d
        self.jobs_through_by_city: dict[str, dt.date] = by_city
        self.courses_by_skill: dict[str, list[CourseDef]] = defaultdict(list)
        for c in sorted(self.courses.values(), key=lambda c: c.id):
            for s in c.skills:
                self.courses_by_skill[s].append(c)
        self.coverage_cities: set[str] = {c for c, _ in self.role_coverage}
        self.demand_cities: set[str] = {c for c, _ in self.role_demand} | {c for c, _ in self.skill_demand}
        self.cities_by_state: dict[str, list[str]] = defaultdict(list)
        for c in sorted(self.cities.values(), key=lambda c: c.id):
            self.cities_by_state[c.state.en].append(c.id)
        if not self.fields:
            self.fields = {r.field: FieldDef(r.field, Bi(r.field, r.field), i) for i, r in enumerate(self.roles.values())
                           if r.field}
        self.jobs = tuple(sorted(self.jobs, key=lambda j: (-j.listed_on.toordinal(), j.posted_on is None, j.id)))


OTHER_GROUP_TITLE = Bi("Other skills", "अन्य स्किल")


def skill_group(snap: Snapshot, group_id: str) -> SkillGroupDef:
    g = snap.skill_groups.get(group_id)
    if g is not None:
        return g
    return SkillGroupDef(OTHER_GROUP, OTHER_GROUP_TITLE, 10**6)


def load_snapshot(session: Session, cfg: "RecConfig | None" = None) -> Snapshot:
    cfg = cfg or RecConfig()
    data_version = session.scalar(select(func.max(m.DataLoad.id))) or 0
    prereq: dict[str, list[str]] = defaultdict(list)
    for sp in session.scalars(select(m.SkillPrerequisite).order_by(m.SkillPrerequisite.skill_id, m.SkillPrerequisite.prerequisite_id)):
        prereq[sp.skill_id].append(sp.prerequisite_id)

    groups = {
        g.id: SkillGroupDef(id=g.id, title=Bi.of(g.title_en, g.title_hi, g.id), sort_order=g.sort_order)
        for g in session.scalars(select(m.SkillGroup).where(m.SkillGroup.active.is_(True)).order_by(m.SkillGroup.sort_order, m.SkillGroup.id))
    }
    skills: dict[str, SkillDef] = {}
    for s in session.scalars(select(m.Skill).where(m.Skill.active.is_(True)).order_by(m.Skill.sort_order, m.Skill.id)):
        skills[s.id] = SkillDef(
            id=s.id,
            name=Bi.of(s.name_en, s.name_hi, s.id),
            category=s.category,
            level=s.level,
            prerequisites=tuple(p for p in prereq.get(s.id, [])),
            onboarding=s.onboarding,
            sort_order=s.sort_order,
            label=Bi.of(s.label_en, s.label_hi) if (s.label_en or s.label_hi) else None,
            hint=Bi.of(s.hint_en, s.hint_hi) if (s.hint_en or s.hint_hi) else None,
            group=s.group_id if s.group_id in groups else OTHER_GROUP,
            can_do=tuple(
                Bi.of(x.get("en"), x.get("hi")) for x in (s.can_do or []) if isinstance(x, dict) and (x.get("en") or x.get("hi"))
            ),
        )

    rs: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"required": [], "nice": []})
    for r in session.scalars(select(m.RoleSkill).order_by(m.RoleSkill.role_id, m.RoleSkill.sort_order, m.RoleSkill.skill_id)):
        if r.skill_id in skills:
            rs[r.role_id][r.importance].append(r.skill_id)
    roles: dict[str, RoleDef] = {}
    for r in session.scalars(select(m.Role).where(m.Role.active.is_(True)).order_by(m.Role.sort_order, m.Role.id)):
        roles[r.id] = RoleDef(
            id=r.id, field=r.field_id, title=Bi.of(r.title_en, r.title_hi, r.id), summary=Bi.of(r.summary_en, r.summary_hi),
            min_qualification=r.min_qualification, accepted_subjects=tuple(r.accepted_subjects or ()),
            requires_teaching_qual=tuple(r.requires_teaching_qual or ()), english_min=r.english_min, device_min=r.device_min,
            interests=tuple(r.interests or ()), required_skills=tuple(rs[r.id]["required"]),
            nice_skills=tuple(rs[r.id]["nice"]), sort_order=r.sort_order,
            preferred_subjects=tuple(r.preferred_subjects or ()), min_training_hours=r.min_training_hours,
            max_training_hours=r.max_training_hours,
            preferred_trades=tuple(r.preferred_trades or ()),
            search_phrase=r.search_phrase or None,
        )

    links: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"skills": [], "prereq": [], "fields": []})
    for cs in session.scalars(select(m.CourseSkill).order_by(m.CourseSkill.course_id, m.CourseSkill.skill_id)):
        links[cs.course_id]["skills"].append(cs.skill_id)
    for cp in session.scalars(select(m.CoursePrerequisite).order_by(m.CoursePrerequisite.course_id, m.CoursePrerequisite.prerequisite_id)):
        links[cp.course_id]["prereq"].append(cp.prerequisite_id)
    for cf in session.scalars(select(m.CourseField).order_by(m.CourseField.course_id, m.CourseField.field_id)):
        links[cf.course_id]["fields"].append(cf.field_id)
    courses: dict[str, CourseDef] = {}
    for c in session.scalars(
        select(m.Course).where(m.Course.active.is_(True), m.Course.is_complete.is_(True)).order_by(m.Course.id)
    ):
        cskills = tuple(s for s in links[c.id]["skills"] if s in skills)
        if not cskills or c.cost_inr is None or c.total_hours is None or not c.languages or not c.device:
            continue
        courses[c.id] = CourseDef(
            id=c.id, title=Bi.of(c.title_en, c.title_hi, c.id), provider=c.provider, url=c.url, cost_inr=int(c.cost_inr),
            total_hours=float(c.total_hours), languages=tuple(c.languages), device=c.device, skills=cskills,
            credential=Bi.of(c.credential_en, c.credential_hi) if (c.credential_en or c.credential_hi) else None,
            recognition=c.recognition,
            cost_note=Bi.of(c.cost_note_en, c.cost_note_hi) if (c.cost_note_en or c.cost_note_hi) else None,
            prerequisites=tuple(links[c.id]["prereq"]), fields=tuple(links[c.id]["fields"]),
            free_alternative_id=c.free_alternative_id,
            why_paid=Bi.of(c.why_paid_en, c.why_paid_hi) if (c.why_paid_en or c.why_paid_hi) else None,
            level=c.level,
            link_kind=c.link_kind,
            link_hint=Bi.of(c.link_hint_en, c.link_hint_hi) if (c.link_hint_en or c.link_hint_hi) else None,
            mode=c.mode,
            schedule_hours_per_week=c.schedule_hours_per_week,
            cost_type=c.cost_type, cost_estimate=c.cost_estimate, monthly_inr=c.monthly_inr,
            months=tuple(c.months) if c.months else None, yearly_inr=c.yearly_inr, years=c.years,
            free_trial_days=c.free_trial_days, financial_aid=c.financial_aid, audit_free=c.audit_free,
            skill_depth=tuple(sorted(
                (k, v) for k, v in (c.skill_depth or {}).items() if k in cskills and v in DEPTHS
            )) if isinstance(c.skill_depth, dict) else (),
        )

    cities = {
        c.id: CityDef(id=c.id, name=Bi.of(c.name_en, c.name_hi, c.id), state=Bi.of(c.state_en, c.state_hi), aliases=tuple(c.aliases or ()))
        for c in session.scalars(select(m.City).order_by(m.City.id))
    }
    role_demand = {
        (r.city_id, r.role_id): RoleDemandRow(r.postings_total, r.window_start, r.window_end)
        for r in session.scalars(select(m.RoleDemand))
    }
    skill_demand: dict[tuple[str, str], dict[str, SkillDemandRow]] = defaultdict(dict)
    for r in session.scalars(select(m.SkillDemand)):
        skill_demand[(r.city_id, r.role_id)][r.skill_id] = SkillDemandRow(r.postings_with_skill, r.postings_total, r.window_start, r.window_end)

    fields = {
        f.id: FieldDef(id=f.id, name=Bi.of(f.name_en, f.name_hi, f.id), sort_order=f.sort_order)
        for f in session.scalars(select(m.Field).where(m.Field.active.is_(True)).order_by(m.Field.sort_order, m.Field.id))
    }
    jobs = tuple(
        JobDef(
            id=j.id, city_id=j.city_id, role_id=j.role_id, title=j.title, url=j.url, source_domain=j.source_domain,
            listed_on=j.listed_on, posted_on=j.posted_on, seen_on=j.seen_on, company=j.company, locality=j.locality,
            salary_text=j.salary_text, experience_text=j.experience_text, employment_type=j.employment_type,
            source=j.source,
        )
        for j in session.scalars(select(m.JobListing))
        if j.role_id in roles and j.city_id in cities
    )
    counts: dict[tuple[str, str], list[tuple[dt.date, int]]] = defaultdict(list)
    for c in session.scalars(select(m.JobPostCount).order_by(m.JobPostCount.city_id, m.JobPostCount.role_id, m.JobPostCount.day)):
        if c.role_id in roles and c.city_id in cities:
            counts[(c.city_id, c.role_id)].append((c.day, c.count))

    last_skills = session.scalars(
        select(m.DataLoad).where(m.DataLoad.kind == "skills").order_by(m.DataLoad.id.desc()).limit(1)
    ).first()
    version = 1
    if last_skills and last_skills.details and isinstance(last_skills.details.get("version"), int):
        version = last_skills.details["version"]
    return Snapshot(
        skills=skills, roles=roles, courses=courses, cities=cities, role_demand=role_demand,
        skill_demand=dict(skill_demand), skills_version=version, data_version=data_version,
        role_coverage={(r.city_id, r.role_id): bool(r.sampled) for r in session.scalars(select(m.RoleCoverage))},
        fields=fields, jobs=jobs, job_counts={k: tuple(v) for k, v in counts.items()}, skill_groups=groups,
    )


class SnapshotCache:
    """Thread-safe snapshot holder; reloads when a new data_loads row appears."""

    def __init__(self, factory: sessionmaker[Session], cfg: RecConfig | None = None):
        self._factory = factory
        self._cfg = cfg
        self._snap: Snapshot | None = None
        self._lock = threading.Lock()

    def get(self) -> Snapshot:
        with self._factory() as s:
            version = s.scalar(select(func.max(m.DataLoad.id))) or 0
            if self._snap is not None and self._snap.data_version == version:
                return self._snap
            with self._lock:
                if self._snap is None or self._snap.data_version != version:
                    self._snap = load_snapshot(s, self._cfg)
            return self._snap

    def invalidate(self) -> None:
        self._snap = None


def snapshot_stats(s: Snapshot) -> dict[str, Any]:
    return {
        "skills": len(s.skills), "roles": len(s.roles), "courses": len(s.courses), "cities": len(s.cities),
        "roleDemandRows": len(s.role_demand), "roleCoverageRows": len(s.role_coverage), "jobListings": len(s.jobs), "jobCountCityRoles": len(s.job_counts), "dataVersion": s.data_version,
    }
