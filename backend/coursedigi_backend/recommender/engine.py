"""Rule-based roadmap recommender (v1). Pure functions over a `Snapshot`.

Entry point: `recommend(snapshot, answers, role_id=None, config=None) -> dict` returning the
web app's `Roadmap` JSON (camelCase). The algorithm is described step by step in
backend/RECOMMENDER.md; section numbers in comments refer to it.
"""
from __future__ import annotations

import datetime as dt
import heapq
import math
import re
import statistics
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from . import text as T
from .catalog import recent_jobs, role_search_phrase, roadmap_jobs, search_links, window_end
from ..cost_detail import cost_json
from .config import DEVICE_RANK, ENGLISH_RANK, QUAL_RANK, RECOGNITION_RANK, TRADES_BY_QUALIFICATION, RecConfig, budget_cap
from .snapshot import Bi, CityDef, CourseDef, RoleDef, Snapshot

QUALIFICATIONS = set(QUAL_RANK)
SUBJECTS = {"commerce", "arts", "science", "computer", "education", "other"}
TEACHING = {"bed", "deled", "ctet", "stet", "none"}
RELOCATION = {"city", "state", "india"}
INTERESTS = {"computers", "people", "numbers", "teaching", "field"}
MODE_RANK = {"online": 0, "blended": 1, "in_person": 2}
# With data for at most this many cities in the user's area, demand texts name the cities and give a
# per-city breakdown ("Jaipur: 9, Lucknow: 1") instead of the area ("all of India: 10").
MAX_NAMED_CITIES = 3


class RecommendationError(ValueError):
    """Bad input the user can fix (maps to API error code `validation`)."""

    code = "validation"


# ============================================================ input


@dataclass(frozen=True)
class Answers:
    qualification: str | None = None
    subject: str | None = None
    # ITI trade / diploma branch. Only kept when it belongs to the qualification (else None):
    # an unknown or stale value is ignored, never an error.
    trade: str | None = None
    teaching_quals: tuple[str, ...] = ()
    skills: tuple[str, ...] = ()
    english: str | None = None
    device: str | None = None
    city_id: str | None = None
    relocation: str = "city"
    hours: str = "5to10"
    budget: str = "0"
    interests: tuple[str, ...] = ()

    @classmethod
    def from_web(cls, d: Mapping[str, Any]) -> "Answers":
        """Build from the web `Answers` object (camelCase). Missing optional answers get defaults."""
        qualification = d.get("qualification")
        trade = d.get("trade")
        if not isinstance(trade, str) or trade not in TRADES_BY_QUALIFICATION.get(qualification or "", ()):
            trade = None
        return cls(
            qualification=qualification,
            subject=d.get("subject"),
            trade=trade,
            teaching_quals=tuple(d.get("teachingQuals") or ()),
            skills=tuple(d.get("skills") or ()),
            english=d.get("english"),
            device=d.get("device"),
            city_id=d.get("cityId"),
            relocation=d.get("relocation") or "city",
            hours=d.get("hours") or "5to10",
            budget=d.get("budget") or "0",
            interests=tuple(d.get("interests") or ()),
        )


def validate(snap: Snapshot, a: Answers, cfg: RecConfig) -> None:
    missing = [n for n, v in (("qualification", a.qualification), ("english", a.english), ("device", a.device), ("cityId", a.city_id)) if not v]
    if missing:
        raise RecommendationError(f"missing answers: {', '.join(missing)}")
    checks = [
        ("qualification", a.qualification, QUALIFICATIONS),
        ("english", a.english, set(ENGLISH_RANK)),
        ("device", a.device, set(DEVICE_RANK)),
        ("relocation", a.relocation, RELOCATION),
        ("hours", a.hours, set(cfg.weekly_hours)),
    ]
    if budget_cap(cfg, a.budget) is None:
        raise RecommendationError(f"invalid budget: {a.budget!r}")
    if a.subject is not None:
        checks.append(("subject", a.subject, SUBJECTS))
    for name, value, allowed in checks:
        if value not in allowed:
            raise RecommendationError(f"invalid {name}: {value!r}")
    for t in a.teaching_quals:
        if t not in TEACHING:
            raise RecommendationError(f"invalid teachingQuals value: {t!r}")
    for i in a.interests:
        if i not in INTERESTS:
            raise RecommendationError(f"invalid interests value: {i!r}")
    if a.city_id not in snap.cities:
        raise RecommendationError(f"unknown cityId: {a.city_id!r}")


# ============================================================ skills held


def skill_closure(snap: Snapshot, skills: Iterable[str]) -> set[str]:
    """Skills plus all their (transitive) prerequisites."""
    out: set[str] = set()
    stack = [s for s in skills if s in snap.skills]
    while stack:
        s = stack.pop()
        if s in out:
            continue
        out.add(s)
        stack.extend(p for p in snap.skills[s].prerequisites if p in snap.skills)
    return out


def implied_skills(snap: Snapshot, a: Answers, cfg: RecConfig) -> set[str]:
    """Skills implied by the answers (rules in implied_skills.yaml); unknown ids ignored."""
    ans = {"qualification": a.qualification, "subject": a.subject, "trade": a.trade, "english": a.english, "teaching": a.teaching_quals, "device": a.device}
    out: set[str] = set()
    for rule in cfg.implied_rules:
        if rule.matches(ans):
            out.update(s for s in rule.skills if s in snap.skills)
    return out


def held_skills(snap: Snapshot, a: Answers, cfg: RecConfig) -> set[str]:
    """Ticked onboarding skills (unknown ids ignored) + skills implied by other answers +
    prerequisites of anything held (knowing Excel implies knowing computer basics)."""
    return skill_closure(snap, set(a.skills) | implied_skills(snap, a, cfg))


# ============================================================ 1. eligibility


def eligibility(snap: Snapshot, role: RoleDef, a: Answers, held: set[str], cfg: RecConfig) -> tuple[str | None, str]:
    """Returns (fit, why). fit is 'good' | 'stretch' | None (excluded); why names the rule."""
    q = a.qualification or "other"
    if QUAL_RANK[q] < QUAL_RANK.get(role.min_qualification, 0):
        return None, "qualification"
    if role.accepted_subjects and QUAL_RANK[q] >= 2:
        subjects = set(cfg.engineering_subjects) if q == "engineering" else ({a.subject} if a.subject else None)
        if subjects is not None and not subjects & set(role.accepted_subjects):
            return None, "subject"
    if role.requires_teaching_qual and not set(a.teaching_quals) & set(role.requires_teaching_qual):
        return None, "teaching_qual"
    diff = ENGLISH_RANK[a.english or "low"] - ENGLISH_RANK.get(role.english_min, 0)
    if diff < -1:
        return None, "english"
    if DEVICE_RANK[a.device or "phone"] < DEVICE_RANK.get(role.device_min, 0):
        return None, "device"
    if a.device == "phone":
        # Training must be possible on a phone: every required skill still to learn (and its
        # prerequisites) that has courses at all must have at least one phone course.
        for s in _expand_needed(snap, list(role.required_skills), held):
            if s in held:
                continue
            courses = snap.courses_by_skill.get(s, [])
            if courses and not any(c.device == "phone" for c in courses):
                return None, "device_training"
    return ("good" if diff >= 0 else "stretch"), "ok"


# ============================================================ 2. demand


@dataclass
class Area:
    home: CityDef
    city_ids: list[str]
    label: Bi
    widened: bool
    has_data: bool
    days: int
    data_cities: frozenset[str] = frozenset()  # cities in the area with any demand or coverage rows
    data_order: tuple[str, ...] = ()  # data cities, home first then A-Z
    data_label: Bi | None = None  # where the numbers really come from (e.g. "Lucknow", not "Uttar Pradesh")
    other_label: Bi | None = None  # data cities other than home, for the "numbers include ..." note

    @property
    def place(self) -> Bi:
        return self.data_label or (self.label if self.widened else self.home.name)


def area_for(snap: Snapshot, a: Answers) -> Area:
    home = snap.cities[a.city_id]  # type: ignore[index]
    if a.relocation == "state":
        ids, label = list(snap.cities_by_state.get(home.state.en, [home.id])), home.state
    elif a.relocation == "india":
        ids, label = sorted(snap.cities), T.ALL_INDIA
    else:
        ids, label = [home.id], home.name
    if home.id not in ids:
        ids.insert(0, home.id)
    scope = set(ids)
    starts: list[dt.date] = []
    ends: list[dt.date] = []
    for (c, _r), row in snap.role_demand.items():
        if c in scope:
            starts.append(row.window_start)
            ends.append(row.window_end)
    for (c, _r), rows in snap.skill_demand.items():
        if c in scope:
            for row in rows.values():
                starts.append(row.window_start)
                ends.append(row.window_end)
    data_cities = frozenset(c for c in ids if c in snap.demand_cities or c in snap.coverage_cities)
    has_data = bool(data_cities)
    days = max(1, (max(ends) - min(starts)).days) if starts else 60
    order = tuple(sorted(data_cities, key=lambda c: (c != home.id, snap.cities[c].name.en, c)))
    others = [c for c in order if c != home.id]

    def names(cs: list[str], fallback: Bi) -> Bi:
        return T.join_bi([snap.cities[c].name for c in cs]) if 0 < len(cs) <= MAX_NAMED_CITIES else fallback

    return Area(
        home=home, city_ids=ids, label=label, widened=len(ids) > 1, has_data=has_data, days=days, data_cities=data_cities,
        data_order=order, data_label=names(list(order), label if len(ids) > 1 else home.name) if has_data else None,
        other_label=names(others, label) if others else None,
    )


@dataclass
class RoleDemandInfo:
    local: int
    total: int  # all cities in the area
    weighted: float
    skill_share: dict[str, float] = field(default_factory=dict)
    sampled: bool = True  # looked for in at least one city of the area (role_coverage)
    home_sampled: bool = True
    by_city: tuple[tuple[str, int], ...] = ()  # (city_id, postings) for data cities where the role was searched


def city_sampled(snap: Snapshot, city: str, role: str) -> bool:
    """Was `role` looked for in `city`? Postings found always count. Cities with coverage rows use
    them; cities with demand rows but no coverage info count every role as searched (old exports)."""
    if _city_role_total(snap, city, role) > 0:
        return True
    if city in snap.coverage_cities:
        return snap.role_coverage.get((city, role), False)
    return city in snap.demand_cities


def _city_role_total(snap: Snapshot, city: str, role: str) -> int:
    rd = snap.role_demand.get((city, role))
    if rd is not None:
        return rd.postings_total
    rows = snap.skill_demand.get((city, role))
    return max((r.postings_total for r in rows.values()), default=0) if rows else 0


def role_demand(snap: Snapshot, area: Area, role_id: str, cfg: RecConfig) -> RoleDemandInfo:
    local = _city_role_total(snap, area.home.id, role_id)
    total = sum(_city_role_total(snap, c, role_id) for c in area.city_ids)
    with_skill: dict[str, int] = {}
    denom = 0
    for c in area.city_ids:
        rows = snap.skill_demand.get((c, role_id))
        if not rows:
            continue
        denom += max(r.postings_total for r in rows.values())
        for s, r in rows.items():
            with_skill[s] = with_skill.get(s, 0) + r.postings_with_skill
    share = {s: n / denom for s, n in with_skill.items()} if denom else {}
    return RoleDemandInfo(
        local=local, total=total, weighted=local + cfg.relocation_weight * (total - local), skill_share=share,
        sampled=any(city_sampled(snap, c, role_id) for c in area.data_cities),
        home_sampled=city_sampled(snap, area.home.id, role_id),
        by_city=tuple((c, _city_role_total(snap, c, role_id)) for c in area.data_order if city_sampled(snap, c, role_id)),
    )


def demand_text(snap: Snapshot, area: Area, info: RoleDemandInfo, cfg: RecConfig) -> Bi:
    if not area.has_data:
        return T.demand_no_data(area.home.name)
    if not info.sampled:  # never searched here: unknown, NOT zero
        return T.demand_not_collected(area.place)
    named = len(area.data_order) <= MAX_NAMED_CITIES
    # name only the cities where this role was actually searched
    where = T.join_bi([snap.cities[c].name for c, _ in info.by_city]) if named and info.by_city else area.place
    if info.total == 0:
        return T.demand_none_for_role(where, area.days)
    if info.total < cfg.min_postings_for_signal:
        return T.demand_thin(where, info.total, area.days)
    if named:
        if len(info.by_city) == 1:
            return T.demand_count(where, info.total, area.days)
        return T.demand_breakdown([(snap.cities[c].name, n) for c, n in info.by_city], area.days)
    if area.widened and info.total > info.local:
        if info.home_sampled:
            return T.demand_wider(area.place, info.total, area.home.name, info.local, area.days)
        return T.demand_count(area.place, info.total, area.days)  # home city unknown: don't print "0"
    return T.demand_count(area.home.name, info.local, area.days)


# ============================================================ 4. skill gap


def _expand_needed(snap: Snapshot, needed: list[str], held: set[str]) -> list[str]:
    """Needed skills plus prerequisites of the ones not held, prerequisites first (DFS post-order)."""
    out: list[str] = []
    seen: set[str] = set()

    def visit(s: str) -> None:
        if s in seen or s not in snap.skills:
            return
        seen.add(s)
        if s not in held:
            for p in snap.skills[s].prerequisites:
                visit(p)
        out.append(s)

    for s in needed:
        visit(s)
    return out


def needed_skills(snap: Snapshot, role: RoleDef, info: RoleDemandInfo, cfg: RecConfig) -> list[str]:
    needed = [s for s in role.required_skills if s in snap.skills]
    if info.total >= cfg.min_postings_for_signal:
        demanded = sorted(
            (s for s, sh in info.skill_share.items() if sh >= cfg.demand_share_threshold and s in snap.skills and s not in needed),
            key=lambda s: (-info.skill_share[s], s),
        )
        needed += demanded
    return needed


def skill_gap(snap: Snapshot, role: RoleDef, info: RoleDemandInfo, held: set[str], cfg: RecConfig) -> tuple[list[str], list[str]]:
    expanded = _expand_needed(snap, needed_skills(snap, role, info, cfg), held)
    return [s for s in expanded if s in held], [s for s in expanded if s not in held]


# ============================================================ 5. course path


@dataclass
class Plan:
    courses: list[CourseDef]  # in study order
    after: dict[str, list[str]]  # course id -> prerequisite course ids in the path
    why_paid: dict[str, Bi]
    free_alt: dict[str, CourseDef]
    uncovered: list[str]
    uncovered_by_constraints: bool
    notes: list[Bi]
    weekly_hours: int
    topup: list[CourseDef] = field(default_factory=list)  # added for minimum readiness
    target_hours: float = 0
    rates: dict[str, float] = field(default_factory=dict)  # course id -> centre hours/week (in-person / blended)
    max_hours: float = 0  # training budget for the role (0 = none)
    trimmed: list[str] = field(default_factory=list)  # demand/nice-only skills left out to respect the budget
    schedule_blocked: list[str] = field(default_factory=list)  # gap skills only full-time centre courses teach
    constrained: list[str] = field(default_factory=list)  # uncovered gap skills that DO have courses, none usable
    blocked_course: CourseDef | None = None  # shortest such course (for the note)
    over_budget_course: CourseDef | None = None  # longest course when the path is still over budget
    trace: list[str] = field(default_factory=list)  # course-selection decisions (admin debug only; empty otherwise)

    def rate(self, c: CourseDef) -> float:
        return self.rates.get(c.id, self.weekly_hours)

    def weeks(self, c: CourseDef) -> int:
        return max(1, math.ceil(c.total_hours / self.rate(c)))

    @property
    def total_weeks(self) -> int:
        return sum(self.weeks(c) for c in self.courses)

    @property
    def total_cost(self) -> int:
        return sum(c.cost_inr for c in self.courses)

    @property
    def total_hours(self) -> float:
        return sum(c.total_hours for c in self.courses)


def course_allowed(c: CourseDef, a: Answers) -> bool:
    if a.device == "phone" and c.device != "phone":
        return False
    if a.english == "low" and "hi" not in c.languages:
        return False
    return True


def _recog(c: CourseDef) -> int:
    return RECOGNITION_RANK.get(c.recognition or "completion", 3)


_NO_CERT = re.compile(r"^\s*(no|without)\b", re.I)


def has_certificate(c: CourseDef) -> bool:
    """A course 'carries a credential' unless it has none or says it gives none ("No certificate ...")."""
    return c.credential is not None and not _NO_CERT.match(c.credential.en or "")


# Why a paid course is clearly better than a free one (strongest first). See paid_edge().
PAID_EDGES = ("recognition", "adds_certificate", "hindi", "paid_choice")


def paid_edge(p: CourseDef, free: CourseDef, prefer_hi: bool, cfg: RecConfig) -> str | None:
    """Why the paid course `p` should replace the free course `free` (same skills), or None.
    A paid course never wins with a less recognised certificate, and never by dropping a certificate.
      recognition       its certificate is better recognised (government > industry > university > completion)
      adds_certificate  it gives a certificate and the free course gives none
      hindi             it is taught in Hindi, the learner prefers Hindi and the free course is English-only
      paid_choice       prefer_paid_within_budget: an equally recognised course with a certificate (owner decision)
    Coverage and effort limits are the caller's job."""
    if _recog(p) < _recog(free):
        return "recognition"
    if _recog(p) > _recog(free):
        return None
    if has_certificate(p) and not has_certificate(free):
        return "adds_certificate"
    if prefer_hi and "hi" in p.languages and "hi" not in free.languages and (has_certificate(p) or not has_certificate(free)):
        return "hindi"
    if cfg.prefer_paid_within_budget and has_certificate(p):
        return "paid_choice"
    return None


def centre_rate(c: CourseDef, cfg: RecConfig) -> float | None:
    """Hours per week set by the centre's timetable for in-person / blended courses, else None."""
    mode = c.mode or "online"
    if mode not in cfg.centre_hours_per_week:
        return None
    return c.schedule_hours_per_week or cfg.centre_hours_per_week[mode]


def schedule_blocked(c: CourseDef, a: Answers, cfg: RecConfig) -> bool:
    """A long full-time centre course the learner can't attend with the hours they have."""
    return (
        (c.mode or "online") in cfg.fulltime_modes
        and c.total_hours > cfg.fulltime_exclude_hours
        and a.hours in cfg.fulltime_blocked_bands
    )


def usable(c: CourseDef, a: Answers, cfg: RecConfig) -> bool:
    return course_allowed(c, a) and not schedule_blocked(c, a, cfg)


def max_training_hours(role: RoleDef, cfg: RecConfig) -> float:
    if role.max_training_hours is not None:
        return role.max_training_hours
    cls = cfg.field_training_class.get(role.field, cfg.default_training_class)
    return cfg.max_training_hours_by_class.get(cls, 0)


def min_training_hours(role: RoleDef, cfg: RecConfig) -> float:
    if role.min_training_hours is not None:
        return role.min_training_hours
    return cfg.min_training_hours.get(role.min_qualification, 40)


def plan_path(
    snap: Snapshot, gap: list[str], held: set[str], a: Answers, cfg: RecConfig, role: RoleDef | None = None,
    trace: bool = False,
) -> Plan:
    weekly = cfg.weekly_hours.get(a.hours, 7)
    budget_left = budget_cap(cfg, a.budget) or 0
    prefer_hi = a.english in ("low", "medium")
    role_field = role.field if role is not None else None
    gap_set = set(gap)
    core = skill_closure(snap, role.required_skills) if role is not None else gap_set
    weight = {s: (1.0 if s in core else cfg.extra_skill_weight) for s in gap}
    user_level = cfg.qualification_course_level.get(a.qualification or "other", 1)
    pool = sorted({c.id: c for s in gap for c in snap.courses_by_skill.get(s, []) if usable(c, a, cfg)}.values(), key=lambda c: c.id)
    max_hours = max_training_hours(role, cfg) if role is not None else 0
    long_hours = cfg.long_course_share * max_hours if max_hours else math.inf

    chosen: list[CourseDef] = []
    chosen_ids: set[str] = set()
    why_kind: dict[str, tuple[str, Any]] = {}
    log: list[str] = []

    def note(msg: str) -> None:  # admin debug trace; a no-op for learners
        if trace:
            log.append(msg)

    if trace:
        note(f"gap skills: {', '.join(gap) or '-'}; pool: {len(pool)} usable courses; budget Rs{budget_left}; "
             f"{weekly} h/week; training budget {max_hours or 'none'} h")
    free_alt: dict[str, CourseDef] = {}
    uncovered = set(gap)

    def new(c: CourseDef) -> set[str]:
        return set(c.skills) & uncovered

    def value(c: CourseDef) -> float:
        return sum(weight[s] for s in new(c))

    def base_effort(c: CourseDef) -> float:
        """Hours, adjusted for how good a use of those hours the course is for THIS learner."""
        e = max(c.total_hours, cfg.min_effort_hours)
        e *= cfg.recognition_effort_factor.get(c.recognition or "completion", 1.0)
        if prefer_hi and "hi" not in c.languages:
            e *= cfg.non_hindi_factor
        if role_field is not None and role_field not in c.fields:
            e *= cfg.off_field_factor
        e *= 1 + cfg.off_topic_factor * sum(1 for s in c.skills if s not in gap_set and s not in held)
        if c.level < user_level and c.skills and sum(1 for s in c.skills if s in held) / len(c.skills) >= cfg.below_level_held_share:
            e *= cfg.below_level_factor
        return e

    cover_cache: dict[tuple[str, frozenset[str], int], tuple[list[CourseDef], float] | None] = {}

    def shorter_cover(skills: set[str], than: CourseDef, money: float) -> tuple[list[CourseDef], float] | None:
        """Up to max_swap_courses shorter courses (not on the path) that together teach `skills`,
        with fewer total hours than `than`; free first, paid only within `money`."""
        k = (than.id, frozenset(skills), int(min(money, 10**9)))
        if k in cover_cache:
            return cover_cache[k]
        need, picks, hours, spend = set(skills), [], 0.0, 0.0
        while need and len(picks) < cfg.max_swap_courses:
            opts = [
                d for d in pool
                if d.id != than.id and d.id not in chosen_ids and d not in picks and d.total_hours < than.total_hours
                and set(d.skills) & need and spend + d.cost_inr <= money
            ]
            if not opts:
                break
            d = min(opts, key=lambda d: (d.cost_inr > 0, -len(set(d.skills) & need) / max(d.total_hours, cfg.min_effort_hours),
                                         _recog(d), d.total_hours, d.id))
            picks.append(d)
            hours += d.total_hours
            spend += d.cost_inr
            need -= set(d.skills)
        out = (picks, hours) if not need and hours < than.total_hours else None
        cover_cache[k] = out
        return out

    def effort(c: CourseDef) -> float:
        e = base_effort(c)
        if c.total_hours > long_hours and shorter_cover(new(c), c, budget_left + c.cost_inr) is not None:
            e *= cfg.long_course_factor  # a shorter combination teaches the same missing skills
        mode = c.mode or "online"
        if mode != "online":  # only penalised when an online course could teach the same missing skill
            want = new(c)
            if any((d.mode or "online") == "online" and d.id != c.id and set(d.skills) & want for d in pool if d.id not in chosen_ids):
                e *= cfg.mode_effort_factor.get(mode, 1.0)
        return e

    def key(c: CourseDef) -> tuple:
        return (
            -round(value(c) / effort(c), 9), _recog(c), int(prefer_hi and "hi" not in c.languages),
            MODE_RANK.get(c.mode or "online", 0), c.total_hours, c.cost_inr, c.id,
        )

    # 5a. greedy weighted set cover (coverage per effort), free first
    while uncovered:
        cands = [c for c in pool if c.id not in chosen_ids and new(c)]
        free = [c for c in cands if c.cost_inr == 0]
        paid = [c for c in cands if 0 < c.cost_inr <= budget_left]
        if not free and not paid:
            break
        # A paid course may replace the best free course *for the same skills* only when it is clearly better
        # (paid_edge: better-recognised certificate, a certificate where the free one has none, Hindi for a
        # Hindi learner, or — owner decision — an equally recognised certificate), it covers at least as much,
        # and it is not far more work.
        upgrades: list[tuple[CourseDef, CourseDef, str]] = []
        for p in paid:
            rivals = [c for c in free if new(c) & new(p)]
            if rivals:
                rival = min(rivals, key=key)
                edge = paid_edge(p, rival, prefer_hi, cfg)
                if (
                    edge is not None
                    and value(p) >= value(rival)
                    and effort(p) <= cfg.paid_upgrade_max_effort_ratio * effort(rival)
                ):
                    upgrades.append((p, rival, edge))
        if upgrades:
            pick, rival, kind = min(upgrades, key=lambda pr: (PAID_EDGES.index(pr[2]), key(pr[0])))
            why_kind[pick.id] = (kind, rival)
            free_alt[pick.id] = rival
            note(f"pick {pick.id} (paid Rs{pick.cost_inr}, {kind} over free {rival.id})")
        elif free:
            pick = min(free, key=key)
            if trace:
                note(f"pick {pick.id} (free; covers {', '.join(sorted(new(pick)))}; value/effort {value(pick) / effort(pick):.3f})")
        else:  # only paid courses teach what is left
            pick = min(paid, key=key)
            why_kind[pick.id] = ("no_free", sorted(new(pick), key=gap.index))
            note(f"pick {pick.id} (paid Rs{pick.cost_inr}: no free course teaches {', '.join(sorted(new(pick)))})")
        chosen.append(pick)
        chosen_ids.add(pick.id)
        uncovered -= set(pick.skills)
        budget_left -= pick.cost_inr

    # 5b. drop courses made redundant by later picks (classic set-cover clean-up)
    for c in list(reversed(chosen)):
        others = set().union(*(set(o.skills) for o in chosen if o.id != c.id)) if len(chosen) > 1 else set()
        if (set(c.skills) & gap_set) - uncovered <= others:
            note(f"drop {c.id} (redundant: later picks teach the same skills)")
            chosen.remove(c)
            chosen_ids.discard(c.id)
            budget_left += c.cost_inr
            why_kind.pop(c.id, None)
            free_alt.pop(c.id, None)

    # 5b'. training budget: trim demand/nice-only courses, then swap long courses for shorter ones
    trimmed: list[str] = []

    def unique_skills(c: CourseDef) -> set[str]:
        others = set().union(*(set(o.skills) for o in chosen if o.id != c.id)) if len(chosen) > 1 else set()
        return (set(c.skills) & gap_set) - others

    if max_hours:
        for c in sorted(chosen, key=lambda c: (-c.total_hours, c.id)):
            over = sum(o.total_hours for o in chosen) > max_hours
            if not over and c.total_hours <= long_hours:
                continue
            u = unique_skills(c)
            # only demand-derived / nice skills: leave them out when the path is over budget, or when
            # this one course alone would take more than long_course_share of the budget
            if u and not u & core:
                note(f"trim {c.id} ({c.total_hours:g} h; only teaches demand/nice skills {', '.join(sorted(u))}) to respect the {max_hours:g} h budget")
                chosen.remove(c)
                chosen_ids.discard(c.id)
                budget_left += c.cost_inr
                why_kind.pop(c.id, None)
                free_alt.pop(c.id, None)
                trimmed += sorted(u, key=gap.index)
        for c in sorted(chosen, key=lambda c: (-c.total_hours, c.id)):
            if sum(o.total_hours for o in chosen) <= max_hours:
                break
            alt = shorter_cover(unique_skills(c), c, budget_left + c.cost_inr)
            if alt is None:
                continue
            note(f"swap {c.id} ({c.total_hours:g} h) for shorter {', '.join(d.id for d in alt[0])} ({alt[1]:g} h)")
            chosen.remove(c)
            chosen_ids.discard(c.id)
            budget_left += c.cost_inr
            why_kind.pop(c.id, None)
            free_alt.pop(c.id, None)
            for d in alt[0]:
                chosen.append(d)
                chosen_ids.add(d.id)
                budget_left -= d.cost_inr
                if d.cost_inr > 0:
                    why_kind[d.id] = ("no_free", sorted(set(d.skills) & gap_set, key=gap.index))

    # 5c. course prerequisites
    notes: list[Bi] = []
    hard: set[tuple[str, str]] = set()
    queue = list(chosen)
    while queue:
        c = queue.pop(0)
        for pid in c.prerequisites:
            if pid in chosen_ids:
                hard.add((pid, c.id))
                continue
            p = snap.courses.get(pid)
            if p is None:  # inactive / incomplete: cannot be recommended
                continue
            still = [s for s in p.skills if s not in held]
            if not still:
                continue  # the learner already knows what it teaches
            providers = [o for o in chosen if o.id != c.id and any(s in o.skills for s in still)]
            if providers and all(any(s in o.skills for o in providers) for s in still):
                hard.update((o.id, c.id) for o in providers)
                continue
            if usable(p, a, cfg) and p.cost_inr <= budget_left:
                chosen.append(p)
                chosen_ids.add(p.id)
                budget_left -= p.cost_inr
                if p.cost_inr > 0:
                    why_kind[p.id] = ("prerequisite", c)
                hard.add((p.id, c.id))
                queue.append(p)
                note(f"add prerequisite {p.id} before {c.id}")
            else:
                notes.append(T.note_prereq_skipped(c.title, p.title))
                note(f"prerequisite {p.id} of {c.id} skipped (not usable or over budget)")

    # 5d. minimum readiness: deepen the role's required skills learned on this path
    topup: list[CourseDef] = []
    target = min_training_hours(role, cfg) if role is not None else 0
    if max_hours:
        target = min(target, max_hours)  # the readiness top-up never pushes a path over its budget
    learned = {s for s in (role.required_skills if role is not None else ()) if s in gap_set and s not in uncovered}
    total = sum(c.total_hours for c in chosen)
    while learned and total < target and len(topup) < cfg.max_topup_courses:
        cands = [
            c for c in snap.courses.values()
            if c.id not in chosen_ids and usable(c, a, cfg) and c.cost_inr <= budget_left
            and c.total_hours <= cfg.topup_max_hours and set(c.skills) & learned
            and (not max_hours or total + c.total_hours <= max_hours)
            and all(p in chosen_ids for p in c.prerequisites)
        ]
        if not cands:
            break

        def tkey(c: CourseDef) -> tuple:
            return (
                c.cost_inr > 0,  # free first
                role_field is not None and role_field not in c.fields,  # in the role's field
                total + c.total_hours < target,  # one course that reaches the target beats several
                _recog(c), -c.level, -len(set(c.skills) & learned), MODE_RANK.get(c.mode or "online", 0),
                round(base_effort(c) * cfg.mode_effort_factor.get(c.mode or "online", 1.0), 6), c.id,
            )

        pick = min(cands, key=tkey)
        note(f"top-up {pick.id} ({pick.total_hours:g} h): path had {total:g} h < readiness target {target:g} h")
        chosen.append(pick)
        chosen_ids.add(pick.id)
        topup.append(pick)
        budget_left -= pick.cost_inr
        total += pick.total_hours
        learned -= set(pick.skills)  # the next top-up (if any) deepens a different skill
        if pick.cost_inr > 0:
            why_kind[pick.id] = ("topup", None)

    # 5e. order: course prerequisites (hard), then skill prerequisite order (soft), then level; top-ups last
    ordered = _order(snap, chosen, hard, last={c.id for c in topup})
    after = {c.id: [p for p in (o.id for o in ordered) if (p, c.id) in hard] for c in ordered}

    why_paid: dict[str, Bi] = {}
    for c in ordered:
        if c.cost_inr <= 0:
            continue
        if c.why_paid is not None:
            why_paid[c.id] = c.why_paid
            continue
        kind, extra = why_kind.get(c.id, ("no_free", [s for s in c.skills if s in gap_set]))
        if kind == "recognition":
            why_paid[c.id] = T.why_paid_recognition(c.cost_inr, c.recognition, extra.title)
        elif kind == "adds_certificate":
            why_paid[c.id] = T.why_paid_adds_certificate(c.cost_inr, c.recognition, extra.title)
        elif kind == "hindi":
            why_paid[c.id] = T.why_paid_hindi(c.cost_inr, extra.title)
        elif kind == "paid_choice":
            why_paid[c.id] = T.why_paid_choice(c.cost_inr, c.recognition, extra.title)
        elif kind == "prerequisite":
            why_paid[c.id] = T.why_paid_prerequisite(c.cost_inr, extra.title)
        elif kind == "topup":
            why_paid[c.id] = T.why_paid_topup(c.cost_inr, c.recognition)
        else:
            why_paid[c.id] = T.why_paid_no_free(c.cost_inr, T.join_bi([snap.skills[s].name for s in extra if s in snap.skills]))
        alt = snap.courses.get(c.free_alternative_id or "")
        if c.id not in free_alt and alt is not None and alt.cost_inr == 0 and usable(alt, a, cfg):
            free_alt[c.id] = alt

    left = [s for s in gap if s in uncovered]
    by_constraints = any(snap.courses_by_skill.get(s) for s in left)
    blocked_courses = sorted(
        (c for s in left for c in snap.courses_by_skill.get(s, []) if course_allowed(c, a) and schedule_blocked(c, a, cfg)),
        key=lambda c: (c.total_hours, c.id),
    )
    blocked = [s for s in left if any(s in c.skills for c in blocked_courses)]
    # for the note: the centre course that would teach most of the blocked skills (then the shortest)
    blocked_courses.sort(key=lambda c: (-len(set(c.skills) & set(blocked)), c.total_hours, c.id))
    total_hours = sum(c.total_hours for c in ordered)
    over = max(ordered, key=lambda c: (c.total_hours, c.id)) if max_hours and total_hours > max_hours and ordered else None
    rates = {c.id: r for c in ordered if (r := centre_rate(c, cfg)) is not None}
    if trace:
        if left:
            note(f"uncovered gap skills: {', '.join(left)}")
        if over is not None:
            note(f"path is {total_hours:g} h, over the {max_hours:g} h budget (longest: {over.id})")
    return Plan(
        courses=ordered, after=after, why_paid=why_paid, free_alt=free_alt, uncovered=left,
        uncovered_by_constraints=by_constraints, notes=notes, weekly_hours=weekly, topup=topup, target_hours=target,
        rates=rates, max_hours=max_hours, trimmed=trimmed, schedule_blocked=blocked,
        constrained=[s for s in left if snap.courses_by_skill.get(s)],
        blocked_course=blocked_courses[0] if blocked_courses else None, over_budget_course=over, trace=log,
    )


def _order(snap: Snapshot, chosen: list[CourseDef], hard: set[tuple[str, str]], last: set[str] | None = None) -> list[CourseDef]:
    last = last or set()
    by_id = {c.id: c for c in chosen}
    anc: dict[str, set[str]] = {s: skill_closure(snap, snap.skills[s].prerequisites) for c in chosen for s in c.skills if s in snap.skills}
    depth = {s: len(anc.get(s, ())) for s in anc}
    soft: set[tuple[str, str]] = set()
    for x in chosen:
        for y in chosen:
            if x.id == y.id:
                continue
            ys = set(y.skills)
            if any(s in anc.get(t, ()) and s not in ys for s in x.skills for t in y.skills):
                soft.add((x.id, y.id))

    def prio(c: CourseDef) -> tuple:
        return (c.id in last, c.level, min((depth.get(s, 0) for s in c.skills), default=0), c.id)

    for edges in (hard | soft, hard):
        out = _kahn(by_id, edges, prio)
        if out is not None:
            return out
    return sorted(chosen, key=prio)  # cyclic course prerequisites in the data: fall back to priority


def _kahn(by_id: dict[str, CourseDef], edges: set[tuple[str, str]], prio) -> list[CourseDef] | None:
    indeg = {i: 0 for i in by_id}
    succ: dict[str, list[str]] = {i: [] for i in by_id}
    for b, c in sorted(edges):
        if b in by_id and c in by_id and b != c:
            indeg[c] += 1
            succ[b].append(c)
    heap = [(prio(by_id[i]), i) for i, d in indeg.items() if d == 0]
    heapq.heapify(heap)
    out: list[CourseDef] = []
    while heap:
        _, i = heapq.heappop(heap)
        out.append(by_id[i])
        for j in succ[i]:
            indeg[j] -= 1
            if indeg[j] == 0:
                heapq.heappush(heap, (prio(by_id[j]), j))
    return out if len(out) == len(by_id) else None


# ============================================================ 3. scoring + output


@dataclass
class RoleEval:
    role: RoleDef
    fit: str
    info: RoleDemandInfo
    have: list[str]
    need: list[str]
    plan: Plan
    score: float = 0.0
    demand: float = 0.0  # normalised demand component used in the score
    subject: str | None = None  # degree subject this role uses ("commerce", "engineering", ...)

    @property
    def blocked_required(self) -> list[str]:
        """Required skills that courses exist for, but none the learner can take (device, language,
        budget, or full-time centre course vs their weekly hours)."""
        return [s for s in self.role.required_skills if s in self.plan.constrained]
    trade: str | None = None  # ITI trade / diploma branch this role uses ("electrician", "mechanical", ...)


def trade_match(role: RoleDef, a: Answers) -> str | None:
    """The user's trade if the role lists it in preferred_trades (ITI / diploma only), else None."""
    if a.trade and a.trade != "other" and a.qualification in TRADES_BY_QUALIFICATION and a.trade in role.preferred_trades:
        return a.trade
    return None


def subject_match(role: RoleDef, a: Answers, cfg: RecConfig) -> str | None:
    """Degree subject key if the role uses the user's degree, else None.

    Roles that declare preferred_subjects / accepted_subjects are matched against those (engineering
    counts as cfg.engineering_subjects); roles that declare neither fall back to the
    subject -> field affinity table in the config."""
    if QUAL_RANK.get(a.qualification or "other", 0) < 2:
        return None
    if a.qualification == "engineering":
        # not cfg.engineering_subjects: "science" admits engineers to a role, it doesn't make a
        # life-science role a good use of an engineering degree
        subs, fkey = set(cfg.engineering_preferred_subjects), "engineering"
    elif a.subject and a.subject != "other":
        subs, fkey = {a.subject}, a.subject
    else:
        return None
    declared = set(role.preferred_subjects) | set(role.accepted_subjects)
    if subs & declared:
        return fkey
    if not declared or fkey == "engineering":  # engineering spans many fields; use the field table too
        return fkey if role.field in cfg.subject_field_affinity.get(fkey, ()) else None
    return None


def unsampled_demand(sampled_norms: list[float], cfg: RecConfig) -> float:
    """Demand component for roles never searched in the area: neutral, not zero (RECOMMENDER.md §3)."""
    if isinstance(cfg.unsampled_demand, (int, float)):
        return float(cfg.unsampled_demand)
    if len(sampled_norms) < cfg.unsampled_median_min_roles:
        return cfg.unsampled_demand_fallback
    return float(statistics.median(sampled_norms))


def evaluate_roles(
    snap: Snapshot, a: Answers, held: set[str], area: Area, cfg: RecConfig, debug: dict[str, Any] | None = None
) -> list[RoleEval]:
    """`debug` (admin only): when a dict is passed, excluded roles and per-role score components are
    recorded into it. The learner-facing result is identical either way."""
    evals: list[RoleEval] = []
    for role in snap.roles.values():
        fit, why = eligibility(snap, role, a, held, cfg)
        if fit is None:
            if debug is not None:
                debug.setdefault("excluded", []).append({"role_id": role.id, "reason": why})
            continue
        info = role_demand(snap, area, role.id, cfg)
        have, need = skill_gap(snap, role, info, held, cfg)
        evals.append(RoleEval(role, fit, info, have, need, plan_path(snap, need, held, a, cfg, role, trace=debug is not None),
                              subject=subject_match(role, a, cfg), trade=trade_match(role, a)))
    sampled = [e for e in evals if e.info.sampled]
    max_w = max((e.info.weighted for e in sampled), default=0.0)
    norm = {e.role.id: (math.log1p(e.info.weighted) / math.log1p(max_w) if max_w > 0 else 0.0) for e in sampled}
    neutral = unsampled_demand([norm[e.role.id] for e in sampled], cfg)
    for e in evals:
        e.demand = 0.5 if not area.has_data else norm.get(e.role.id, neutral)
        demand = e.demand
        interest = 0.5 if not a.interests else (1.0 if set(a.interests) & set(e.role.interests) else 0.0)
        req = [s for s in e.role.required_skills if s in snap.skills]
        skills = (sum(1 for s in req if s in held) / len(req)) if req else 1.0
        weeks = 1 - min(e.plan.total_weeks, cfg.weeks_horizon) / cfg.weeks_horizon
        blocked = len(e.blocked_required)
        uncovered_req = sum(1 for s in e.plan.uncovered if s in req) - blocked  # no course at all (data gap)
        overq = 0.0 if e.subject or e.trade else cfg.overqualification_penalty * max(0, QUAL_RANK[a.qualification or "other"] - QUAL_RANK.get(e.role.min_qualification, 0))
        if debug is not None:
            debug.setdefault("components", {})[e.role.id] = {
                "demand": (demand, cfg.w_demand), "interest": (interest, cfg.w_interest), "skills": (skills, cfg.w_skills),
                "speed": (weeks, cfg.w_weeks), "subject": (1.0 if e.subject else 0.0, cfg.w_subject),
                "trade": (1.0 if e.trade else 0.0, cfg.w_trade),
                "stretch": (1.0 if e.fit == "stretch" else 0.0, -cfg.stretch_penalty),
                "uncovered": (float(uncovered_req), -cfg.uncovered_penalty),
                "blocked": (float(blocked), -cfg.blocked_required_penalty),
                "overqualification": (overq, -1.0),
            }
        e.score = round(
            cfg.w_demand * demand + cfg.w_interest * interest + cfg.w_skills * skills + cfg.w_weeks * weeks
            + (cfg.w_subject if e.subject else 0.0)
            + (cfg.w_trade if e.trade else 0.0)
            - (cfg.stretch_penalty if e.fit == "stretch" else 0.0) - cfg.uncovered_penalty * uncovered_req
            - cfg.blocked_required_penalty * blocked
            # a role that uses the degree subject or the trade is not "overqualified" work
            - overq,
            6,
        )
    # roles the learner can't train for (a required skill blocked by their constraints) go after all others
    evals.sort(key=lambda e: (cfg.blocked_roles_last and bool(e.blocked_required), -e.score, e.role.sort_order, e.role.id))
    return evals


def role_reason(snap: Snapshot, e: RoleEval, a: Answers, held: set[str], cfg: RecConfig | None = None) -> Bi:
    cfg = cfg or RecConfig()
    req = [s for s in e.role.required_skills if s in snap.skills]
    parts: list[Bi | None] = [e.role.summary if (e.role.summary.en or e.role.summary.hi) else None]
    if req:
        parts.append(T.have_skills(sum(1 for s in req if s in held), len(req)))
    if e.trade and e.trade in T.TRADE:
        parts.append(T.trade_used(a.qualification or "", T.TRADE[e.trade]))
    if e.subject and e.subject in T.SUBJECT:
        parts.append(T.subject_used(T.SUBJECT[e.subject]))
    matched = [i for i in e.role.interests if i in set(a.interests)]
    if matched:
        parts.append(T.interest_match([T.INTEREST[i] for i in matched if i in T.INTEREST]))
    if e.role.requires_teaching_qual:
        used = [T.TEACHING_QUAL[t] for t in e.role.requires_teaching_qual if t in a.teaching_quals and t in T.TEACHING_QUAL]
        if used:
            parts.append(T.teaching_qual_used(used))
    if e.fit == "stretch":
        parts.append(T.STRETCH_REASON)
    blocked = e.blocked_required
    if blocked:
        sched = [s for s in blocked if s in e.plan.schedule_blocked]
        if sched and e.plan.blocked_course is not None:
            rate = centre_rate(e.plan.blocked_course, cfg) or cfg.centre_hours_per_week.get("in_person", 25)
            parts.append(T.blocked_fulltime_reason(rate))
        rest = [s for s in blocked if s not in sched]
        if rest:
            parts.append(T.blocked_constraints_reason(T.join_bi([snap.skills[s].name for s in rest])))
    return T.concat(*parts)


def _num(x: float) -> int | float:
    return int(x) if float(x).is_integer() else round(float(x), 1)


def course_json(c: CourseDef, why_paid: Bi | None = None, free_alt_id: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": c.id,
        "title": c.title.json(),
        "provider": c.provider,
        "url": c.url,
        "costInr": c.cost_inr,
        **cost_json(c),
        "totalHours": _num(c.total_hours),
        "languages": list(c.languages),
        "device": c.device,
        "credential": (c.credential or T.GENERIC_CREDENTIAL).json(),
        "recognition": c.recognition or "completion",
        "prerequisites": list(c.prerequisites),
        "skills": list(c.skills),
    }
    if c.cost_note is not None:
        out["costNote"] = c.cost_note.json()
    if c.link_kind == "portal":
        out["linkKind"] = "portal"
        if c.link_hint is not None:
            out["linkHint"] = c.link_hint.json()
    if why_paid is not None:
        out["whyPaid"] = why_paid.json()
    if free_alt_id:
        out["freeAlternativeId"] = free_alt_id
    return out


def recommend(
    snap: Snapshot, answers: Answers | Mapping[str, Any], role_id: str | None = None, config: RecConfig | None = None,
    debug: dict[str, Any] | None = None, today: dt.date | None = None,
) -> dict[str, Any]:
    """Roadmap JSON. `debug` (admin recommender tester only): pass a dict to receive the internals
    (answers, held skills, area, every evaluated role, excluded roles); the returned Roadmap is unchanged.
    `today` (default: the server's date) sets the 30-day window of each role's `recentJobs`."""
    cfg = config or RecConfig()
    today = today or dt.date.today()
    a = answers if isinstance(answers, Answers) else Answers.from_web(answers)
    validate(snap, a, cfg)
    held = held_skills(snap, a, cfg)
    area = area_for(snap, a)
    weekly = cfg.weekly_hours[a.hours]
    evals = evaluate_roles(snap, a, held, area, cfg, debug)

    if cfg.blocked_roles_last:
        # blocked roles sort last; keep a few visible (lower) instead of letting them fall off the list
        ok = [e for e in evals if not e.blocked_required]
        shown = ok[: cfg.max_roles] + [e for e in evals if e.blocked_required][: cfg.max_blocked_roles_shown]
    else:
        shown = evals[: cfg.max_roles]
    if role_id and role_id not in {e.role.id for e in shown}:
        extra = next((e for e in evals if e.role.id == role_id), None)
        if extra is not None:
            shown = shown + [extra]
    if debug is not None:
        debug.update(answers=a, held=held, area=area, evals=evals, shown=[e.role.id for e in shown], weekly_hours=weekly)
    recent = recent_jobs(snap, today)
    roles_json = []
    for e in shown:
        jobs, jobs_count = roadmap_jobs(snap, area.home.id, a.relocation, e.role.id, today, recent)
        roles_json.append({
            "roleId": e.role.id,
            "title": e.role.title.json(),
            "reason": role_reason(snap, e, a, held, cfg).json(),
            "demand": demand_text(snap, area, e.info, cfg).json(),
            "fit": e.fit,
            "recentJobs": jobs,
            "jobsCount": jobs_count,
            "jobsAsOf": window_end(snap, today, area.home.id).isoformat(),
            "searchLinks": search_links(cfg.job_search_links, role_search_phrase(e.role), area.home.name.en),
        })
    notes: list[Bi] = []
    if not area.has_data:
        notes.append(T.note_no_local_data(area.label if area.widened else area.home.name))
    if not shown:
        notes.append(T.NOTE_NO_ROLES)
        return {
            "roles": [], "selectedRoleId": None, "gap": {"have": [], "need": []}, "steps": [],
            "totalWeeks": 0, "totalCostInr": 0, "weeklyHours": weekly, "notes": [n.json() for n in notes],
        }

    sel = next((e for e in shown if e.role.id == role_id), shown[0])
    plan = sel.plan
    steps = []
    for c in plan.courses:
        alt = plan.free_alt.get(c.id) if c.cost_inr > 0 else None
        step: dict[str, Any] = {
            "course": course_json(c, plan.why_paid.get(c.id), alt.id if alt else None),
            "weeks": plan.weeks(c),
            "after": [snap.courses[p].title.json() for p in plan.after.get(c.id, []) if p in snap.courses],
        }
        if alt is not None:
            step["freeAlternative"] = {"id": alt.id, "title": alt.title.json()}
        steps.append(step)

    if area.has_data and not sel.info.sampled:
        notes.append(T.note_role_not_collected(sel.role.title, area.place))
    if sel.fit == "stretch":
        notes.append(T.NOTE_STRETCH)
    if area.other_label is not None:  # numbers really include other cities
        notes.append(T.note_widened(area.other_label))
    other_uncovered = [s for s in plan.uncovered if s not in plan.schedule_blocked]
    if plan.schedule_blocked and plan.blocked_course is not None:
        bc = plan.blocked_course
        rate = centre_rate(bc, cfg) or cfg.centre_hours_per_week.get("in_person", 25)
        notes.append(T.note_fulltime_centre(
            T.join_bi([snap.skills[s].name for s in plan.schedule_blocked]), rate, max(1, math.ceil(bc.total_hours / rate)),
        ))
    if other_uncovered:
        notes.append(T.note_uncovered(T.join_bi([snap.skills[s].name for s in other_uncovered]), plan.uncovered_by_constraints))
    if plan.trimmed:
        notes.append(T.note_trimmed(T.join_bi([snap.skills[s].name for s in plan.trimmed])))
    if plan.over_budget_course is not None:
        oc = plan.over_budget_course
        notes.append(T.note_long_path(
            plan.total_hours, plan.max_hours, oc.title,
            T.join_bi([snap.skills[s].name for s in oc.skills if s in set(sel.need)] or [oc.title]),
        ))
    notes.extend(plan.notes)
    centre = [c for c in plan.courses if c.mode == "in_person"]
    if centre:
        rates = sorted({int(round(plan.rate(c))) for c in centre})
        notes.append(T.note_in_person(T.join_bi([c.title for c in centre]), rates[-1]))
    blended = [c for c in plan.courses if c.mode == "blended"]
    if blended:
        notes.append(T.note_blended(T.join_bi([c.title for c in blended])))
    if plan.topup:
        notes.append(T.note_topup(T.join_bi([c.title for c in plan.topup]), plan.target_hours))
    if not sel.need:
        notes.append(T.NOTE_NOTHING_TO_LEARN)
    if plan.courses and all(c.cost_inr == 0 for c in plan.courses):
        notes.append(T.NOTE_ALL_FREE)
    if a.english in ("low", "medium") and any("hi" in c.languages for c in plan.courses):
        notes.append(T.NOTE_HINDI)

    ref = lambda s: {"id": s, "name": snap.skills[s].name.json()}  # noqa: E731
    return {
        "roles": roles_json,
        "selectedRoleId": sel.role.id,
        "gap": {"have": [ref(s) for s in sel.have], "need": [ref(s) for s in sel.need]},
        "steps": steps,
        "totalWeeks": plan.total_weeks,
        "totalCostInr": plan.total_cost,
        "weeklyHours": weekly,
        "notes": [n.json() for n in notes],
    }
