"""Recommender tester for admins: the normal Roadmap plus why each role ranked where it did."""
from __future__ import annotations

import dataclasses
from typing import Any

from ..recommender import RecConfig, Snapshot, recommend
from ..recommender.config import DEVICE_RANK, ENGLISH_RANK, QUAL_RANK
from ..recommender.engine import Answers, RoleEval, _expand_needed, demand_text

REASONS = {
    "qualification": "qualification below the role's minimum",
    "subject": "degree subject not accepted by the role",
    "teaching_qual": "role needs a teaching qualification the user does not have",
    "english": "English more than one level below the role's minimum",
    "device": "the user's device is below what the job needs",
    "device_training": "phone-only user, but a required skill is only taught by computer courses",
}


def _exclusion_detail(snap: Snapshot, role_id: str, reason: str, a: Answers, held: set[str]) -> str:
    r = snap.roles[role_id]
    if reason == "qualification":
        return f"needs {r.min_qualification} (rank {QUAL_RANK.get(r.min_qualification, 0)}), user has {a.qualification} (rank {QUAL_RANK.get(a.qualification or 'other', 0)})"
    if reason == "subject":
        return f"accepts {', '.join(r.accepted_subjects)}; user: {a.qualification}/{a.subject or '-'}"
    if reason == "teaching_qual":
        return f"needs one of {', '.join(r.requires_teaching_qual)}; user has {', '.join(a.teaching_quals) or 'none'}"
    if reason == "english":
        return f"needs {r.english_min} (rank {ENGLISH_RANK.get(r.english_min, 0)}), user has {a.english}"
    if reason == "device":
        return f"needs {r.device_min} (rank {DEVICE_RANK.get(r.device_min, 0)}), user has {a.device}"
    if reason == "device_training":
        bad = [
            s for s in _expand_needed(snap, list(r.required_skills), held)
            if s not in held and snap.courses_by_skill.get(s) and not any(c.device == "phone" for c in snap.courses_by_skill[s])
        ]
        return f"no phone course for: {', '.join(bad)}"
    return reason


def _role(snap: Snapshot, e: RoleEval, rank: int, comps: dict[str, tuple[float, float]], debug: dict[str, Any],
          selected: str | None, cfg: RecConfig) -> dict[str, Any]:
    plan = e.plan
    topup = {c.id for c in plan.topup}
    components = [
        {"name": k, "value": round(v, 4), "weight": w, "contribution": round(v * w, 4)}
        for k, (v, w) in comps.items()
    ]
    return {
        "rank": rank,
        "role_id": e.role.id,
        "title": e.role.title.en,
        "field": e.role.field,
        "fit": e.fit,
        "shown": e.role.id in debug["shown"],
        "selected": e.role.id == selected,
        "score": e.score,
        "components": components,
        "blocked_required": e.blocked_required,
        "subject_match": e.subject,
        "trade_match": e.trade,
        "demand": {
            "local": e.info.local, "total": e.info.total, "weighted": round(e.info.weighted, 3),
            "normalised": round(e.demand, 4), "sampled": e.info.sampled, "home_sampled": e.info.home_sampled,
            "by_city": [{"city_id": c, "postings": n} for c, n in e.info.by_city],
            "text": demand_text(snap, debug["area"], e.info, cfg).en,
        },
        "have": e.have,
        "need": e.need,
        "plan": {
            "courses": [
                {
                    "id": c.id, "title": c.title.en, "provider": c.provider, "cost_inr": c.cost_inr,
                    "total_hours": c.total_hours, "weeks": plan.weeks(c), "mode": c.mode or "online",
                    "languages": list(c.languages), "device": c.device, "recognition": c.recognition,
                    "topup": c.id in topup, "why_paid": plan.why_paid[c.id].en if c.id in plan.why_paid else None,
                    "free_alternative_id": plan.free_alt[c.id].id if c.id in plan.free_alt else None,
                    "after": plan.after.get(c.id, []),
                }
                for c in plan.courses
            ],
            "total_hours": round(plan.total_hours, 1),
            "total_weeks": plan.total_weeks,
            "total_cost_inr": plan.total_cost,
            "weekly_hours": plan.weekly_hours,
            "max_training_hours": plan.max_hours,
            "readiness_target_hours": plan.target_hours,
            "trimmed": plan.trimmed,
            "uncovered": plan.uncovered,
            "schedule_blocked": plan.schedule_blocked,
            "constrained": plan.constrained,
            "notes": [n.en for n in plan.notes],
            "trace": plan.trace,
        },
    }


def recommend_debug(snap: Snapshot, answers: dict[str, Any], role_id: str | None, cfg: RecConfig) -> dict[str, Any]:
    debug: dict[str, Any] = {}
    roadmap = recommend(snap, answers, role_id, cfg, debug=debug)
    a: Answers = debug["answers"]
    held: set[str] = debug["held"]
    implied = [
        {"rule": r.id, "skills": [s for s in r.skills if s in snap.skills]}
        for r in cfg.implied_rules
        if r.matches({"qualification": a.qualification, "subject": a.subject, "trade": a.trade, "english": a.english,
                      "teaching": a.teaching_quals, "device": a.device})
    ]
    area = debug["area"]
    comps = debug.get("components", {})
    selected = roadmap.get("selectedRoleId")
    return {
        "roadmap": roadmap,
        "debug": {
            "answers": {k: (list(v) if isinstance(v, tuple) else v) for k, v in dataclasses.asdict(a).items()},
            "held_skills": {
                "ticked": [s for s in a.skills if s in snap.skills],
                "ignored_ticked": [s for s in a.skills if s not in snap.skills],
                "implied_rules": implied,
                "all": sorted(held),
            },
            "area": {
                "home": area.home.id, "cities": len(area.city_ids), "widened": area.widened, "has_data": area.has_data,
                "window_days": area.days, "data_cities": list(area.data_order), "label": area.place.en,
            },
            "weekly_hours": debug["weekly_hours"],
            "budget_cap_inr": cfg.budget_cap_inr.get(a.budget),
            "roles": [_role(snap, e, i + 1, comps.get(e.role.id, {}), debug, selected, cfg) for i, e in enumerate(debug["evals"])],
            "excluded": [
                {"role_id": x["role_id"], "title": snap.roles[x["role_id"]].title.en, "reason": x["reason"],
                 "reason_text": REASONS.get(x["reason"], x["reason"]), "detail": _exclusion_detail(snap, x["role_id"], x["reason"], a, held)}
                for x in debug.get("excluded", [])
            ],
            "config": {
                "max_roles": cfg.max_roles, "blocked_roles_last": cfg.blocked_roles_last,
                "weights": {"demand": cfg.w_demand, "interest": cfg.w_interest, "skills": cfg.w_skills, "speed": cfg.w_weeks,
                            "subject": cfg.w_subject, "trade": cfg.w_trade},
                "penalties": {"stretch": cfg.stretch_penalty, "uncovered": cfg.uncovered_penalty,
                              "blocked": cfg.blocked_required_penalty, "overqualification_per_level": cfg.overqualification_penalty},
            },
        },
    }
