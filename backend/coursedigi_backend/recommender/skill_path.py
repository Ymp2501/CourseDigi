""""Learn a skill" mode: an ordered course path for ONE skill, from the learner's level to a chosen depth.
Pure functions over a `Snapshot` (same inputs as the job roadmap). See backend/RECOMMENDER.md "Learn a skill".

Depths: basic < intermediate < advanced. A course's depth for a skill is its `skill_depth` entry, else
inferred from level + hours (snapshot.infer_depth).

  start  = level:  none -> basic, some -> intermediate, confident -> advanced
  target = goal:   basics -> basic, confident -> intermediate, certificate -> max(intermediate, start)
           (when start > target the path is one course at the start depth, with a note)
  1. One course per depth in [start..target] (recommendable courses teaching the skill at that depth,
     usable on the learner's device and weekly hours - the job-mode `usable` rule). Ranking: free first
     (a paid course only when no free course fits that depth AND it is within the budget left), then
     language (hi/any -> Hindi when available; en -> English), device fit, online before centre,
     fewer hours (floored at min_effort_hours), better recognition, fewer skills (focused courses).
     For goal=certificate the LAST depth picks among courses that carry a certificate (language, device,
     mode, recognition, focus, hours); none -> a plain course, a note and goalReached=false.
  2. Prerequisites (level none only; otherwise the learner is assumed to know them): the skill's
     prerequisite skills + skills of the chosen courses' prerequisite courses (depth 1) and their
     prerequisite skills (depth 2, no further). ONE basic course each (lowest depth if no basic),
     skipped when the first chosen course already teaches the skill.
  3. Order: depth-2 prerequisites, depth-1 prerequisites, then the skill's steps basic -> advanced.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping

from . import text as T
from .config import RECOGNITION_RANK, RecConfig, budget_cap
from .engine import (
    MODE_RANK, PAID_EDGES, Answers, RecommendationError, centre_rate, course_allowed, course_json, has_certificate, paid_edge,
    schedule_blocked, usable,
)
from .snapshot import DEPTHS, Bi, CourseDef, Snapshot, skill_group

LEVEL_START = {"none": 0, "some": 1, "confident": 2}
GOAL_TARGET = {"basics": 0, "confident": 1, "certificate": 1}
DEVICES = ("phone", "shared_computer", "own_computer")
LANGUAGES = ("hi", "en", "any")
MAX_ROLES = 6


class SkillNotFound(LookupError):
    """Unknown skill, or one no recommendable course teaches (API: 404 not_found)."""


@dataclass(frozen=True)
class SkillAnswers:
    level: str
    goal: str
    device: str
    language: str = "any"
    hours: str = "5to10"
    budget: str = "0"

    @classmethod
    def from_web(cls, d: Mapping[str, Any]) -> "SkillAnswers":
        return cls(
            level=d.get("level"), goal=d.get("goal"), device=d.get("device"),  # type: ignore[arg-type]
            language=d.get("language") or "any", hours=d.get("hours") or "5to10", budget=d.get("budget") or "0",
        )


def validate(a: SkillAnswers, cfg: RecConfig) -> None:
    for name, value, allowed in (
        ("level", a.level, LEVEL_START), ("goal", a.goal, GOAL_TARGET), ("device", a.device, DEVICES),
        ("language", a.language, LANGUAGES), ("hours", a.hours, cfg.weekly_hours),
    ):
        if value not in allowed:
            raise RecommendationError(f"invalid {name}: {value!r}")
    if budget_cap(cfg, a.budget) is None:
        raise RecommendationError(f"invalid budget: {a.budget!r}")


def side_topic(c: CourseDef, skill_id: str) -> bool:
    """skill_id is not one of c's main subjects (c teaches some other skill more deeply)."""
    return DEPTHS.index(c.depth(skill_id)) < max(DEPTHS.index(c.depth(s)) for s in c.skills)


def side_skill_of_programme(c: CourseDef, skill_id: str, cfg: RecConfig) -> bool:
    """True when c is a long multi-skill programme and skill_id is only a side topic of it (not taught at its deepest level)."""
    if len(c.skills) < cfg.skill_broad_min_skills or c.total_hours <= cfg.skill_broad_min_hours:
        return False
    return side_topic(c, skill_id)


def _recog(c: CourseDef) -> int:
    return RECOGNITION_RANK.get(c.recognition or "completion", 3)


# ============================================================ catalogue


def learnable(snap: Snapshot) -> dict[str, list[CourseDef]]:
    """skill id -> recommendable courses teaching it (skills with none are left out)."""
    return {s: cs for s, cs in snap.courses_by_skill.items() if cs and s in snap.skills}


def skills_catalog(snap: Snapshot) -> dict[str, Any]:
    """GET /skills/catalog: groups in skills.yaml order ("other" last), skills by course count."""
    by_group: dict[str, list[dict[str, Any]]] = {}
    items = learnable(snap)
    for sid, courses in items.items():
        sk = snap.skills[sid]
        by_group.setdefault(sk.group, []).append({
            "id": sid, "label": sk.name.json(), "courseCount": len(courses),
            "freeCount": sum(1 for c in courses if c.cost_inr == 0),
            "hindiCount": sum(1 for c in courses if "hi" in c.languages),
            "_order": (sk.sort_order, sid),
        })
    groups = sorted((skill_group(snap, g) for g in by_group), key=lambda g: (g.sort_order, g.id))
    out = []
    for g in groups:
        skills = sorted(by_group[g.id], key=lambda x: (-x["courseCount"], x["_order"]))
        for x in skills:
            del x["_order"]
        out.append({"id": g.id, "title": g.title.json(), "skills": skills})
    return {"groups": out}


def used_in_roles(snap: Snapshot, skill_id: str, limit: int = MAX_ROLES) -> list[dict[str, Any]]:
    """Roles that require the skill: most job posts (all cities) first, else alphabetical."""
    demand: dict[str, int] = {}
    for (_c, r), row in snap.role_demand.items():
        demand[r] = demand.get(r, 0) + row.postings_total
    roles = [r for r in snap.roles.values() if skill_id in r.required_skills]
    roles.sort(key=lambda r: (-demand.get(r.id, 0), r.title.en.casefold(), r.id))
    return [{"roleId": r.id, "title": r.title.json()} for r in roles[:limit]]


# ============================================================ path


@dataclass
class _Pick:
    course: CourseDef
    skill: str
    depth: str
    why: tuple[str, Any] | None = None  # why a paid course: ("no_free", None) | ("certificate", free rival) | ("prerequisite", None)
    free_rival: CourseDef | None = None
    prereq: bool = False


def skill_roadmap(snap: Snapshot, skill_id: str, answers: SkillAnswers | Mapping[str, Any], config: RecConfig | None = None) -> dict[str, Any]:
    cfg = config or RecConfig()
    a = answers if isinstance(answers, SkillAnswers) else SkillAnswers.from_web(answers)
    validate(a, cfg)
    skill = snap.skills.get(skill_id)
    if skill is None or not snap.courses_by_skill.get(skill_id):
        raise SkillNotFound(skill_id)

    # job-mode course filters: device (phone -> phone courses) + full-time centre courses vs weekly hours.
    # english="high" switches off the job mode's Hindi-only rule: language is a preference here.
    ea = Answers(device=a.device, hours=a.hours, budget=a.budget, english="high")
    ea_computer = Answers(device="shared_computer", hours=a.hours, budget=a.budget, english="high")
    computer_fallback: list[CourseDef] = []  # phone learners: computer courses used where no phone course fits
    weekly = cfg.weekly_hours[a.hours]
    budget_left = budget_cap(cfg, a.budget) or 0
    want_lang = "en" if a.language == "en" else "hi"
    strict_lang = a.language in ("hi", "en")
    primary_device = "phone" if a.device == "phone" else "computer"

    start = LEVEL_START[a.level]
    target = GOAL_TARGET[a.goal]
    clamped = start > target and a.goal != "certificate"  # certificate = "at least intermediate"
    target = max(target, start)
    needed = list(DEPTHS[start : target + 1])
    want_cert = a.goal == "certificate"

    chosen: list[_Pick] = []
    chosen_ids: set[str] = set()
    notes: list[Bi] = []
    missing_depths: list[str] = []
    device_limited = False
    budget_blocked: list[tuple[str, int]] = []
    fulltime_blocked: dict[str, CourseDef] = {}  # depth -> shortest full-time centre course left out (weekly hours)
    cert_found: CourseDef | None = None

    def lang_miss(c: CourseDef) -> bool:
        return want_lang not in c.languages

    def rank(c: CourseDef, cert_step: bool = False) -> tuple:
        dev = int(c.device != primary_device)
        mode = MODE_RANK.get(c.mode or "online", 0)
        hours = max(c.total_hours, cfg.min_effort_hours)  # a 20-minute video is not "shorter" than a 10-hour course
        focus = len(c.skills)  # a course about this skill beats a broad job-role course that also touches it
        if cert_step:
            return (lang_miss(c), dev, mode, _recog(c), focus, hours, c.id)
        return (lang_miss(c), dev, mode, hours, _recog(c), focus, c.id)

    def choose(pool: list[CourseDef], cert_step: bool = False) -> tuple[CourseDef | None, CourseDef | None]:
        """(pick, cheapest over-budget paid course when nothing fits). Free first; paid within budget only."""
        free = [c for c in pool if c.cost_inr == 0]
        if free:
            return min(free, key=lambda c: rank(c, cert_step)), None
        paid = [c for c in pool if 0 < c.cost_inr <= budget_left]
        if paid:
            return min(paid, key=lambda c: rank(c, cert_step)), None
        over = [c for c in pool if c.cost_inr > budget_left]
        return None, (min(over, key=lambda c: (c.cost_inr, c.id)) if over else None)

    # ---- 1. one course per needed depth
    for i, depth in enumerate(needed):
        at_depth = [
            c for c in snap.courses_by_skill.get(skill_id, [])
            if c.depth(skill_id) == depth and c.id not in chosen_ids and not side_skill_of_programme(c, skill_id, cfg)
        ]
        pool = [c for c in at_depth if usable(c, ea, cfg)]
        if a.device == "phone" and any(not course_allowed(c, ea) for c in at_depth):
            device_limited = True
        last = i == len(needed) - 1
        pick: CourseDef | None = None
        over: CourseDef | None = None
        why: tuple[str, Any] | None = None
        rival: CourseDef | None = None
        if last and want_cert:
            certs = [c for c in pool if has_certificate(c)]
            pick, over = choose(certs, cert_step=True)
            if pick is None:  # certified full-time centre courses the learner's weekly hours rule out
                sched = [c for c in at_depth if has_certificate(c) and course_allowed(c, ea) and schedule_blocked(c, ea, cfg)]
                if sched:
                    fulltime_blocked[depth] = min(sched, key=lambda c: (c.total_hours, c.id))
            if pick is not None:
                cert_found = pick
                if pick.cost_inr > 0:
                    free_plain = [c for c in pool if c.cost_inr == 0]
                    rival = min(free_plain, key=rank) if free_plain else None
                    why = ("certificate", rival)
        if pick is None:
            pick, over2 = choose(pool)
            over = over or over2
            if pick is not None and pick.cost_inr > 0:
                why = ("no_free", None)
        if pick is not None and pick.cost_inr == 0:
            # A paid course within budget that is clearly better than the free pick (engine.paid_edge) and not far
            # more work replaces it; the free one is shown as the alternative.
            free_pick = pick
            upgrades = [
                (edge, c) for c in pool
                if 0 < c.cost_inr <= budget_left
                and not side_topic(c, skill_id)  # paying for a course where this skill is only a side topic: no
                and max(c.total_hours, cfg.min_effort_hours) <= cfg.paid_upgrade_max_effort_ratio * max(free_pick.total_hours, cfg.min_effort_hours)
                and (edge := paid_edge(c, free_pick, a.language == "hi", cfg)) is not None
                and not (last and want_cert and has_certificate(free_pick) and not has_certificate(c))
            ]
            if upgrades:
                edge, pick = min(upgrades, key=lambda ec: (PAID_EDGES.index(ec[0]), rank(ec[1], cert_step=last and want_cert)))
                rival = free_pick
                why = (edge, rival)
        if pick is None and a.device == "phone":
            # like the job roadmap: rather than an empty step, offer a computer course (CSC centre / cyber café)
            computer_pool = [c for c in at_depth if usable(c, ea_computer, cfg)]
            if last and want_cert:
                pick, _ = choose([c for c in computer_pool if has_certificate(c)], cert_step=True)
                if pick is not None:
                    cert_found = pick
            if pick is None:
                pick, _ = choose(computer_pool)
            if pick is not None:
                computer_fallback.append(pick)
                if pick.cost_inr > 0:
                    why = ("no_free", None)
        if pick is None:
            missing_depths.append(depth)
            sched = [c for c in at_depth if course_allowed(c, ea) and schedule_blocked(c, ea, cfg)]
            if sched:
                fulltime_blocked[depth] = min(sched, key=lambda c: (c.total_hours, c.id))
            if over is not None:
                budget_blocked.append((depth, over.cost_inr))
            continue
        chosen.append(_Pick(pick, skill_id, depth, why, rival))
        chosen_ids.add(pick.id)
        budget_left -= pick.cost_inr

    # ---- 2. prerequisites (learner starts from nothing)
    prereq_picks: list[_Pick] = []
    prereqs_added: list[str] = []
    prereqs_missing: list[str] = []
    lvl1: list[str] = []
    if a.level == "none" and chosen:
        lvl1 = [p for p in skill.prerequisites if p in snap.skills]
        for pk in chosen:
            for pid in pk.course.prerequisites:
                pc = snap.courses.get(pid)
                if pc is not None:
                    lvl1 += [s for s in pc.skills if s in snap.skills]
        lvl1 = [s for s in dict.fromkeys(lvl1) if s != skill_id]
        lvl2 = [p for s in lvl1 for p in snap.skills[s].prerequisites if p in snap.skills]
        lvl2 = [s for s in dict.fromkeys(lvl2) if s != skill_id and s not in lvl1]
        taught = set(chosen[0].course.skills)  # a later course teaching it comes too late
        for tier in (lvl2, lvl1):
            for p in tier:
                if p in taught:
                    continue
                cands = [
                    c for c in snap.courses_by_skill.get(p, [])
                    if c.id not in chosen_ids and usable(c, ea, cfg) and not side_skill_of_programme(c, p, cfg)
                ]
                if not cands:
                    prereqs_missing.append(p)
                    continue
                low = min(DEPTHS.index(c.depth(p)) for c in cands)
                pick, _ = choose([c for c in cands if DEPTHS.index(c.depth(p)) == low])
                if pick is None:
                    prereqs_missing.append(p)
                    continue
                prereq_picks.append(_Pick(pick, p, pick.depth(p), ("prerequisite", None) if pick.cost_inr > 0 else None, prereq=True))
                chosen_ids.add(pick.id)
                budget_left -= pick.cost_inr
                taught |= set(pick.skills)
                prereqs_added.append(p)

    # ---- 3. order + steps
    ordered = prereq_picks + chosen
    after: dict[str, list[str]] = {}
    for pk in prereq_picks:  # a depth-1 prerequisite comes after the course(s) for its own prerequisites
        own = set(snap.skills[pk.skill].prerequisites)
        after[pk.course.id] = [q.course.id for q in prereq_picks if q is not pk and q.skill in own]
    direct = set(lvl1) if prereq_picks else set()
    for i, pk in enumerate(chosen):  # each depth after the one before; the first after the direct prerequisites
        after[pk.course.id] = [chosen[i - 1].course.id] if i else [q.course.id for q in prereq_picks if q.skill in direct]

    def weeks(c: CourseDef) -> int:
        return max(1, math.ceil(c.total_hours / (centre_rate(c, cfg) or weekly)))

    first_main = chosen[0].course if chosen else None
    steps = []
    for pk in ordered:
        c = pk.course
        why_paid: Bi | None = None
        alt: CourseDef | None = None
        if c.cost_inr > 0:
            kind = pk.why[0] if pk.why else "no_free"
            if c.why_paid is not None:
                why_paid = c.why_paid
            elif kind == "paid_choice" and pk.free_rival is not None:
                why_paid = T.why_paid_choice(c.cost_inr, c.recognition, pk.free_rival.title)
            elif kind == "recognition" and pk.free_rival is not None:
                why_paid = T.why_paid_recognition(c.cost_inr, c.recognition, pk.free_rival.title)
            elif kind == "adds_certificate" and pk.free_rival is not None:
                why_paid = T.why_paid_adds_certificate(c.cost_inr, c.recognition, pk.free_rival.title)
            elif kind == "hindi" and pk.free_rival is not None:
                why_paid = T.why_paid_hindi(c.cost_inr, pk.free_rival.title)
            elif kind == "certificate" and pk.free_rival is not None:
                why_paid = T.why_paid_recognition(c.cost_inr, c.recognition, pk.free_rival.title)
            elif kind == "certificate":
                why_paid = T.why_paid_skill_certificate(c.cost_inr, c.recognition)
            elif kind == "prerequisite" and first_main is not None:
                why_paid = T.why_paid_prerequisite(c.cost_inr, first_main.title)
            else:
                why_paid = T.why_paid_skill_level(c.cost_inr, snap.skills[pk.skill].name, pk.depth)
            alt = pk.free_rival
            fa = snap.courses.get(c.free_alternative_id or "")
            if alt is None and fa is not None and fa.cost_inr == 0 and usable(fa, ea, cfg):
                alt = fa
        step: dict[str, Any] = {
            "course": course_json(c, why_paid, alt.id if alt else None),
            "weeks": weeks(c),
            "after": [snap.courses[p].title.json() for p in after.get(c.id, []) if p in snap.courses],
            "depth": pk.depth,
        }
        if alt is not None:
            step["freeAlternative"] = {"id": alt.id, "title": alt.title.json()}
        steps.append(step)

    # ---- notes
    name = skill.name
    if clamped:
        notes.append(T.skill_note_already_there(name, DEPTHS[start]))
    elif start > 0:
        notes.append(T.skill_note_knows_basics(name, DEPTHS[start]))
    if prereqs_added:
        notes.append(T.skill_note_prereqs(name, T.join_bi([snap.skills[s].name for s in prereqs_added]), len(prereqs_added)))
    if prereqs_missing:
        notes.append(T.skill_note_prereq_missing(T.join_bi([snap.skills[s].name for s in prereqs_missing])))
    blocked = dict(budget_blocked)
    for d, fc in fulltime_blocked.items():
        if d not in missing_depths:  # the step exists, but only a full-time centre course carries a certificate
            rate = centre_rate(fc, cfg) or cfg.centre_hours_per_week.get("in_person", 25)
            notes.append(T.note_fulltime_centre(name, rate, max(1, math.ceil(fc.total_hours / rate))))
    for d in missing_depths:
        if d in fulltime_blocked:
            fc = fulltime_blocked[d]
            rate = centre_rate(fc, cfg) or cfg.centre_hours_per_week.get("in_person", 25)
            notes.append(T.note_fulltime_centre(name, rate, max(1, math.ceil(fc.total_hours / rate))))
        if d in blocked:
            notes.append(T.skill_note_budget(name, d, blocked[d]))
        elif d not in fulltime_blocked:
            exists = any(c.depth(skill_id) == d for c in snap.courses_by_skill.get(skill_id, []))
            notes.append(T.skill_note_no_depth(name, d, exists))
    if computer_fallback:
        notes.append(T.skill_note_computer_fallback(T.join_bi([c.title for c in computer_fallback])))
    elif device_limited:
        notes.append(T.skill_note_device(name))
    if strict_lang:
        off = [pk.course for pk in ordered if lang_miss(pk.course)]
        if off:
            notes.append(T.skill_note_language(T.join_bi([c.title for c in off]), want_lang))
    if want_cert:
        if cert_found is not None:
            notes.append(T.skill_note_certificate(cert_found.title))
        elif chosen:
            notes.append(T.skill_note_no_certificate(name))
    courses = [pk.course for pk in ordered]
    centre = [c for c in courses if c.mode == "in_person"]
    if centre:
        rates = sorted({int(round(centre_rate(c, cfg) or weekly)) for c in centre})
        notes.append(T.note_in_person(T.join_bi([c.title for c in centre]), rates[-1]))
    blended = [c for c in courses if c.mode == "blended"]
    if blended:
        notes.append(T.note_blended(T.join_bi([c.title for c in blended])))
    if courses and all(c.cost_inr == 0 for c in courses):
        notes.append(T.NOTE_ALL_FREE)

    goal_reached = bool(chosen) and needed[-1] not in missing_depths and (not want_cert or cert_found is not None)
    g = skill_group(snap, skill.group)
    return {
        "kind": "skill",
        "skill": {"id": skill.id, "label": name.json(), "group": {"id": g.id, "title": g.title.json()}},
        "steps": steps,
        "totalWeeks": sum(s["weeks"] for s in steps),
        "totalCostInr": sum(c.cost_inr for c in courses),
        "weeklyHours": weekly,
        "notes": [n.json() for n in notes],
        "canDo": [x.json() for x in skill.can_do],
        "prereqsAdded": [snap.skills[s].name.json() for s in prereqs_added],
        "usedInRoles": used_in_roles(snap, skill_id),
        "goalReached": goal_reached,
    }
