"""Course records for the admin UI: listing, validation of edits (same rules as shared/validate.py and
shared/CONTRACT.md §3), applying/storing overrides, and the YAML export for shared/curated/."""
from __future__ import annotations

from pathlib import Path

import datetime as dt
import re
from collections import defaultdict
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..cost_detail import COST_TYPES, BOOL_FIELDS as COST_BOOL_FIELDS, COST_FIELDS, INT_FIELDS as COST_INT_FIELDS, coerce as coerce_cost, rule_problems as cost_rule_problems
from ..loader.overrides import EDITABLE_FIELDS, LINK_FIELDS, apply_fields, links
from ..models import Course, CourseField, CourseOverride, CoursePrerequisite, CourseSkill, Field, Skill

LANGS = ("hi", "en")
DEVICES = ("phone", "computer")
MODES = ("online", "in_person", "blended")
RECOGNITION = ("government", "industry", "university", "completion")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
URL_RE = re.compile(r"^https?://\S+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED_FOR_RECOMMENDING = ("cost_inr", "total_hours", "languages", "device", "skills")
BILINGUAL = ("title", "cost_note", "credential", "why_paid")

# Edits that are checked together: touching one field re-checks the whole group.
GROUPS: list[set[str]] = [
    {"title_en", "title_hi"},
    {"cost_note_en", "cost_note_hi"},
    {"credential_en", "credential_hi"},
    {"why_paid_en", "why_paid_hi", "cost_inr", "free_alternative_id"},
    {"verified", "verified_at", "notes"},
    {"mode", "schedule_hours_per_week"},
    {"cost_inr", *COST_FIELDS},
]


def _iso(v: Any) -> Any:
    return v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v


def record(session: Session, c: Course, link_map: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """Every stored column + link lists, JSON-ready (dates as ISO strings)."""
    out = {col.name: _iso(getattr(c, col.name)) for col in Course.__table__.columns}
    out.update(link_map if link_map is not None else links(session, c.id))
    return out


def missing_fields(rec: dict[str, Any], known_skills: set[str] | None = None) -> list[str]:
    out = [k for k in ("cost_inr", "total_hours", "device") if rec.get(k) is None]
    if not rec.get("languages"):
        out.insert(2, "languages")
    skills = rec.get("skills") or []
    if not (skills if known_skills is None else [s for s in skills if s in known_skills]):
        out.append("skills")
    return out


def all_links(session: Session) -> dict[str, dict[str, list[str]]]:
    out: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"skills": [], "fields": [], "prerequisites": []})
    for cid, sid in session.execute(select(CourseSkill.course_id, CourseSkill.skill_id).order_by(CourseSkill.course_id, CourseSkill.skill_id)):
        out[cid]["skills"].append(sid)
    for cid, fid in session.execute(select(CourseField.course_id, CourseField.field_id).order_by(CourseField.course_id, CourseField.field_id)):
        out[cid]["fields"].append(fid)
    for cid, pid in session.execute(select(CoursePrerequisite.course_id, CoursePrerequisite.prerequisite_id)):
        out[cid]["prerequisites"].append(pid)
    return out


def list_courses(
    session: Session, q: str = "", provider: str = "", field: str = "", status: str = "", mode: str = "",
    page: int = 1, page_size: int = 25,
) -> dict[str, Any]:
    lk = all_links(session)
    overridden = set(session.scalars(select(CourseOverride.course_id)))
    ql = q.strip().lower()
    rows = []
    for c in session.scalars(select(Course).order_by(Course.id)):
        l = lk[c.id]
        if ql and not any(ql in (x or "").lower() for x in (c.id, c.title_en, c.title_hi, c.provider)):
            continue
        if provider and c.provider != provider:
            continue
        if field and field not in l["fields"]:
            continue
        if mode and (c.mode or "online") != mode:
            continue
        if status == "incomplete" and c.is_complete:
            continue
        if status == "unverified" and c.verified:
            continue
        if status == "paid" and not (c.cost_inr or 0) > 0:
            continue
        if status == "free" and c.cost_inr != 0:
            continue
        if status == "hindi" and "hi" not in (c.languages or []):
            continue
        if status == "inactive" and c.active:
            continue
        if status == "overridden" and c.id not in overridden:
            continue
        rows.append((c, l))
    total = len(rows)
    page_size = max(1, min(page_size, 200))
    pages = max(1, -(-total // page_size))
    page = max(1, min(page, pages))
    items = []
    for c, l in rows[(page - 1) * page_size : page * page_size]:
        rec = {"skills": l["skills"], "cost_inr": c.cost_inr, "total_hours": c.total_hours, "languages": c.languages, "device": c.device}
        items.append({
            "id": c.id, "title_en": c.title_en, "title_hi": c.title_hi, "provider": c.provider, "url": c.url,
            "cost_inr": c.cost_inr, "cost_type": c.cost_type, "cost_estimate": c.cost_estimate, "total_hours": c.total_hours, "languages": c.languages, "device": c.device,
            "mode": c.mode or "online", "recognition": c.recognition, "level": c.level, "verified": c.verified,
            "active": c.active, "fields": l["fields"], "skills": l["skills"], "missing": missing_fields(rec),
            "recommendable": bool(c.active and c.is_complete), "source_file": c.origin, "has_override": c.id in overridden,
        })
    providers = sorted({p for p in session.scalars(select(Course.provider).distinct()) if p})
    return {"total": total, "page": page, "page_size": page_size, "pages": pages, "items": items, "providers": providers}


# ------------------------------------------------------------------ validation


class PatchError(Exception):
    def __init__(self, errors: dict[str, list[str]]):
        super().__init__("invalid course edit")
        self.errors = errors


def _text(v: Any, k: str, errs: dict[str, list[str]]) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str):
        errs[k].append("must be text")
        return None
    v = v.strip()
    return v or None


def _num(v: Any, k: str, errs: dict[str, list[str]], integer: bool = False) -> int | float | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errs[k].append("must be a number")
        return None
    if integer:
        if float(v) != int(v):
            errs[k].append("must be a whole number")
            return None
        return int(v)
    return float(v)


def _ids(v: Any, k: str, errs: dict[str, list[str]]) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        errs[k].append("must be a list of ids")
        return []
    return list(dict.fromkeys(x.strip() for x in v if x.strip()))


def normalize_patch(patch: dict[str, Any]) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """Type-check + normalise the raw PATCH body. Unknown keys are errors."""
    errs: dict[str, list[str]] = defaultdict(list)
    out: dict[str, Any] = {}
    for k, v in patch.items():
        if k not in EDITABLE_FIELDS:
            errs[k].append("not an editable field")
            continue
        if k in ("cost_inr", "level", *COST_INT_FIELDS):
            out[k] = _num(v, k, errs, integer=True)
        elif k in COST_BOOL_FIELDS:  # true / false / empty (= not known)
            if v is not None and not isinstance(v, bool):
                errs[k].append("must be true, false or empty")
            out[k] = v if isinstance(v, bool) else None
        elif k == "months":
            if v is None or v == []:
                out[k] = None
            elif not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in v)):
                errs[k].append("must be [min, max] whole months")
            else:
                out[k] = [int(v[0]), int(v[1])]
        elif k in ("total_hours", "schedule_hours_per_week"):
            out[k] = _num(v, k, errs)
        elif k in ("verified", "active"):
            if not isinstance(v, bool):
                errs[k].append("must be true or false")
            out[k] = bool(v)
        elif k == "languages":
            if v is None:
                out[k] = None
            elif not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                errs[k].append("must be a list of language codes")
            else:
                out[k] = sorted(set(v), key=lambda x: LANGS.index(x) if x in LANGS else 99)
        elif k in LINK_FIELDS:
            out[k] = _ids(v, k, errs)
        elif k == "verified_at":
            t = _text(v, k, errs)
            if t is not None:
                try:
                    if not DATE_RE.match(t):
                        raise ValueError
                    dt.date.fromisoformat(t)
                except ValueError:
                    errs[k].append("must be a date YYYY-MM-DD")
            out[k] = t
        else:  # plain text, enums, ids
            out[k] = _text(v, k, errs)
    return out, {k: v for k, v in errs.items() if v}


def validate_final(session: Session, cid: str, rec: dict[str, Any]) -> tuple[dict[str, list[str]], list[str]]:
    """Rules of shared/validate.py / CONTRACT §3 on the final record. Returns (errors by field, warnings)."""
    errs: dict[str, list[str]] = defaultdict(list)
    warns: list[str] = []
    if not rec.get("title_en"):
        errs["title_en"].append("title (English) is required")
    if not rec.get("title_hi"):
        errs["title_hi"].append("title (Hindi) is required (it may repeat the English title)")
    if not isinstance(rec.get("url"), str) or not URL_RE.match(rec["url"] or ""):
        errs["url"].append("must be an http(s) URL")
    for base in ("cost_note", "credential", "why_paid"):
        en, hi = rec.get(f"{base}_en"), rec.get(f"{base}_hi")
        if en and not hi:
            errs[f"{base}_hi"].append("Hindi text is required when English is set")
        if hi and not en:
            errs[f"{base}_en"].append("English text is required when Hindi is set")
        if hi and not DEVANAGARI.search(hi):
            errs[f"{base}_hi"].append("Hindi text must be in Devanagari")
    if not rec.get("credential_en") and not rec.get("credential_hi"):
        errs["credential_en"].append("credential is required (CONTRACT §3)")
    cost = rec.get("cost_inr")
    if cost is not None and cost < 0:
        errs["cost_inr"].append("must be 0 or more (0 = free, empty = unknown)")
    cost_values, cost_errs = coerce_cost(rec)
    for k, msg in {**cost_errs, **cost_rule_problems(cost, cost_values)}.items():
        errs[k].append(msg)
    if cost and cost > 0 and (rec.get("cost_type") is None or rec.get("cost_estimate") is None):
        warns.append("paid course: set cost_type and cost_estimate so learners see how the total is made up")
    hrs = rec.get("total_hours")
    if hrs is not None and hrs <= 0:
        errs["total_hours"].append("must be more than 0 (empty = unknown)")
    langs = rec.get("languages")
    if langs is not None and (not langs or any(x not in LANGS for x in langs)):
        errs["languages"].append("must be one or both of hi, en (or empty = unknown)")
    for k, allowed in (("device", DEVICES), ("mode", MODES), ("recognition", RECOGNITION)):
        if rec.get(k) is not None and rec[k] not in allowed:
            errs[k].append(f"must be one of {', '.join(allowed)} (or empty)")
    shw = rec.get("schedule_hours_per_week")
    if shw is not None:
        if not 0 < shw <= 60:
            errs["schedule_hours_per_week"].append("must be more than 0 and at most 60")
        elif rec.get("mode") not in ("in_person", "blended"):
            warns.append("schedule_hours_per_week only matters for in_person / blended courses")
    if rec.get("level") not in (1, 2, 3):
        errs["level"].append("must be 1, 2 or 3")
    known_skills = set(session.scalars(select(Skill.id).where(Skill.active.is_(True))))
    bad = [s for s in rec.get("skills") or [] if s not in known_skills]
    if bad:
        errs["skills"].append(f"unknown skill ids: {', '.join(bad)}")
    elif not rec.get("skills"):
        warns.append("teaches no skills: the course will not be recommended")
    known_fields = set(session.scalars(select(Field.id)))
    bad = [f for f in rec.get("fields") or [] if f not in known_fields]
    if bad:
        errs["fields"].append(f"unknown field ids: {', '.join(bad)}")
    if not rec.get("fields"):
        errs["fields"].append("needs at least one field")
    prereq = rec.get("prerequisites") or []
    if cid in prereq:
        errs["prerequisites"].append("a course cannot be its own prerequisite")
    known_courses = set(session.scalars(select(Course.id).where(Course.id.in_(prereq or [""]))))
    bad = [p for p in prereq if p not in known_courses and p != cid]
    if bad:
        errs["prerequisites"].append(f"unknown course ids: {', '.join(bad)}")
    elif prereq and _creates_cycle(session, cid, prereq):
        errs["prerequisites"].append("these prerequisites would create a cycle")
    alt_id = rec.get("free_alternative_id")
    if alt_id is not None:
        alt = session.get(Course, alt_id)
        if alt_id == cid:
            errs["free_alternative_id"].append("cannot point to itself")
        elif alt is None:
            errs["free_alternative_id"].append(f"unknown course id {alt_id!r}")
        elif alt.cost_inr != 0:
            warns.append(f"free alternative {alt_id} is not free (cost_inr={alt.cost_inr})")
        if cost and cost > 0 and not (rec.get("why_paid_en") or rec.get("why_paid_hi")):
            errs["why_paid_en"].append("a paid course with a free alternative needs why_paid")
    if cost and cost > 0 and alt_id is None and not rec.get("why_paid_en"):
        warns.append("paid course without free alternative or why_paid")
    va = rec.get("verified_at")
    if rec.get("verified"):
        if not isinstance(va, str) or not DATE_RE.match(va):
            errs["verified_at"].append("verified courses need verified_at YYYY-MM-DD")
    elif not (rec.get("notes") or "").strip():
        errs["notes"].append("an unverified course must say in notes what needs checking")
    miss = missing_fields(rec, known_skills)
    if miss:
        warns.append(f"not recommendable until set: {', '.join(miss)}")
    return {k: v for k, v in errs.items() if v}, warns


def _creates_cycle(session: Session, cid: str, prereq: list[str]) -> bool:
    graph: dict[str, set[str]] = defaultdict(set)
    for c, p in session.execute(select(CoursePrerequisite.course_id, CoursePrerequisite.prerequisite_id)):
        graph[c].add(p)
    graph[cid] = set(prereq)
    seen: set[str] = set()
    stack = list(prereq)
    while stack:  # can we get back to cid by following prerequisites?
        n = stack.pop()
        if n == cid:
            return True
        if n in seen:
            continue
        seen.add(n)
        stack.extend(graph.get(n, ()))
    return False


def _expand(touched: set[str]) -> set[str]:
    out = set(touched)
    for g in GROUPS:
        if g & touched:
            out |= g
    return out


def edit_course(session: Session, course: Course, patch: dict[str, Any], username: str | None) -> dict[str, Any]:
    """Validate + apply + store an admin edit. Raises PatchError (-> 422) with field errors.
    Returns {"before", "after", "changed", "warnings"}; the caller writes the audit row."""
    values, errs = normalize_patch(patch)
    if errs:
        raise PatchError(errs)
    before = record(session, course)
    if "cost_inr" in values and not (values["cost_inr"] or 0) > 0:
        # free / unknown cost: the cost breakdown no longer applies, clear it unless the edit sets it explicitly
        for k in COST_FIELDS:
            if k not in values and before.get(k) is not None:
                values[k] = None
    final = {**before, **values}
    rule_errs, warns = validate_final(session, course.id, final)
    relevant = _expand(set(values))
    rule_errs = {k: v for k, v in rule_errs.items() if k in relevant}
    if rule_errs:
        raise PatchError(rule_errs)
    changed = {k: v for k, v in values.items() if before.get(k) != v}
    if changed:
        warns += apply_fields(session, course, changed)
        ov = session.get(CourseOverride, course.id)
        if ov is None:
            session.add(CourseOverride(course_id=course.id, fields=dict(changed), updated_by=username, updated_at=_now()))
        else:
            ov.fields = {**(ov.fields or {}), **changed}  # new dict: JSON columns need reassignment to be dirty
            ov.updated_by = username
            ov.updated_at = _now()
        session.flush()
    after = record(session, course)
    return {"before": {k: before.get(k) for k in changed}, "after": {k: after.get(k) for k in changed}, "changed": sorted(changed), "warnings": warns}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


# ------------------------------------------------------------------ export


def _bi(en: str | None, hi: str | None) -> dict[str, str] | None:
    if not en and not hi:
        return None
    return {"en": en or hi or "", "hi": hi or en or ""}


def _number(v: Any) -> Any:
    return int(v) if isinstance(v, float) and v.is_integer() else v


def contract_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Final course record in CONTRACT §3 shape (snake_case keys, bilingual {en, hi} maps)."""
    out: dict[str, Any] = {
        "id": rec["id"],
        "title": _bi(rec.get("title_en"), rec.get("title_hi")),
        "provider": rec.get("provider"),
        "url": rec.get("url"),
        "cost_inr": rec.get("cost_inr"),
    }
    cn = _bi(rec.get("cost_note_en"), rec.get("cost_note_hi"))
    if cn:
        out["cost_note"] = cn
    for k in COST_FIELDS:  # CONTRACT §3 cost detail (paid courses only)
        if rec.get(k) is not None:
            out[k] = list(rec[k]) if k == "months" else rec[k]
    out.update({
        "total_hours": _number(rec.get("total_hours")),
        "languages": rec.get("languages"),
        "device": rec.get("device"),
        "mode": rec.get("mode") or "online",
    })
    if rec.get("schedule_hours_per_week") is not None:
        out["schedule_hours_per_week"] = _number(rec["schedule_hours_per_week"])
    out.update({
        "credential": _bi(rec.get("credential_en"), rec.get("credential_hi")),
        "recognition": rec.get("recognition"),
        "prerequisites": list(rec.get("prerequisites") or []),
        "skills": list(rec.get("skills") or []),
        "fields": list(rec.get("fields") or []),
        "free_alternative_id": rec.get("free_alternative_id"),
        "why_paid": _bi(rec.get("why_paid_en"), rec.get("why_paid_hi")),
        "level": rec.get("level") or 1,
        **({"skill_depth": dict(rec["skill_depth"])} if rec.get("skill_depth") else {}),
        "source": rec.get("source") or "curated",
        "source_url": rec.get("source_url") or rec.get("url"),
        "verified": bool(rec.get("verified")),
        "verified_at": rec.get("verified_at"),
        "notes": rec.get("notes") or "",
    })
    return out


def export_overrides_yaml(session: Session) -> tuple[str, int]:
    overrides = list(session.scalars(select(CourseOverride).order_by(CourseOverride.course_id)))
    recs, lines = [], []
    for ov in overrides:
        c = session.get(Course, ov.course_id)
        if c is None:
            lines.append(f"#   {ov.course_id}: override kept, but the course is not in the database (not exported)")
            continue
        recs.append(contract_record(record(session, c)))
        lines.append(f"#   {c.id}: from {c.origin}; edited {', '.join(sorted(ov.fields or {}))}")
    head = [
        "# CourseDigi admin export: final records of every course edited in the admin area.",
        f"# Generated {_now().replace(microsecond=0).isoformat()}Z. Format: shared/CONTRACT.md section 3.",
        "# Saved as shared/curated/admin_overrides.yaml this file wins over every other course file",
        "# (same id or URL), so committing + pushing it publishes the edits to the live site.",
        "# Edits also stay in the local database (course_overrides) and are re-applied on every load.",
        *lines,
    ]
    body = yaml.safe_dump({"version": 1, "courses": recs}, allow_unicode=True, sort_keys=False, width=120)
    return "\n".join(head) + "\n" + body, len(recs)


def publish_overrides(session: Session, curated_dir: Path) -> tuple[Path, int]:
    """Write the admin edits to shared/curated/admin_overrides.yaml (what gets committed + deployed)."""
    from ..config import ADMIN_OVERRIDES_FILE

    text, n = export_overrides_yaml(session)
    target = curated_dir / ADMIN_OVERRIDES_FILE
    target.write_text(text, encoding="utf-8")
    return target, n
