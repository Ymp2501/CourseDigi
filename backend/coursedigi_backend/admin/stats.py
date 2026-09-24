"""Read-only aggregates for the admin dashboard, demand and users screens."""
from __future__ import annotations

import csv
import datetime as dt
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..recommender import Snapshot
from ..recommender.engine import city_sampled
from .courses import all_links, missing_fields

ATTENTION_LIMIT = 12


def _iso(v: Any) -> Any:
    return v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v


def _count(session: Session, model) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def overview(session: Session, snap: Snapshot) -> dict[str, Any]:
    lk = all_links(session)
    known_skills = set(session.scalars(select(m.Skill.id).where(m.Skill.active.is_(True))))
    courses = list(session.scalars(select(m.Course)))
    active = [c for c in courses if c.active]
    missing_by: dict[str, list[str]] = defaultdict(list)
    for c in active:
        rec = {"cost_inr": c.cost_inr, "total_hours": c.total_hours, "languages": c.languages, "device": c.device, "skills": lk[c.id]["skills"]}
        for f in missing_fields(rec, known_skills):
            missing_by[f].append(c.id)
    unverified = [c for c in active if not c.verified]
    by_mode = Counter((c.mode or "online") for c in active)
    by_origin = Counter(c.origin for c in active)

    # demand per city: postings, sampled vs not
    postings = defaultdict(int)
    window: list[dt.date] = []
    for r in session.scalars(select(m.RoleDemand)):
        postings[r.city_id] += r.postings_total
        window += [r.window_start, r.window_end]
    cities = sorted(snap.demand_cities | snap.coverage_cities)
    demand_cities = []
    for cid in cities:
        sampled = [rid for rid in snap.roles if city_sampled(snap, cid, rid)]
        unsampled = [rid for rid in snap.roles if rid not in set(sampled)]
        demand_cities.append({
            "city_id": cid, "name": snap.cities[cid].name.en if cid in snap.cities else cid,
            "postings": postings.get(cid, 0), "roles_sampled": len(sampled), "roles_not_sampled": len(unsampled),
            "unsampled_roles": unsampled,
        })
    loads = session.scalars(select(m.DataLoad).order_by(m.DataLoad.id.desc()).limit(10))
    skills_total = _count(session, m.Skill)
    return {
        "courses": {
            "total": len(courses),
            "active": len(active),
            "inactive": len(courses) - len(active),
            "recommendable": sum(1 for c in active if c.is_complete),
            "verified": sum(1 for c in active if c.verified),
            "unverified": len(unverified),
            "unverified_pct": round(100 * len(unverified) / len(active), 1) if active else 0.0,
            "free": sum(1 for c in active if c.cost_inr == 0),
            "paid": sum(1 for c in active if (c.cost_inr or 0) > 0),
            "hindi": sum(1 for c in active if "hi" in (c.languages or [])),
            "missing": {k: len(v) for k, v in sorted(missing_by.items())},
            "by_mode": dict(sorted(by_mode.items())),
            "by_source_file": dict(sorted(by_origin.items())),
            "overrides": _count(session, m.CourseOverride),
        },
        "taxonomy": {
            "fields": _count(session, m.Field),
            "roles": session.scalar(select(func.count()).select_from(m.Role).where(m.Role.active.is_(True))) or 0,
            "skills": skills_total,
            "onboarding_skills": session.scalar(select(func.count()).select_from(m.Skill).where(m.Skill.onboarding.is_(True), m.Skill.active.is_(True))) or 0,
            "cities": _count(session, m.City),
        },
        "demand": {
            "cities": demand_cities,
            "total_postings": sum(postings.values()),
            "window_start": _iso(min(window)) if window else None,
            "window_end": _iso(max(window)) if window else None,
        },
        "attention": {
            "missing": {k: v[:ATTENTION_LIMIT] for k, v in sorted(missing_by.items())},
            "unverified_sample": [c.id for c in sorted(unverified, key=lambda c: c.id)[:ATTENTION_LIMIT]],
        },
        "data_loads": [
            {"id": d.id, "kind": d.kind, "source_file": d.source_file, "rows_read": d.rows_read, "rows_loaded": d.rows_loaded,
             "rows_skipped": d.rows_skipped, "loaded_at": _iso(d.loaded_at),
             "warnings": (d.details or {}).get("warnings_total", 0)}
            for d in loads
        ],
        "users": users_summary(session)["counts"],
    }


def read_portal_counts(path: Path | None) -> dict[tuple[str, str], list[dict[str, Any]]] | None:
    """scraper/exports/portal_counts.csv (job-portal headline counts), or None when absent."""
    if path is None or not path.is_file():
        return None
    out: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                n = int(row.get("count") or 0)
            except ValueError:
                continue
            out[(row.get("city_id") or "", row.get("role_id") or "")].append(
                {"domain": row.get("domain") or "", "count": n, "text": row.get("text") or "", "fetched_at": row.get("fetched_at") or ""}
            )
    return out


def demand(snap: Snapshot, portal_path: Path | None) -> dict[str, Any]:
    portal = read_portal_counts(portal_path)
    cities = sorted(snap.demand_cities | snap.coverage_cities)
    out = []
    for cid in cities:
        rows = []
        for rid, role in snap.roles.items():
            rd = snap.role_demand.get((cid, rid))
            sk = snap.skill_demand.get((cid, rid), {})
            top = sorted(sk.items(), key=lambda kv: (-(kv[1].postings_with_skill / kv[1].postings_total if kv[1].postings_total else 0), kv[0]))[:5]
            row: dict[str, Any] = {
                "role_id": rid, "title": role.title.en, "field": role.field,
                "sampled": city_sampled(snap, cid, rid),
                "coverage_known": cid in snap.coverage_cities,
                "postings": rd.postings_total if rd else max((r.postings_total for r in sk.values()), default=0),
                "top_skills": [
                    {"skill_id": s, "name": snap.skills[s].name.en if s in snap.skills else s,
                     "share": round(r.postings_with_skill / r.postings_total, 3) if r.postings_total else 0.0}
                    for s, r in top
                ],
            }
            if portal is not None:
                row["portal_counts"] = portal.get((cid, rid), [])
            rows.append(row)
        rows.sort(key=lambda r: (-r["postings"], not r["sampled"], r["role_id"]))
        wins = [x for (c, _), x in snap.role_demand.items() if c == cid]
        out.append({
            "city_id": cid, "name": snap.cities[cid].name.en if cid in snap.cities else cid,
            "window_start": _iso(min(w.window_start for w in wins)) if wins else None,
            "window_end": _iso(max(w.window_end for w in wins)) if wins else None,
            "postings": sum(r["postings"] for r in rows),
            "sampled": sum(1 for r in rows if r["sampled"]),
            "not_sampled": sum(1 for r in rows if not r["sampled"]),
            "roles": rows,
        })
    return {"cities": out, "portal_counts_available": portal is not None}


def users_summary(session: Session) -> dict[str, Any]:
    """Aggregates only (no personal data). The user tables are placeholders until real accounts exist."""
    progress = Counter(s for s in session.scalars(select(m.CourseProgressRow.status)))
    consent = Counter(s for s in session.scalars(select(m.User.consent_status)))
    outcomes = list(session.execute(select(m.OutcomeRow.got_interview, m.OutcomeRow.got_job)))
    return {
        "placeholder": True,
        "note": "Accounts, progress and outcomes are not implemented in v1 (those endpoints return 501); "
                "these tables stay empty until they are.",
        "counts": {
            "users": _count(session, m.User),
            "users_with_answers": _count(session, m.UserAnswers),
            "progress_rows": _count(session, m.CourseProgressRow),
            "outcomes": len(outcomes),
        },
        "progress_by_status": {k: progress.get(k, 0) for k in ("not_started", "in_progress", "finished", "stopped")},
        "consent_by_status": {k: consent.get(k, 0) for k in ("not_needed", "required", "pending", "approved", "declined")},
        "outcomes": {
            "got_interview": sum(1 for i, _ in outcomes if i),
            "got_job": sum(1 for _, j in outcomes if j),
        },
    }
