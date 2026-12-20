#!/usr/bin/env python3
"""Write the web app's copies for the "Learn one topic" box (CONTRACT.md §1b).

Usage:
    python3 shared/export_subskills.py

Writes two files:
  web/src/data/subskills.json     the topic suggestions per skill (taxonomy/subskills.yaml), small, shipped
                                  with the page
  web/src/data/course-index.json  every recommendable course in shared/curated/*.yaml (after
                                  admin_overrides.yaml), with the words we search in. Loaded only when
                                  someone searches for a topic, so the site works the same with or
                                  without the back end.

The web app reads the JSON directly (no API call). validate.py fails when either file is out of date,
so run this after editing subskills.yaml, skills.yaml or any course file.
"""
import json
import os
import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML missing: pip install pyyaml (or use scraper/.venv/bin/python)")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
P_SUBSKILLS = os.path.join(HERE, "taxonomy", "subskills.yaml")
P_SKILLS = os.path.join(HERE, "taxonomy", "skills.yaml")
P_CURATED_DIR = os.path.join(HERE, "curated")
P_ADMIN_OVERRIDES = os.path.join(P_CURATED_DIR, "admin_overrides.yaml")
P_WEB_SUBSKILLS = os.path.join(REPO, "web", "src", "data", "subskills.json")
P_WEB_INDEX = os.path.join(REPO, "web", "src", "data", "course-index.json")

GENERIC_CREDENTIAL = {"en": "See the course website for certificate details",
                      "hi": "सर्टिफ़िकेट की जानकारी कोर्स की वेबसाइट पर देखें"}
# Words in our own notes that say how a course was checked, not what it teaches.
NOTE_NOISE = {
    "verified", "verify", "via", "search", "searched", "snippet", "fetched", "fetch", "page", "pages", "link", "links",
    "url", "fix", "fixed", "changed", "check", "checked", "re", "confirmed", "states", "stated", "shows", "shown",
    "current", "price", "original", "set", "estimated", "estimate", "not", "the", "and", "for", "with", "from", "was",
    "are", "has", "have", "this", "that", "its", "but", "per", "also", "only", "each", "used", "which", "when",
    "https", "http", "www", "com", "org", "html", "null", "true", "false", "cost", "inr", "hours", "hour", "language",
    "languages", "hindi", "english", "free", "paid", "course", "courses", "certificate", "certificates",
}
WORD_RE = re.compile(r"[a-z0-9]+")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_catalogue():
    """Every course record as the back end loads it: courses.yaml, the other curated files, then
    admin_overrides.yaml replacing records with the same id."""
    names = sorted(f for f in os.listdir(P_CURATED_DIR)
                   if f.endswith(".yaml") and f != os.path.basename(P_ADMIN_OVERRIDES))
    names.sort(key=lambda f: f != "courses.yaml")
    courses = []
    for fname in names:
        courses += [c for c in (_load(os.path.join(P_CURATED_DIR, fname)).get("courses") or []) if isinstance(c, dict)]
    if os.path.exists(P_ADMIN_OVERRIDES):
        over = {c.get("id"): c for c in (_load(P_ADMIN_OVERRIDES).get("courses") or []) if isinstance(c, dict)}
        courses = [over.pop(c.get("id"), c) for c in courses] + list(over.values())
    return courses


def recommendable(c, known_skills):
    """Same rule as the back end (loader/overrides.py compute_complete)."""
    return bool(c.get("cost_inr") is not None and c.get("total_hours") is not None and c.get("languages")
                and c.get("device") and any(s in known_skills for s in c.get("skills") or []))


def _num(x):
    return int(x) if float(x).is_integer() else round(float(x), 1)


def _bi(v):
    return {"en": v["en"], "hi": v["hi"]}


def cost_fields(c):
    """camelCase cost detail, as backend/cost_detail.py cost_json (paid courses only)."""
    if not (c.get("cost_inr") and c["cost_inr"] > 0):
        return {}
    ct = c.get("cost_type") or "one_time"
    out = {"costType": ct, "costEstimate": bool(c.get("cost_estimate"))}
    if ct == "subscription":
        if c.get("monthly_inr"):
            out["monthlyInr"] = int(c["monthly_inr"])
        if c.get("months"):
            out["months"] = [int(x) for x in c["months"]]
    if ct == "per_year":
        if c.get("yearly_inr"):
            out["yearlyInr"] = int(c["yearly_inr"])
        if c.get("years"):
            out["years"] = int(c["years"])
    if c.get("free_trial_days"):
        out["freeTrialDays"] = int(c["free_trial_days"])
    if c.get("financial_aid") is not None:
        out["financialAid"] = bool(c["financial_aid"])
    if c.get("audit_free") is not None:
        out["auditFree"] = bool(c["audit_free"])
    return out


def note_words(notes):
    """The distinct words of our notes that can say what a course covers ("EDA with Pandas, Matplotlib")."""
    seen, out = set(), []
    for w in WORD_RE.findall(str(notes or "").lower()):
        if len(w) < 3 or w.isdigit() or w in NOTE_NOISE or w in seen:
            continue
        seen.add(w)
        out.append(w)
    return " ".join(out)


def course_entry(c, known_skills):
    out = {
        "id": c["id"],
        "title": _bi(c["title"]),
        "provider": c["provider"],
        "url": c["url"],
        "costInr": c["cost_inr"],
        **cost_fields(c),
        "totalHours": _num(c["total_hours"]),
        "languages": list(c["languages"]),
        "device": c["device"],
        "credential": _bi(c.get("credential") or GENERIC_CREDENTIAL),
        "recognition": c.get("recognition") or "completion",
        "skills": [s for s in c.get("skills") or [] if s in known_skills],
    }
    if c.get("cost_note"):
        out["costNote"] = _bi(c["cost_note"])
    if c.get("link_kind") == "portal":
        out["linkKind"] = "portal"
        if c.get("link_hint"):
            out["linkHint"] = _bi(c["link_hint"])
    words = note_words(c.get("notes"))
    if words:
        out["words"] = words
    return out


def subskills_copy(sub_doc):
    """{subskills: {skillId: [[en, hi], ...]}, searchWords: {skillId: "word"}} in the yaml file's order."""
    return {
        "_comment": "Generated from shared/taxonomy/subskills.yaml by shared/export_subskills.py - do not edit by hand.",
        "subskills": {sid: [[e[0], e[1]] for e in items] for sid, items in (sub_doc.get("subskills") or {}).items()},
        "searchWords": {sid: str(w) for sid, w in (sub_doc.get("search_words") or {}).items()},
    }


def index_copy(skills_doc, courses):
    skills = [s for s in skills_doc.get("skills") or [] if isinstance(s, dict)]
    known = {s["id"] for s in skills}
    entries = [course_entry(c, known) for c in courses if recommendable(c, known)]
    entries.sort(key=lambda e: e["id"])
    return {
        "_comment": "Generated from shared/curated/*.yaml and shared/taxonomy/skills.yaml by shared/export_subskills.py "
                    "- do not edit by hand. Only recommendable courses (cost, hours, languages, device, a known skill).",
        "skills": {s["id"]: [s["name"]["en"], s["name"]["hi"]] for s in skills},
        "courses": entries,
    }


def _dump(obj, indent=None):
    if indent is None:
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"
    return json.dumps(obj, ensure_ascii=False, indent=indent) + "\n"


def render_subskills(sub_doc):
    return _dump(subskills_copy(sub_doc), indent=1)


def render_index(skills_doc, courses):
    # One course per line: small file, readable diffs.
    doc = index_copy(skills_doc, courses)
    lines = ["{",
             f' "_comment": {json.dumps(doc["_comment"], ensure_ascii=False)},',
             f' "skills": {json.dumps(doc["skills"], ensure_ascii=False, separators=(",", ":"))},',
             ' "courses": [']
    rows = [json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in doc["courses"]]
    lines += [f"  {r}," for r in rows[:-1]] + ([f"  {rows[-1]}"] if rows else [])
    lines += [" ]", "}"]
    return "\n".join(lines) + "\n"


def main():
    sub_doc = _load(P_SUBSKILLS)
    skills_doc = _load(P_SKILLS)
    courses = load_catalogue()
    os.makedirs(os.path.dirname(P_WEB_SUBSKILLS), exist_ok=True)
    with open(P_WEB_SUBSKILLS, "w", encoding="utf-8") as f:
        f.write(render_subskills(sub_doc))
    text = render_index(skills_doc, courses)
    with open(P_WEB_INDEX, "w", encoding="utf-8") as f:
        f.write(text)
    n_sub = sum(len(v) for v in (sub_doc.get("subskills") or {}).values())
    n_courses = text.count('{"id":')
    print(f"wrote {os.path.relpath(P_WEB_SUBSKILLS, REPO)} ({n_sub} topics) and "
          f"{os.path.relpath(P_WEB_INDEX, REPO)} ({n_courses} courses)")


if __name__ == "__main__":
    main()
