"""Load courses: every shared/curated/*.yaml (+ scraper/exports/courses.jsonl if present).

Merge rule (CONTRACT §3), highest precedence first:
  curated/admin_overrides.yaml (published admin edits)  >  curated/courses.yaml  >  other curated/*.yaml (A-Z, e.g. courses_web.yaml)  >  scraped courses.jsonl
A record is dropped when a higher-precedence record has the same `id` or the same
normalised `url`. Rows already in the DB that are superseded this way, or that vanished
from the file they came from (`origin`), are deactivated (never deleted: progress rows
may reference them).

Cost detail (cost_type, cost_estimate, monthly_inr, ... CONTRACT §3) is kept for paid courses only;
bad values are dropped with a warning (cost_detail.parse_lenient).

`is_complete` (= recommendable) is computed here: non-null cost_inr, total_hours,
languages, device and at least one known skill.

`skill_depth` ({skill_id: basic|intermediate|advanced}, optional) is kept for skills the course teaches;
other entries and unknown depths are dropped with a warning. Missing depths are inferred by the recommender.

Admin edits stored in `course_overrides` are re-applied at the end of every load (loader/overrides.py).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import curated_files
from ..cost_detail import parse_lenient as parse_cost_detail
from ..models import Course, CourseField, CoursePrerequisite, CourseSkill, Field, Skill
from .overrides import apply_course_overrides
from .common import (
    LoadReport,
    RowError,
    bilingual,
    file_sha256,
    normalize_url,
    opt_date,
    opt_datetime,
    opt_float,
    opt_int,
    record_load,
    replace_children,
    str_list,
    upsert,
    url_hash,
)

LANGS = {"en", "hi"}
DEVICES = {"phone", "computer"}
RECOGNITION = {"government", "industry", "university", "completion"}
MODES = {"online", "in_person", "blended"}
DEPTHS = ("basic", "intermediate", "advanced")
COURSE_ID_MAX = 191


@dataclass
class ParsedCourse:
    row: dict[str, Any]
    skills: list[str]
    prerequisites: list[str]
    fields: list[str]
    free_alternative_id: str | None
    has_why_paid: bool
    where: str = ""
    extra_warnings: list[str] = field(default_factory=list)


def parse_course(raw: Any, default_source: str) -> ParsedCourse:
    """Validate one course record (curated or scraped) into a DB row. Raises RowError."""
    if not isinstance(raw, dict):
        raise RowError("not a mapping")
    cid = raw.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise RowError("missing id")
    cid = cid.strip()
    if len(cid) > COURSE_ID_MAX:
        raise RowError(f"id longer than {COURSE_ID_MAX} chars")
    url = raw.get("url")
    if not isinstance(url, str) or not url.strip().lower().startswith(("http://", "https://")):
        raise RowError(f"missing or non-http url {url!r}")
    t_en, t_hi = bilingual(raw.get("title"), "title")
    provider = str(raw.get("provider") or "").strip()
    if not provider:
        raise RowError("missing provider")
    warnings: list[str] = []

    languages = str_list(raw.get("languages"), "languages") if raw.get("languages") is not None else None
    if languages is not None:
        bad = [l for l in languages if l not in LANGS]
        if bad:
            warnings.append(f"unknown languages {bad} dropped")
        languages = sorted({l for l in languages if l in LANGS}, key=["hi", "en"].index) or None
    device = raw.get("device")
    if device is not None and device not in DEVICES:
        warnings.append(f"unknown device {device!r} -> null")
        device = None
    sched = opt_float(raw.get("schedule_hours_per_week"), "schedule_hours_per_week")
    if sched is not None and not 0 < sched <= 60:
        raise RowError(f"schedule_hours_per_week must be in (0, 60], got {sched}")
    mode = raw.get("mode")
    if mode is not None and mode not in MODES:
        warnings.append(f"unknown mode {mode!r} -> null (treated as online)")
        mode = None
    recognition = raw.get("recognition")
    if recognition is not None and recognition not in RECOGNITION:
        warnings.append(f"unknown recognition {recognition!r} -> null")
        recognition = None
    level = raw.get("level") or 1
    try:
        level = min(3, max(1, int(level)))
    except (TypeError, ValueError):
        level = 1
    cn_en, cn_hi = bilingual(raw.get("cost_note"), "cost_note", required=False)
    cr_en, cr_hi = bilingual(raw.get("credential"), "credential", required=False)
    wp_en, wp_hi = bilingual(raw.get("why_paid"), "why_paid", required=False)
    # link_kind: course (default; url opens the course) | portal (url is a site; link_hint says what to do there)
    link_kind = raw.get("link_kind") or "course"
    if link_kind not in ("course", "portal"):
        warnings.append(f"unknown link_kind {link_kind!r} -> course")
        link_kind = "course"
    lh_en, lh_hi = bilingual(raw.get("link_hint"), "link_hint", required=False)
    total_hours = opt_float(raw.get("total_hours"), "total_hours")
    if total_hours == 0:
        total_hours = None
    conf = raw.get("skills_confidence")
    if isinstance(conf, dict):  # tagger may emit per-skill confidences
        conf = max(conf.values()) if conf else None
    fa = raw.get("free_alternative_id")
    fa = fa.strip() if isinstance(fa, str) and fa.strip() else None
    cost_inr = opt_int(raw.get("cost_inr"), "cost_inr")
    cost_detail, cost_warnings = parse_cost_detail(raw, cost_inr)
    warnings += cost_warnings
    skill_depth: dict[str, str] = {}
    sd = raw.get("skill_depth")
    if isinstance(sd, dict):
        for k, v in sd.items():
            if isinstance(k, str) and v in DEPTHS:
                skill_depth[k] = v
            else:
                warnings.append(f"skill_depth {k!r}: {v!r} dropped (must be basic|intermediate|advanced)")
    elif sd is not None:
        warnings.append("skill_depth must be a mapping {skill_id: depth}; ignored")

    row = dict(
        id=cid,
        title_en=t_en[:512], title_hi=t_hi[:512],
        provider=provider[:255],
        url=url.strip(),
        url_normalized=normalize_url(url),
        url_hash=url_hash(url),
        cost_inr=cost_inr,
        cost_note_en=cn_en, cost_note_hi=cn_hi,
        **cost_detail,
        total_hours=total_hours,
        languages=languages,
        device=device,
        mode=mode,
        schedule_hours_per_week=sched,
        credential_en=cr_en, credential_hi=cr_hi,
        recognition=recognition,
        free_alternative_id=None,  # set after reference validation
        why_paid_en=wp_en, why_paid_hi=wp_hi,
        link_kind=link_kind if link_kind != "course" else None,
        link_hint_en=lh_en, link_hint_hi=lh_hi,
        level=level,
        skill_depth=skill_depth or None,
        description=(str(raw["description"]) if raw.get("description") else None),
        skills_confidence=opt_float(conf, "skills_confidence") if not isinstance(conf, (list, dict)) else None,
        source=str(raw.get("source") or default_source)[:64],
        source_url=(str(raw["source_url"]) if raw.get("source_url") else None),
        verified=bool(raw.get("verified", False)),
        verified_at=opt_date(raw.get("verified_at"), "verified_at"),
        fetched_at=opt_datetime(raw.get("fetched_at")),
        raw_hash=(str(raw["raw_hash"])[:64] if raw.get("raw_hash") else None),
        notes=(str(raw["notes"]) if raw.get("notes") else None),
        is_complete=False,
        active=True,
    )
    return ParsedCourse(
        row=row,
        skills=str_list(raw.get("skills"), "skills"),
        prerequisites=str_list(raw.get("prerequisites"), "prerequisites"),
        fields=str_list(raw.get("fields"), "fields"),
        free_alternative_id=fa,
        has_why_paid=wp_en is not None,
        extra_warnings=warnings,
    )


def _read_curated(path: Path, report: LoadReport) -> list[Any]:
    report.sha256 = file_sha256(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        report.warn(f"cannot parse YAML: {e}")
        return []
    items = data.get("courses") if isinstance(data, dict) else data
    return items if isinstance(items, list) else []


def _read_jsonl(path: Path, report: LoadReport) -> list[Any]:
    report.sha256 = file_sha256(path)
    out: list[Any] = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                out.append(_BadLine(n, str(e)))
    return out


@dataclass
class _BadLine:
    line: int
    error: str


def load_courses(session: Session, curated: Path | Sequence[Path], scraped_path: Path | None) -> list[LoadReport]:
    """`curated` is a directory (all *.yaml, courses.yaml first) or an ordered list of files."""
    files = curated_files(curated) if isinstance(curated, Path) else list(curated)
    sources: list[tuple[str, LoadReport, list[Any] | None, str]] = []  # (origin, report, raw items, default source)
    for f in files:
        rep = LoadReport("courses_curated", str(f))
        items = _read_curated(f, rep) if f.exists() else None
        rep.missing = items is None
        sources.append((f"curated:{f.name}", rep, items, "curated"))
    scr_rep = LoadReport("courses_scraped", str(scraped_path) if scraped_path else "-")
    scraped_raw = _read_jsonl(scraped_path, scr_rep) if scraped_path and scraped_path.exists() else None
    scr_rep.missing = scraped_raw is None
    scraped_origin = f"scraped:{scraped_path.name if scraped_path else 'courses.jsonl'}"
    sources.append((scraped_origin, scr_rep, scraped_raw, "scraped"))
    if isinstance(curated, Path) and not files:
        sources.insert(0, (f"curated:{curated.name}", LoadReport("courses_curated", str(curated), missing=True), None, "curated"))
    reports = [rep for _, rep, _, _ in sources]
    if all(items is None for _, _, items, _ in sources):
        return reports

    # ---- parse + merge in precedence order
    taken_ids: set[str] = set()
    taken_hashes: set[str] = set()
    final: list[tuple[ParsedCourse, LoadReport, str]] = []
    kept_by_origin: dict[str, set[str]] = {}
    for origin, rep, items, default_source in sources:
        if items is None:
            continue
        label = "scraped" if origin.startswith("scraped:") else origin.split(":", 1)[1]
        parsed = _parse_all(items, rep, default_source, label)
        overridden = 0
        kept: set[str] = set()
        for pc in parsed:
            pc.row["origin"] = origin
            if pc.row["id"] in taken_ids or pc.row["url_hash"] in taken_hashes:
                overridden += 1
                continue
            final.append((pc, rep, origin))
            kept.add(pc.row["id"])
        # add this file's keys only after the file is done: duplicates *within* a file are
        # handled by _parse_all (id) and allowed by URL (two courses may share a landing page)
        for pc, _, o in final:
            if o == origin:
                taken_ids.add(pc.row["id"])
                taken_hashes.add(pc.row["url_hash"])
        kept_by_origin[origin] = kept
        rep.details["overridden_by_higher_precedence"] = overridden

    known_skills = set(session.scalars(select(Skill.id).where(Skill.active.is_(True))))
    known_fields = set(session.scalars(select(Field.id)))
    if not known_skills:
        reports[0].warn("no skills in the database - load taxonomy first; every course will be incomplete")

    # ---- upsert course rows (links need the rows to exist first because of FKs)
    rows = []
    for pc, rep, _ in final:
        pc.skills = _keep_known(pc.skills, known_skills, rep, pc.where, "skill")
        pc.fields = _keep_known(pc.fields, known_fields, rep, pc.where, "field")
        r = pc.row
        if r["skill_depth"]:
            extra = [k for k in r["skill_depth"] if k not in pc.skills]
            if extra:
                rep.warn(f"{pc.where}: skill_depth for skills the course doesn't teach {extra} dropped")
            r["skill_depth"] = {k: v for k, v in r["skill_depth"].items() if k in pc.skills} or None
        r["is_complete"] = bool(
            r["cost_inr"] is not None and r["total_hours"] is not None and r["languages"] and r["device"] and pc.skills
        )
        rows.append(r)
    upsert(session, Course, rows)
    session.flush()

    # ---- references between courses
    known_courses = set(session.scalars(select(Course.id)))
    skill_links, prereq_links, field_links = [], [], []
    fa_updates: list[tuple[str, str | None]] = []
    for pc, rep, _ in final:
        cid = pc.row["id"]
        skill_links += [dict(course_id=cid, skill_id=s) for s in pc.skills]
        field_links += [dict(course_id=cid, field_id=f_) for f_ in pc.fields]
        for p in dict.fromkeys(pc.prerequisites):
            if p == cid or p not in known_courses:
                rep.warn(f"{pc.where}: unknown prerequisite course {p!r} dropped")
                continue
            prereq_links.append(dict(course_id=cid, prerequisite_id=p))
        fa = pc.free_alternative_id
        if fa and fa not in known_courses:
            rep.warn(f"{pc.where}: unknown free_alternative_id {fa!r} dropped")
            fa = None
        if (pc.row["cost_inr"] or 0) > 0 and fa and not pc.has_why_paid:
            rep.warn(f"{pc.where}: paid course with free_alternative_id but no why_paid (a generic reason will be shown)")
        fa_updates.append((cid, fa))
    ids = [pc.row["id"] for pc, _, _ in final]
    replace_children(session, CourseSkill, "course_id", ids, skill_links)
    replace_children(session, CourseField, "course_id", ids, field_links)
    replace_children(session, CoursePrerequisite, "course_id", ids, prereq_links)
    for cid, fa in fa_updates:
        session.execute(update(Course).where(Course.id == cid).values(free_alternative_id=fa))

    # ---- activity flags
    for origin, kept in kept_by_origin.items():  # vanished from the file they came from
        session.execute(update(Course).where(Course.origin == origin, Course.id.not_in(kept or {""})).values(active=False))
    if isinstance(curated, Path) and curated.is_dir():  # a whole curated file was removed
        present = [o for o, _, items, _ in sources if o.startswith("curated:") and items is not None]
        session.execute(
            update(Course).where(Course.origin.like("curated:%"), Course.origin.not_in(present or [""])).values(active=False)
        )
    final_hashes = {pc.row["url_hash"] for pc, _, _ in final}
    for chunk in _chunked(sorted(final_hashes), 300):  # superseded by a higher-precedence record's URL
        session.execute(update(Course).where(Course.url_hash.in_(chunk), Course.id.not_in(ids)).values(active=False))

    for origin, rep, items, _ in sources:
        if items is None:
            continue
        group = [pc for pc, _, o in final if o == origin]
        rep.rows_loaded = len(group)
        rep.details["complete"] = sum(1 for pc in group if pc.row["is_complete"])
        record_load(session, rep)

    # admin edits (course_overrides) win over every file: re-apply them after the load
    session.flush()
    ov_rep = apply_course_overrides(session)
    if ov_rep is not None:
        reports.append(ov_rep)
    return reports


def _parse_all(items: list[Any], rep: LoadReport, source: str, label: str) -> list[ParsedCourse]:
    out: list[ParsedCourse] = []
    ids: set[str] = set()
    for i, raw in enumerate(items):
        rep.rows_read += 1
        if isinstance(raw, _BadLine):
            rep.skip(f"line {raw.line}", f"invalid JSON ({raw.error})")
            continue
        where = f"{label}[{i}]" + (f" {raw.get('id')}" if isinstance(raw, dict) and raw.get("id") else "")
        try:
            pc = parse_course(raw, source)
        except (RowError, ValueError, TypeError) as e:
            rep.skip(where, str(e))
            continue
        if pc.row["id"] in ids:
            rep.skip(where, "duplicate id in the same file")
            continue
        ids.add(pc.row["id"])
        pc.where = where
        for w in pc.extra_warnings:
            rep.warn(f"{where}: {w}")
        out.append(pc)
    return out


def _keep_known(values: list[str], known: set[str], rep: LoadReport, where: str, what: str) -> list[str]:
    out: list[str] = []
    for v in values:
        if v in known:
            if v not in out:
                out.append(v)
        else:
            rep.warn(f"{where}: unknown {what} {v!r} dropped")
    return out


def _chunked(seq: list[str], n: int):
    for i in range(0, len(seq), n):
        yield seq[i : i + n]
