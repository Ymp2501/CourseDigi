"""Load shared/taxonomy/skills.yaml and roles.yaml (CONTRACT §1, §2).

skills.yaml may also carry (all optional, "learn a skill" mode): top-level `skill_groups: [{id, title}]`,
and per skill `group: <skill_groups id>` and `can_do: [{en, hi}, ...]`. An unknown group is dropped
with a warning (the skill then shows under "other"); bad can_do items are dropped with a warning."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import Field, Role, RoleKeyword, RoleSkill, Skill, SkillGroup, SkillPrerequisite
from .common import LoadReport, RowError, bilingual, check_id, file_sha256, record_load, replace_children, str_list, upsert
from ..recommender.config import TRADES

CATEGORIES = {"foundation", "digital", "language", "domain", "soft", "trade"}
QUALIFICATIONS = {"other", "class12", "iti", "diploma", "graduate", "engineering", "postgraduate"}
SUBJECTS = {"commerce", "arts", "science", "computer", "education", "other"}
TEACHING_QUALS = {"bed", "deled", "ctet", "stet"}
ENGLISH = {"low", "medium", "high"}
DEVICES = {"phone", "shared_computer", "own_computer"}
INTERESTS = {"computers", "people", "numbers", "teaching", "field"}
SEARCH_PHRASE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .&+-]{1,39}$")  # same rule as shared/validate.py
# accepted_subjects must use the web app's Subject values. Common degree names are mapped
# onto them (lossy: the onboarding question only has these six options).
SUBJECT_SYNONYMS = {
    **dict.fromkeys(
        ["computer science", "computer applications", "information technology", "it", "bca", "mca", "bsc it",
         "b.sc it", "cs", "engineering", "btech", "b.tech", "be"], "computer"),
    **dict.fromkeys(
        ["biology", "life sciences", "pharmacy", "nursing", "zoology", "botany", "biotechnology", "microbiology",
         "physics", "chemistry", "mathematics", "maths", "bsc", "b.sc"], "science"),
    **dict.fromkeys(["bcom", "b.com", "accounting", "accountancy", "finance", "economics", "mba", "bba"], "commerce"),
    **dict.fromkeys(["ba", "b.a", "humanities", "hindi", "english", "history", "sociology", "arts"], "arts"),
    **dict.fromkeys(["bed", "b.ed", "d.el.ed", "deled", "teaching"], "education"),
}


def _read_yaml(path: Path, report: LoadReport) -> dict[str, Any] | None:
    if not path.exists():
        report.missing = True
        return None
    report.sha256 = file_sha256(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        report.warn(f"cannot parse YAML: {e}")
        return None
    if not isinstance(data, dict):
        report.warn("top level must be a mapping")
        return None
    report.details["version"] = data.get("version")
    return data


def load_skills(session: Session, path: Path) -> LoadReport:
    report = LoadReport("skills", str(path))
    data = _read_yaml(path, report)
    if data is None:
        return report
    groups = _load_skill_groups(session, data, report)
    items = data.get("skills") or []
    rows: list[dict[str, Any]] = []
    prereqs: dict[str, list[str]] = {}
    seen: set[str] = set()
    for i, raw in enumerate(items):
        report.rows_read += 1
        where = f"skills[{i}]"
        try:
            if not isinstance(raw, dict):
                raise RowError("not a mapping")
            sid = check_id(raw.get("id"))
            where = f"skill {sid}"
            if sid in seen:
                raise RowError("duplicate id")
            name_en, name_hi = bilingual(raw.get("name"), "name")
            label_en, label_hi = bilingual(raw.get("label"), "label", required=False)
            hint_en, hint_hi = bilingual(raw.get("hint"), "hint", required=False)
            category = str(raw.get("category") or "domain")
            if category not in CATEGORIES:
                report.warn(f"{where}: unknown category {category!r}")
            level = int(raw.get("level") or 1)
            if level not in (1, 2, 3):
                raise RowError(f"level must be 1..3, got {level}")
            kw = raw.get("keywords") or {}
            if not isinstance(kw, dict):
                raise RowError("keywords must be {en: [...], hi: [...]}")
            keywords = {lang: str_list(kw.get(lang), f"keywords.{lang}") for lang in ("en", "hi")}
            prereqs[sid] = [check_id(p, "prerequisite id") for p in str_list(raw.get("prerequisites"), "prerequisites")]
            group = raw.get("group")
            if group is not None and group not in groups:
                report.warn(f"{where}: unknown group {group!r} dropped (shown under 'other')")
                group = None
            can_do = _can_do(report, where, raw.get("can_do"))
        except (RowError, ValueError, TypeError) as e:
            report.skip(where, str(e))
            continue
        seen.add(sid)
        rows.append(
            dict(
                id=sid, name_en=name_en, name_hi=name_hi, label_en=label_en, label_hi=label_hi, hint_en=hint_en,
                hint_hi=hint_hi, category=category, level=level, onboarding=bool(raw.get("onboarding", False)),
                sort_order=i, keywords=keywords, active=True, group_id=group, can_do=can_do or None,
            )
        )
    upsert(session, Skill, rows)
    # Skills that disappeared from the file are deactivated, not deleted (FKs from demand/courses).
    if seen:
        session.execute(update(Skill).where(Skill.id.not_in(seen)).values(active=False))
    report.rows_loaded = len(rows)

    # Prerequisite edges: only to known skills, and never closing a cycle.
    known = set(session.scalars(select(Skill.id).where(Skill.active.is_(True))))
    graph: dict[str, list[str]] = {s: [] for s in seen}
    edges: list[dict[str, str]] = []
    for sid in sorted(prereqs):
        for p in prereqs[sid]:
            if p not in known:
                report.warn(f"skill {sid}: unknown prerequisite {p!r} dropped")
                continue
            if p == sid or _reaches(graph, p, sid):
                report.warn(f"skill {sid}: prerequisite {p!r} would form a cycle; dropped")
                continue
            graph.setdefault(sid, []).append(p)
            edges.append({"skill_id": sid, "prerequisite_id": p})
    replace_children(session, SkillPrerequisite, "skill_id", seen, edges)
    report.details["prerequisite_edges"] = len(edges)
    report.details["onboarding"] = sum(1 for r in rows if r["onboarding"])
    record_load(session, report)
    return report


def _load_skill_groups(session: Session, data: dict[str, Any], report: LoadReport) -> set[str]:
    """Upsert `skill_groups` (file order); groups no longer in the file are deactivated. Returns the ids."""
    raw_groups = data.get("skill_groups") or []
    if not isinstance(raw_groups, list):
        report.warn("skill_groups must be a list; ignored")
        raw_groups = []
    rows: list[dict[str, Any]] = []
    for i, raw in enumerate(raw_groups):
        try:
            if not isinstance(raw, dict):
                raise RowError("not a mapping")
            gid = check_id(raw.get("id"), "skill group id")
            en, hi = bilingual(raw.get("title"), "skill group title")
        except RowError as e:
            report.skip(f"skill_groups[{i}]", str(e))
            continue
        if any(r["id"] == gid for r in rows):
            report.skip(f"skill group {gid}", "duplicate id")
            continue
        rows.append(dict(id=gid, title_en=en, title_hi=hi, sort_order=i, active=True))
    upsert(session, SkillGroup, rows)
    ids = {r["id"] for r in rows}
    session.execute(update(SkillGroup).where(SkillGroup.id.not_in(ids or {""})).values(active=False))
    report.details["skill_groups"] = len(rows)
    return ids


def _can_do(report: LoadReport, where: str, value: Any) -> list[dict[str, str]]:
    if value is None:
        return []
    if not isinstance(value, list):
        report.warn(f"{where}: can_do must be a list of {{en, hi}}; ignored")
        return []
    out: list[dict[str, str]] = []
    for j, item in enumerate(value):
        try:
            en, hi = bilingual(item, f"can_do[{j}]")
        except RowError as e:
            report.warn(f"{where}: {e}; dropped")
            continue
        out.append({"en": en or "", "hi": hi or ""})
    return out


def _reaches(graph: dict[str, list[str]], start: str, target: str) -> bool:
    stack, seen = [start], set()
    while stack:
        n = stack.pop()
        if n == target:
            return True
        if n in seen:
            continue
        seen.add(n)
        stack.extend(graph.get(n, []))
    return False


def load_roles(session: Session, path: Path) -> LoadReport:
    report = LoadReport("roles", str(path))
    data = _read_yaml(path, report)
    if data is None:
        return report

    # ---- fields
    field_rows: list[dict[str, Any]] = []
    for i, raw in enumerate(data.get("fields") or []):
        try:
            fid = check_id((raw or {}).get("id"), "field id")
            en, hi = bilingual(raw.get("name"), "field name")
        except (RowError, AttributeError) as e:
            report.skip(f"fields[{i}]", str(e))
            continue
        if any(r["id"] == fid for r in field_rows):
            report.skip(f"field {fid}", "duplicate id")
            continue
        field_rows.append(dict(id=fid, name_en=en, name_hi=hi, sort_order=i, active=True))
    upsert(session, Field, field_rows)
    field_ids = {r["id"] for r in field_rows}
    if field_ids:
        session.execute(update(Field).where(Field.id.not_in(field_ids)).values(active=False))
    report.details["fields"] = len(field_rows)

    known_skills = set(session.scalars(select(Skill.id).where(Skill.active.is_(True))))
    known_fields = set(session.scalars(select(Field.id)))
    if not known_skills:
        report.warn("no skills in the database yet - load skills.yaml first; role skills will be dropped")

    role_rows: list[dict[str, Any]] = []
    skill_rows: list[dict[str, Any]] = []
    kw_rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, raw in enumerate(data.get("roles") or []):
        report.rows_read += 1
        where = f"roles[{i}]"
        try:
            if not isinstance(raw, dict):
                raise RowError("not a mapping")
            rid = check_id(raw.get("id"), "role id")
            where = f"role {rid}"
            if rid in seen:
                raise RowError("duplicate id")
            field_id = raw.get("field")
            if field_id not in known_fields:
                raise RowError(f"unknown field {field_id!r}")
            t_en, t_hi = bilingual(raw.get("title"), "title")
            s_en, s_hi = bilingual(raw.get("summary"), "summary", required=False)
            minq = str(raw.get("min_qualification") or "other")
            if minq not in QUALIFICATIONS:
                raise RowError(f"unknown min_qualification {minq!r}")
            eng = str(raw.get("english_min") or "low")
            if eng not in ENGLISH:
                raise RowError(f"unknown english_min {eng!r}")
            dev = str(raw.get("device_min") or "phone")
            if dev not in DEVICES:
                raise RowError(f"unknown device_min {dev!r}")
            raw_subjects = str_list(raw.get("accepted_subjects"), "accepted_subjects")
            subjects = _subjects(report, where, "accepted_subjects", raw_subjects)
            if raw_subjects and not subjects:
                report.warn(f"{where}: no usable accepted_subjects left - subject restriction DROPPED (fix roles.yaml)")
            preferred = _subjects(report, where, "preferred_subjects", str_list(raw.get("preferred_subjects"), "preferred_subjects"))
            trades = _known(report, where, "preferred_trades", str_list(raw.get("preferred_trades"), "preferred_trades"), TRADES)
            mth = raw.get("min_training_hours")
            if mth is not None and (isinstance(mth, bool) or not isinstance(mth, (int, float)) or mth < 0):
                raise RowError(f"min_training_hours must be a non-negative number, got {mth!r}")
            xth = raw.get("max_training_hours")
            if xth is not None and (isinstance(xth, bool) or not isinstance(xth, (int, float)) or xth <= 0):
                raise RowError(f"max_training_hours must be a positive number, got {xth!r}")
            if mth is not None and xth is not None and mth > xth:
                raise RowError(f"min_training_hours {mth} > max_training_hours {xth}")
            tq = _known(report, where, "requires_teaching_qual", str_list(raw.get("requires_teaching_qual"), "requires_teaching_qual"), TEACHING_QUALS)
            interests = _known(report, where, "interests", str_list(raw.get("interests"), "interests"), INTERESTS)
            required = _known(report, where, "required_skills", str_list(raw.get("required_skills"), "required_skills"), known_skills)
            nice = [s for s in _known(report, where, "nice_skills", str_list(raw.get("nice_skills"), "nice_skills"), known_skills) if s not in required]
            sal = raw.get("typical_salary_inr_month") or [None, None]
            sal_min, sal_max = (int(sal[0]) if sal[0] else None, int(sal[1]) if len(sal) > 1 and sal[1] else None)
            phrase = raw.get("search_phrase")
            if phrase is not None:
                phrase = str(phrase).strip()
                if not SEARCH_PHRASE_RE.match(phrase):
                    report.warn(f"{where}: search_phrase {phrase!r} ignored (2-40 plain ASCII characters); the title is used")
                    phrase = None
            kw = raw.get("job_keywords") or {}
            keywords = {lang: str_list(kw.get(lang), f"job_keywords.{lang}") for lang in ("en", "hi")} if isinstance(kw, dict) else {}
        except (RowError, ValueError, TypeError) as e:
            report.skip(where, str(e))
            continue
        if not required:
            report.warn(f"{where}: no (known) required skills")
        seen.add(rid)
        role_rows.append(
            dict(
                id=rid, field_id=field_id, title_en=t_en, title_hi=t_hi, summary_en=s_en or "", summary_hi=s_hi or "",
                min_qualification=minq, accepted_subjects=subjects,
                preferred_subjects=(preferred or None) if "preferred_subjects" in raw else None,
                preferred_trades=trades or None,
                min_training_hours=int(mth) if mth is not None else None,
                max_training_hours=int(xth) if xth is not None else None, requires_teaching_qual=tq, english_min=eng,
                device_min=dev, interests=interests, salary_min_inr=sal_min, salary_max_inr=sal_max, sort_order=i, active=True,
                search_phrase=phrase or None,
            )
        )
        skill_rows += [dict(role_id=rid, skill_id=s, importance="required", sort_order=j) for j, s in enumerate(required)]
        skill_rows += [dict(role_id=rid, skill_id=s, importance="nice", sort_order=100 + j) for j, s in enumerate(nice)]
        dedup = {(lang, k.strip().lower()[:191]) for lang, ks in keywords.items() for k in ks if k.strip()}
        kw_rows += [dict(role_id=rid, lang=lang, keyword=k) for lang, k in sorted(dedup)]

    upsert(session, Role, role_rows)
    if seen:
        session.execute(update(Role).where(Role.id.not_in(seen)).values(active=False))
    replace_children(session, RoleSkill, "role_id", seen, skill_rows)
    replace_children(session, RoleKeyword, "role_id", seen, kw_rows)
    report.rows_loaded = len(role_rows)
    report.details["role_skills"] = len(skill_rows)
    record_load(session, report)
    return report


def _subjects(report: LoadReport, where: str, what: str, values: list[str]) -> list[str]:
    """Map free-text degree names onto web Subject values (with a warning), drop the rest."""
    mapped = []
    for v in values:
        key = v.strip().lower()
        if key not in SUBJECTS and key in SUBJECT_SYNONYMS:
            report.warn(f"{where}: {what} {v!r} mapped to {SUBJECT_SYNONYMS[key]!r} - use web Subject values in roles.yaml")
            key = SUBJECT_SYNONYMS[key]
        mapped.append(key)
    return _known(report, where, what, mapped, SUBJECTS)


def _known(report: LoadReport, where: str, what: str, values: list[str], allowed: set[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        if v in allowed:
            if v not in out:
                out.append(v)
        else:
            report.warn(f"{where}: unknown {what} value {v!r} dropped")
    return out


def load_taxonomy(session: Session, skills_path: Path, roles_path: Path) -> list[LoadReport]:
    reports = [load_skills(session, skills_path)]
    session.flush()
    reports.append(load_roles(session, roles_path))
    return reports
