"""Skill tagging of job postings and courses, and role assignment of postings.

Reads `skills.yaml` and `roles.yaml` (CONTRACT.md §1-2) from `taxonomy_dir` (default
`../shared/taxonomy`, relative to the config file). Nothing here writes to shared/.

Matching (`KeywordMatcher`)
  * Text and keywords are normalised the same way: NFC, case-folded, Devanagari nukta
    removed (फ़ == फ), chandrabindu -> anusvara (ँ == ं), hyphens/dashes/underscores ->
    space, whitespace collapsed. Multi-word keywords match as phrases.
  * Word boundaries are checked by hand, because regex `\\b` breaks inside Devanagari words
    (vowel signs and viramas are combining marks, not `\\w`). A boundary is any position
    whose neighbour is not a letter, digit or combining mark (and not ZWJ/ZWNJ). So
    "excel" does not match "excellent", and "एक्सेल" does not match "एक्सेलेंट".
Skill confidence (per item, 0..1)
  * keyword in the TITLE                     -> tagging.title_confidence (1.0)
  * only in the description, n distinct keywords -> description_confidence (0.6)
    + description_bonus_per_extra_keyword (0.1) * (n - 1), capped at description_confidence_max (0.9)
  * skill tags LISTED on the posting (`postings.skills_listed`, e.g. Firecrawl job cards) are the
    strongest signal: each tag is run through the same matcher and a hit gets
    tagging.listed_skill_confidence (0.95); the higher of this and the text confidence is kept.
Role assignment (postings)
  1. roles with >= 1 `job_keywords` match in the TITLE: most distinct keywords, then the
     longest matched keyword, then more description matches, then roles.yaml order;
  2. else the same over the DESCRIPTION;
  3. else `tagging.role_family_to_role[role_family_guess]` (if that role id exists);
  4. else no role.
  score = title matches + 0.25 * description matches (0.1 for the role-family fallback).
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml

from .config import AppConfig
from .db import Database
from .logging_setup import get_logger

log = get_logger(__name__)

_ZW = "‌‍"
_HYPHENS = re.compile(r"[-‐‑‒–—―−_]+")


def normalise_for_match(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").casefold()
    text = text.replace("़", "").replace("ँ", "ं")  # nukta; chandrabindu -> anusvara
    text = _HYPHENS.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch in _ZW or unicodedata.category(ch).startswith("M")


class KeywordMatcher:
    """Case-insensitive phrase matching on Unicode-aware word boundaries (Devanagari-safe)."""

    def __init__(self, keywords: Iterable[str]):
        self.keywords: list[str] = []
        for kw in keywords:
            k = normalise_for_match(str(kw))
            if k and k not in self.keywords:
                self.keywords.append(k)
        self._patterns = {k: re.compile(re.escape(k).replace(r"\ ", r"\s+")) for k in self.keywords}

    @staticmethod
    def _bounded(text: str, start: int, end: int, kw: str) -> bool:
        if _is_word_char(kw[0]) and start > 0 and _is_word_char(text[start - 1]):
            return False
        if _is_word_char(kw[-1]) and end < len(text) and _is_word_char(text[end]):
            return False
        return True

    def matches(self, normalised_text: str) -> list[str]:
        """Distinct keywords found in an already-normalised text."""
        found = []
        for kw in self.keywords:
            if kw not in normalised_text:  # cheap pre-check
                continue
            if any(self._bounded(normalised_text, m.start(), m.end(), kw) for m in self._patterns[kw].finditer(normalised_text)):
                found.append(kw)
        return found


# ------------------------------------------------------------------ taxonomy ----


@dataclass
class Skill:
    id: str
    matcher: KeywordMatcher


@dataclass
class Role:
    id: str
    field: str | None
    matcher: KeywordMatcher
    skills: set[str] = field(default_factory=set)  # required + nice


@dataclass
class Taxonomy:
    skills: list[Skill]
    roles: list[Role]
    field_ids: list[str]

    @property
    def role_ids(self) -> set[str]:
        return {r.id for r in self.roles}


def _keywords(block: Any) -> list[str]:
    if isinstance(block, dict):
        return [str(k) for lang in ("en", "hi") for k in (block.get(lang) or [])] + \
               [str(k) for lang, ks in block.items() if lang not in ("en", "hi") for k in (ks or [])]
    if isinstance(block, list):
        return [str(k) for k in block]
    return []


def load_taxonomy(taxonomy_dir: str | Path) -> Taxonomy:
    d = Path(taxonomy_dir)
    skills_path, roles_path = d / "skills.yaml", d / "roles.yaml"
    if not skills_path.exists() or not roles_path.exists():
        raise FileNotFoundError(f"taxonomy not found: need {skills_path} and {roles_path}")
    sk = yaml.safe_load(skills_path.read_text(encoding="utf-8")) or {}
    ro = yaml.safe_load(roles_path.read_text(encoding="utf-8")) or {}
    skills = [Skill(s["id"], KeywordMatcher(_keywords(s.get("keywords")))) for s in sk.get("skills") or []]
    roles = [
        Role(r["id"], r.get("field"), KeywordMatcher(_keywords(r.get("job_keywords"))),
             set(r.get("required_skills") or []) | set(r.get("nice_skills") or []))
        for r in ro.get("roles") or []
    ]
    fields = [f["id"] for f in ro.get("fields") or []]
    log.info("taxonomy_loaded", extra={"dir": str(d), "skills": len(skills), "roles": len(roles), "fields": len(fields)})
    return Taxonomy(skills, roles, fields)


# -------------------------------------------------------------------- tagger ----


@dataclass
class RoleMatch:
    role_id: str
    score: float
    method: str  # title | description | role_family


class Tagger:
    def __init__(self, taxonomy: Taxonomy, cfg: AppConfig):
        self.tax = taxonomy
        self.t = cfg.tagging
        self.family_map = {}
        for fam, cands in self.t.role_family_to_role.items():
            cands = [cands] if isinstance(cands, str) else list(cands)
            hit = next((c for c in cands if c in taxonomy.role_ids), None)
            if hit:
                self.family_map[fam] = hit
            else:
                log.warning("role_family_map_unknown_role", extra={"family": fam, "role_ids": cands})

    def tag(self, title: str | None, description: str | None = None) -> dict[str, float]:
        """skill_id -> confidence for one item."""
        nt, nd = normalise_for_match(title or ""), normalise_for_match(description or "")
        out: dict[str, float] = {}
        for s in self.tax.skills:
            if nt and s.matcher.matches(nt):
                out[s.id] = round(self.t.title_confidence, 3)
                continue
            n = len(s.matcher.matches(nd)) if nd else 0
            if n:
                conf = self.t.description_confidence + self.t.description_bonus_per_extra_keyword * (n - 1)
                out[s.id] = round(min(conf, self.t.description_confidence_max), 3)
        return out

    def tag_listed(self, listed: Iterable[str]) -> dict[str, float]:
        """skill_id -> listed_skill_confidence for skills matched by any listed skill tag."""
        out: dict[str, float] = {}
        for tag in listed:
            nt = normalise_for_match(str(tag))
            if not nt:
                continue
            for s in self.tax.skills:
                if s.matcher.matches(nt):
                    out[s.id] = round(self.t.listed_skill_confidence, 3)
        return out

    def assign_role(self, title: str | None, description: str | None = None,
                    role_family_guess: str | None = None) -> RoleMatch | None:
        nt, nd = normalise_for_match(title or ""), normalise_for_match(description or "")
        cands = []
        for idx, r in enumerate(self.tax.roles):
            th = r.matcher.matches(nt) if nt else []
            dh = r.matcher.matches(nd) if nd else []
            if th or dh:
                cands.append((r, th, dh, idx))
        titled = [c for c in cands if c[1]]
        if titled:
            r, th, dh, _ = max(titled, key=lambda c: (len(c[1]), max(map(len, c[1])), len(c[2]), -c[3]))
            return RoleMatch(r.id, round(len(th) + 0.25 * len(dh), 3), "title")
        if cands:
            r, th, dh, _ = max(cands, key=lambda c: (len(c[2]), max(map(len, c[2])), -c[3]))
            return RoleMatch(r.id, round(0.25 * len(dh), 3), "description")
        if role_family_guess and role_family_guess in self.family_map:
            return RoleMatch(self.family_map[role_family_guess], 0.1, "role_family")
        return None

    def fields_for_skills(self, skill_ids: Iterable[str]) -> list[str]:
        """Fields of roles whose required/nice skills include any of these skills (roles.yaml order)."""
        ids = set(skill_ids)
        out: list[str] = []
        for r in self.tax.roles:
            if r.field and r.skills & ids and r.field not in out:
                out.append(r.field)
        return out


# ------------------------------------------------------------------- run tag ----


@dataclass
class TagSummary:
    postings: int = 0
    postings_with_skills: int = 0
    postings_with_role: int = 0
    role_methods: dict[str, int] = field(default_factory=dict)
    courses: int = 0
    courses_with_skills: int = 0
    posting_skill_rows: int = 0
    course_skill_rows: int = 0


def _listed(value: str | None) -> list[str]:
    if not value:
        return []
    try:
        v = json.loads(value)
    except ValueError:
        return []
    return [str(x) for x in v if isinstance(x, str)] if isinstance(v, list) else []


def _replace(db: Database, table: str, columns: list[list]) -> None:
    """Replace the whole table with the given column lists (fast bulk insert via UNNEST)."""
    db.con.execute(f"DELETE FROM {table}")
    if columns and columns[0]:
        placeholders = ", ".join("UNNEST(?)" for _ in columns)
        db.con.execute(f"INSERT INTO {table} SELECT {placeholders}", columns)


def run_tagging(cfg: AppConfig, db: Database, taxonomy: Taxonomy) -> TagSummary:
    """(Re)build posting_skills, posting_roles, course_skills, course_fields. Re-runnable."""
    tagger = Tagger(taxonomy, cfg)
    s = TagSummary()
    ps: list[list] = [[], [], []]
    pr: list[list] = [[], [], [], []]
    rows = db.con.execute(
        "SELECT id, title_raw, description_text, role_family_guess, skills_listed FROM postings ORDER BY id").fetchall()
    for pid, title, desc, fam, listed in rows:
        s.postings += 1
        tags = tagger.tag(title, desc)
        for sid, conf in tagger.tag_listed(_listed(listed)).items():
            tags[sid] = max(conf, tags.get(sid, 0.0))
        if tags:
            s.postings_with_skills += 1
        for sid, conf in sorted(tags.items()):
            ps[0].append(pid); ps[1].append(sid); ps[2].append(conf)
        role = tagger.assign_role(title, desc, fam)
        if role:
            s.postings_with_role += 1
            s.role_methods[role.method] = s.role_methods.get(role.method, 0) + 1
            pr[0].append(pid); pr[1].append(role.role_id); pr[2].append(role.score); pr[3].append(role.method)
    cs: list[list] = [[], [], []]
    cf: list[list] = [[], []]
    for course in db.iter_courses():
        s.courses += 1
        title = course.title.en if course.title.hi == course.title.en else f"{course.title.en} {course.title.hi}"
        tags = tagger.tag(title, course.description)
        if tags:
            s.courses_with_skills += 1
        for sid, conf in sorted(tags.items()):
            cs[0].append(course.id); cs[1].append(sid); cs[2].append(conf)
        strong = [sid for sid, conf in tags.items() if conf >= cfg.tagging.min_confidence]
        for fid in tagger.fields_for_skills(strong):
            cf[0].append(course.id); cf[1].append(fid)
    db.con.execute("BEGIN")
    try:
        _replace(db, "posting_skills", ps)
        _replace(db, "posting_roles", pr)
        _replace(db, "course_skills", cs)
        _replace(db, "course_fields", cf)
        db.con.execute("COMMIT")
    except Exception:
        db.con.execute("ROLLBACK")
        raise
    s.posting_skill_rows, s.course_skill_rows = len(ps[0]), len(cs[0])
    log.info("tagging_done", extra=s.__dict__)
    return s
