"""Rule-based roadmap recommender (v1). Pure functions over a `Snapshot`.

Entry point: `recommend(snapshot, answers, role_id=None, config=None) -> dict` returning the
web app's `Roadmap` JSON (camelCase). The algorithm is described step by step in
backend/RECOMMENDER.md; section numbers in comments refer to it.
"""
from __future__ import annotations

import datetime as dt
import heapq
import math
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from . import text as T
from .config import DEVICE_RANK, ENGLISH_RANK, QUAL_RANK, RECOGNITION_RANK, RecConfig
from .snapshot import Bi, CityDef, CourseDef, RoleDef, Snapshot

QUALIFICATIONS = set(QUAL_RANK)
SUBJECTS = {"commerce", "arts", "science", "computer", "education", "other"}
TEACHING = {"bed", "deled", "ctet", "stet", "none"}
RELOCATION = {"city", "state", "india"}
INTERESTS = {"computers", "people", "numbers", "teaching", "field"}
MODE_RANK = {"online": 0, "blended": 1, "in_person": 2}


class RecommendationError(ValueError):
    """Bad input the user can fix (maps to API error code `validation`)."""

    code = "validation"


# ============================================================ input


@dataclass(frozen=True)
class Answers:
    qualification: str | None = None
    subject: str | None = None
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
        return cls(
            qualification=d.get("qualification"),
            subject=d.get("subject"),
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
        ("budget", a.budget, set(cfg.budget_cap_inr)),
    ]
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


def held_skills(snap: Snapshot, a: Answers, cfg: RecConfig) -> set[str]:
    """Ticked onboarding skills (unknown ids ignored) + skills implied by other answers +
    prerequisites of anything held (knowing Excel implies knowing computer basics)."""
    base = set(a.skills)
    keys = [f"qualification:{a.qualification}", f"subject:{a.subject}", f"english:{a.english}"]
    keys += [f"teaching:{t}" for t in a.teaching_quals]
    for k in keys:
        base.update(cfg.implied_skills.get(k, ()))
    return skill_closure(snap, base)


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
    has_data = bool(starts)
    days = max(1, (max(ends) - min(starts)).days) if has_data else 60
    return Area(home=home, city_ids=ids, label=label, widened=len(ids) > 1, has_data=has_data, days=days)


@dataclass
class RoleDemandInfo:
    local: int
    total: int  # all cities in the area
    weighted: float
    skill_share: dict[str, float] = field(default_factory=dict)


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
    return RoleDemandInfo(local=local, total=total, weighted=local + cfg.relocation_weight * (total - local), skill_share=share)


def demand_text(area: Area, info: RoleDemandInfo, cfg: RecConfig) -> Bi:
    place = area.label if area.widened else area.home.name
    if not area.has_data:
        return T.demand_no_data(area.home.name)
    if info.total == 0:
        return T.demand_none_for_role(place, area.days)
    if info.total < cfg.min_postings_for_signal:
        return T.demand_thin(place, info.total, area.days)
    if area.widened and info.total > info.local:
        return T.demand_wider(area.label, info.total, area.home.name, info.local, area.days)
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

    def weeks(self, c: CourseDef) -> int:
        return max(1, math.ceil(c.total_hours / self.weekly_hours))

    @property
    def total_weeks(self) -> int:
        return sum(self.weeks(c) for c in self.courses)

    @property
    def total_cost(self) -> int:
        return sum(c.cost_inr for c in self.courses)


def course_allowed(c: CourseDef, a: Answers) -> bool:
    if a.device == "phone" and c.device != "phone":
        return False
    if a.english == "low" and "hi" not in c.languages:
        return False
    return True


def _recog(c: CourseDef) -> int:
    return RECOGNITION_RANK.get(c.recognition or "completion", 3)


def plan_path(snap: Snapshot, gap: list[str], held: set[str], a: Answers, cfg: RecConfig, role_field: str | None = None) -> Plan:
    weekly = cfg.weekly_hours.get(a.hours, 7)
    budget_left = cfg.budget_cap_inr.get(a.budget, 0)
    prefer_hi = a.english in ("low", "medium")
    gap_set = set(gap)
    pool = sorted({c.id: c for s in gap for c in snap.courses_by_skill.get(s, []) if course_allowed(c, a)}.values(), key=lambda c: c.id)

    chosen: list[CourseDef] = []
    chosen_ids: set[str] = set()
    why_kind: dict[str, tuple[str, Any]] = {}
    free_alt: dict[str, CourseDef] = {}
    uncovered = set(gap)

    def new(c: CourseDef) -> set[str]:
        return set(c.skills) & uncovered

    def key(c: CourseDef) -> tuple:
        off_field = int(role_field is not None and role_field not in c.fields)
        off_topic = sum(1 for s in c.skills if s not in gap_set and s not in held)
        centre = MODE_RANK.get(c.mode or "online", 0)  # prefer online when otherwise equally good
        return (-len(new(c)), off_field, off_topic, _recog(c), int(prefer_hi and "hi" not in c.languages), centre, c.total_hours, c.cost_inr, c.id)

    # 5a. greedy weighted set cover, free first
    while uncovered:
        cands = [c for c in pool if c.id not in chosen_ids and new(c)]
        free = [c for c in cands if c.cost_inr == 0]
        paid = [c for c in cands if 0 < c.cost_inr <= budget_left]
        if not free and not paid:
            break
        # A paid course may replace the best free course *for the same skills* only if its
        # recognition is strictly better and it covers at least as many missing skills.
        upgrades: list[tuple[CourseDef, CourseDef]] = []
        for p in paid:
            rivals = [c for c in free if new(c) & new(p)]
            if rivals:
                rival = min(rivals, key=key)
                if _recog(p) < _recog(rival) and len(new(p)) >= len(new(rival)):
                    upgrades.append((p, rival))
        if upgrades:
            pick, rival = min(upgrades, key=lambda pr: key(pr[0]))
            why_kind[pick.id] = ("recognition", rival)
            free_alt[pick.id] = rival
        elif free:
            pick = min(free, key=key)
        else:  # only paid courses teach what is left
            pick = min(paid, key=key)
            why_kind[pick.id] = ("no_free", sorted(new(pick), key=gap.index))
        chosen.append(pick)
        chosen_ids.add(pick.id)
        uncovered -= set(pick.skills)
        budget_left -= pick.cost_inr

    # 5b. drop courses made redundant by later picks (classic set-cover clean-up)
    for c in list(reversed(chosen)):
        others = set().union(*(set(o.skills) for o in chosen if o.id != c.id)) if len(chosen) > 1 else set()
        if (set(c.skills) & gap_set) - uncovered <= others:
            chosen.remove(c)
            chosen_ids.discard(c.id)
            budget_left += c.cost_inr
            why_kind.pop(c.id, None)
            free_alt.pop(c.id, None)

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
            if course_allowed(p, a) and p.cost_inr <= budget_left:
                chosen.append(p)
                chosen_ids.add(p.id)
                budget_left -= p.cost_inr
                if p.cost_inr > 0:
                    why_kind[p.id] = ("prerequisite", c)
                hard.add((p.id, c.id))
                queue.append(p)
            else:
                notes.append(T.note_prereq_skipped(c.title, p.title))

    # 5d. order: course prerequisites (hard), then skill prerequisite order (soft), then level
    ordered = _order(snap, chosen, hard)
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
        elif kind == "prerequisite":
            why_paid[c.id] = T.why_paid_prerequisite(c.cost_inr, extra.title)
        else:
            why_paid[c.id] = T.why_paid_no_free(c.cost_inr, T.join_bi([snap.skills[s].name for s in extra if s in snap.skills]))
        alt = snap.courses.get(c.free_alternative_id or "")
        if c.id not in free_alt and alt is not None and alt.cost_inr == 0 and course_allowed(alt, a):
            free_alt[c.id] = alt

    left = [s for s in gap if s in uncovered]
    by_constraints = any(snap.courses_by_skill.get(s) for s in left)
    return Plan(
        courses=ordered, after=after, why_paid=why_paid, free_alt=free_alt, uncovered=left,
        uncovered_by_constraints=by_constraints, notes=notes, weekly_hours=weekly,
    )


def _order(snap: Snapshot, chosen: list[CourseDef], hard: set[tuple[str, str]]) -> list[CourseDef]:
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
        return (c.level, min((depth.get(s, 0) for s in c.skills), default=0), c.id)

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


def evaluate_roles(snap: Snapshot, a: Answers, held: set[str], area: Area, cfg: RecConfig) -> list[RoleEval]:
    evals: list[RoleEval] = []
    for role in snap.roles.values():
        fit, _why = eligibility(snap, role, a, held, cfg)
        if fit is None:
            continue
        info = role_demand(snap, area, role.id, cfg)
        have, need = skill_gap(snap, role, info, held, cfg)
        evals.append(RoleEval(role, fit, info, have, need, plan_path(snap, need, held, a, cfg, role.field)))
    max_w = max((e.info.weighted for e in evals), default=0.0)
    for e in evals:
        demand = 0.5 if not area.has_data else (math.log1p(e.info.weighted) / math.log1p(max_w) if max_w > 0 else 0.0)
        interest = 0.5 if not a.interests else (1.0 if set(a.interests) & set(e.role.interests) else 0.0)
        req = [s for s in e.role.required_skills if s in snap.skills]
        skills = (sum(1 for s in req if s in held) / len(req)) if req else 1.0
        weeks = 1 - min(e.plan.total_weeks, cfg.weeks_horizon) / cfg.weeks_horizon
        uncovered_req = sum(1 for s in e.plan.uncovered if s in req)
        e.score = round(
            cfg.w_demand * demand + cfg.w_interest * interest + cfg.w_skills * skills + cfg.w_weeks * weeks
            - (cfg.stretch_penalty if e.fit == "stretch" else 0.0) - cfg.uncovered_penalty * uncovered_req
            - cfg.overqualification_penalty * max(0, QUAL_RANK[a.qualification or "other"] - QUAL_RANK.get(e.role.min_qualification, 0)),
            6,
        )
    evals.sort(key=lambda e: (-e.score, e.role.sort_order, e.role.id))
    return evals


def role_reason(snap: Snapshot, e: RoleEval, a: Answers, held: set[str]) -> Bi:
    req = [s for s in e.role.required_skills if s in snap.skills]
    parts: list[Bi | None] = [e.role.summary if (e.role.summary.en or e.role.summary.hi) else None]
    if req:
        parts.append(T.have_skills(sum(1 for s in req if s in held), len(req)))
    matched = [i for i in e.role.interests if i in set(a.interests)]
    if matched:
        parts.append(T.interest_match([T.INTEREST[i] for i in matched if i in T.INTEREST]))
    if e.role.requires_teaching_qual:
        used = [T.TEACHING_QUAL[t] for t in e.role.requires_teaching_qual if t in a.teaching_quals and t in T.TEACHING_QUAL]
        if used:
            parts.append(T.teaching_qual_used(used))
    if e.fit == "stretch":
        parts.append(T.STRETCH_REASON)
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
    if why_paid is not None:
        out["whyPaid"] = why_paid.json()
    if free_alt_id:
        out["freeAlternativeId"] = free_alt_id
    return out


def recommend(snap: Snapshot, answers: Answers | Mapping[str, Any], role_id: str | None = None, config: RecConfig | None = None) -> dict[str, Any]:
    cfg = config or RecConfig()
    a = answers if isinstance(answers, Answers) else Answers.from_web(answers)
    validate(snap, a, cfg)
    held = held_skills(snap, a, cfg)
    area = area_for(snap, a)
    weekly = cfg.weekly_hours[a.hours]
    evals = evaluate_roles(snap, a, held, area, cfg)

    shown = evals[: cfg.max_roles]
    if role_id and role_id not in {e.role.id for e in shown}:
        extra = next((e for e in evals if e.role.id == role_id), None)
        if extra is not None:
            shown = shown + [extra]
    roles_json = [
        {
            "roleId": e.role.id,
            "title": e.role.title.json(),
            "reason": role_reason(snap, e, a, held).json(),
            "demand": demand_text(area, e.info, cfg).json(),
            "fit": e.fit,
        }
        for e in shown
    ]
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

    if sel.fit == "stretch":
        notes.append(T.NOTE_STRETCH)
    if area.widened and area.has_data:
        notes.append(T.note_widened(area.label))
    if plan.uncovered:
        notes.append(T.note_uncovered(T.join_bi([snap.skills[s].name for s in plan.uncovered]), plan.uncovered_by_constraints))
    notes.extend(plan.notes)
    centre = [c for c in plan.courses if c.mode == "in_person"]
    if centre:
        notes.append(T.note_in_person(T.join_bi([c.title for c in centre])))
    blended = [c for c in plan.courses if c.mode == "blended"]
    if blended:
        notes.append(T.note_blended(T.join_bi([c.title for c in blended])))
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
