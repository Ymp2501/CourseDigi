"""Load courses: shared/curated/courses.yaml (+ scraper/exports/courses.jsonl if present).

Merge rule (CONTRACT §3): a curated record overrides a scraped record with the same `id`
or the same normalised `url`. Superseded scraped rows already in the DB are deactivated.

`is_complete` (= recommendable) is computed here: non-null cost_inr, total_hours,
languages, device and at least one known skill.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import Course, CourseField, CoursePrerequisite, CourseSkill, Field, Skill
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
    total_hours = opt_float(raw.get("total_hours"), "total_hours")
    if total_hours == 0:
        total_hours = None
    conf = raw.get("skills_confidence")
    if isinstance(conf, dict):  # tagger may emit per-skill confidences
        conf = max(conf.values()) if conf else None
    fa = raw.get("free_alternative_id")
    fa = fa.strip() if isinstance(fa, str) and fa.strip() else None

    row = dict(
        id=cid,
        title_en=t_en[:512], title_hi=t_hi[:512],
        provider=provider[:255],
        url=url.strip(),
        url_normalized=normalize_url(url),
        url_hash=url_hash(url),
        cost_inr=opt_int(raw.get("cost_inr"), "cost_inr"),
        cost_note_en=cn_en, cost_note_hi=cn_hi,
        total_hours=total_hours,
        languages=languages,
        device=device,
        credential_en=cr_en, credential_hi=cr_hi,
        recognition=recognition,
        free_alternative_id=None,  # set after reference validation
        why_paid_en=wp_en, why_paid_hi=wp_hi,
        level=level,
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


def load_courses(session: Session, curated_path: Path, scraped_path: Path | None) -> list[LoadReport]:
    cur_rep = LoadReport("courses_curated", str(curated_path))
    scr_rep = LoadReport("courses_scraped", str(scraped_path) if scraped_path else "-")

    curated_raw = _read_curated(curated_path, cur_rep) if curated_path.exists() else None
    if curated_raw is None:
        cur_rep.missing = True
    scraped_raw = _read_jsonl(scraped_path, scr_rep) if scraped_path and scraped_path.exists() else None
    if scraped_raw is None:
        scr_rep.missing = True
    if curated_raw is None and scraped_raw is None:
        return [cur_rep, scr_rep]

    def parse_all(items: list[Any], rep: LoadReport, source: str, label: str) -> list[ParsedCourse]:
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

    curated = parse_all(curated_raw or [], cur_rep, "curated", "curated")
    for pc in curated:
        pc.row["source"] = "curated"  # curated file is authoritative for provenance
    scraped = parse_all(scraped_raw or [], scr_rep, "scraped", "scraped")

    # ---- merge: curated wins by id or normalised URL
    cur_ids = {pc.row["id"] for pc in curated}
    cur_hashes = {pc.row["url_hash"] for pc in curated}
    kept_scraped: list[ParsedCourse] = []
    superseded = 0
    for pc in scraped:
        if pc.row["source"] == "curated":
            pc.row["source"] = "scraped"
        if pc.row["id"] in cur_ids or pc.row["url_hash"] in cur_hashes:
            superseded += 1
            continue
        kept_scraped.append(pc)
    scr_rep.details["superseded_by_curated"] = superseded

    final = curated + kept_scraped
    known_skills = set(session.scalars(select(Skill.id).where(Skill.active.is_(True))))
    known_fields = set(session.scalars(select(Field.id)))
    if not known_skills:
        cur_rep.warn("no skills in the database - load taxonomy first; every course will be incomplete")

    # ---- upsert course rows (links need the rows to exist first because of FKs)
    rows = []
    for pc in final:
        rep = cur_rep if pc.row["source"] == "curated" else scr_rep
        skills = []
        for s in pc.skills:
            if s in known_skills:
                if s not in skills:
                    skills.append(s)
            else:
                rep.warn(f"{pc.where}: unknown skill {s!r} dropped")
        pc.skills = skills
        flds = []
        for f_ in pc.fields:
            if f_ in known_fields:
                if f_ not in flds:
                    flds.append(f_)
            else:
                rep.warn(f"{pc.where}: unknown field {f_!r} dropped")
        pc.fields = flds
        r = pc.row
        r["is_complete"] = bool(
            r["cost_inr"] is not None and r["total_hours"] is not None and r["languages"] and r["device"] and skills
        )
        rows.append(r)
    upsert(session, Course, rows)
    session.flush()

    # ---- references between courses
    known_courses = set(session.scalars(select(Course.id)))
    skill_links, prereq_links, field_links = [], [], []
    fa_updates: list[tuple[str, str | None]] = []
    for pc in final:
        rep = cur_rep if pc.row["source"] == "curated" else scr_rep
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
    ids = [pc.row["id"] for pc in final]
    replace_children(session, CourseSkill, "course_id", ids, skill_links)
    replace_children(session, CourseField, "course_id", ids, field_links)
    replace_children(session, CoursePrerequisite, "course_id", ids, prereq_links)
    for cid, fa in fa_updates:
        session.execute(update(Course).where(Course.id == cid).values(free_alternative_id=fa))

    # ---- activity flags
    if curated_raw is not None:
        session.execute(update(Course).where(Course.source == "curated", Course.id.not_in(cur_ids or {""})).values(active=False))
    if scraped_raw is not None:
        kept_ids = {pc.row["id"] for pc in kept_scraped}
        session.execute(update(Course).where(Course.source != "curated", Course.id.not_in(kept_ids or {""})).values(active=False))
    elif cur_hashes:  # no new export: still retire old scraped rows that a curated record now covers
        session.execute(
            update(Course).where(Course.source != "curated", Course.url_hash.in_(cur_hashes)).values(active=False)
        )

    for rep, group in ((cur_rep, curated), (scr_rep, kept_scraped)):
        if rep.missing:
            continue
        rep.rows_loaded = len(group)
        rep.details["complete"] = sum(1 for pc in group if pc.row["is_complete"])
        record_load(session, rep)
    return [cur_rep, scr_rep]
