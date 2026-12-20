#!/usr/bin/env python3
"""Validate CourseDigi shared reference data against shared/CONTRACT.md.

Usage:
    python3 shared/validate.py            # needs PyYAML (pip install pyyaml)
    python3 shared/validate.py --quiet    # only errors/warnings summary

Checks (errors -> exit code 1):
  * schema: required keys, types and enums for skills, fields, roles, courses, cities
  * unique ids, lowercase snake_case ASCII ids
  * every referenced skill / field / course id exists
  * skill prerequisite graph and course prerequisite graph are acyclic
  * skill_groups (id + bilingual title); every skill has a known `group`; optional `can_do` is a list of
    2-4 bilingual outcomes
  * optional course `skill_depth` {skill_id: basic|intermediate|advanced}: keys are skills the course teaches
  * every shared/curated/*.yaml is validated (ids unique across files); `fields: []` is allowed only in
    courses_life.yaml (life-skill courses that belong to no job field)
  * bilingual texts have non-empty en + hi, and hi contains Devanagari
    (course titles may repeat the English title, as the contract allows -> warning only)
  * paid courses that name a free alternative carry why_paid; the alternative exists
  * the same keyword is not used by two different skills
  * cities.json keeps every id/record of web/src/api/mock/fixtures/cities.json unchanged
  * videos/skill_videos.yaml (CONTRACT.md §3b): exactly one valid video per skill, no repeated video,
    and web/src/data/skill-videos.json is up to date (run shared/export_skill_videos.py)
  * taxonomy/subskills.yaml (CONTRACT.md §1b): 3-6 short bilingual topics for every skill, none repeated within
    a skill, and web/src/data/subskills.json + course-index.json are up to date (run shared/export_subskills.py)
Warnings (reported, exit code unaffected):
  * a role's required skill is not taught by any recommendable course
    (non-null cost_inr, total_hours, languages, device and >= 1 skill)
  * roles with fewer than 3 or more than 7 required skills, duplicate job keywords, etc.
Prints a coverage report per field.
"""
import json
import os
import re
import sys
from collections import defaultdict

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML missing: pip install pyyaml (or use scraper/.venv/bin/python)")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
P_SKILLS = os.path.join(HERE, "taxonomy", "skills.yaml")
P_ROLES = os.path.join(HERE, "taxonomy", "roles.yaml")
P_COURSES = os.path.join(HERE, "curated", "courses.yaml")
P_CURATED_DIR = os.path.join(HERE, "curated")  # every *.yaml here is a course file (courses.yaml first)
LIFE_FILE = "courses_life.yaml"  # life-skill courses: may have fields: []
P_ADMIN_OVERRIDES = os.path.join(HERE, "curated", "admin_overrides.yaml")  # optional (published admin edits)
P_CITIES = os.path.join(HERE, "reference", "cities.json")
P_FIXTURE = os.path.join(REPO, "web", "src", "api", "mock", "fixtures", "cities.json")
P_VIDEOS = os.path.join(HERE, "videos", "skill_videos.yaml")
P_VIDEOS_WEB = os.path.join(REPO, "web", "src", "data", "skill-videos.json")
P_SUBSKILLS = os.path.join(HERE, "taxonomy", "subskills.yaml")
P_SUBSKILLS_WEB = os.path.join(REPO, "web", "src", "data", "subskills.json")
P_COURSE_INDEX_WEB = os.path.join(REPO, "web", "src", "data", "course-index.json")
SUBSKILLS_PER_SKILL = (3, 6)
SUBSKILL_MAX_LEN = 40  # they are chips on a phone
YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SKILL_CATEGORIES = {"foundation", "digital", "language", "domain", "soft", "trade"}
QUALS = {"other", "class12", "iti", "diploma", "graduate", "engineering", "postgraduate"}
TEACH_QUALS = {"bed", "deled", "ctet", "stet"}
ENGLISH = {"low", "medium", "high"}
ROLE_DEVICES = {"phone", "shared_computer", "own_computer"}
INTERESTS = {"computers", "people", "numbers", "teaching", "field"}
LANGS = {"en", "hi"}
COURSE_DEVICES = {"phone", "computer"}
COURSE_MODES = {"online", "in_person", "blended"}
SUBJECTS = {"commerce", "arts", "science", "computer", "education", "other"}
# web `Trade` values (CONTRACT.md §2): ITI trades + diploma branches. "other" is a valid answer
# but meaningless in preferred_trades.
ITI_TRADES = {"electrician", "wireman", "fitter", "turner", "machinist", "welder", "mechanic_motor_vehicle",
              "mechanic_diesel", "mechanic_two_wheeler", "electronics_mechanic", "refrigeration_ac", "copa",
              "plumber", "carpenter", "draughtsman_civil", "draughtsman_mechanical", "sewing_technology", "cosmetology"}
DIPLOMA_BRANCHES = {"mechanical", "civil", "electrical", "electronics", "computer_it", "automobile", "chemical",
                    "pharmacy", "textile"}
TRADES = ITI_TRADES | DIPLOMA_BRANCHES
RECOGNITION = {"government", "industry", "university", "completion"}
COST_TYPES = {"one_time", "subscription", "per_exam", "per_year"}
DEPTHS = ("basic", "intermediate", "advanced")
TOP_DEPTH_SKILLS = 20  # courses teaching the N skills with most recommendable courses must carry skill_depth
COST_DETAIL_KEYS = ("cost_type", "cost_estimate", "monthly_inr", "months", "yearly_inr", "years",
                    "free_trial_days", "financial_aid", "audit_free")

errors = []
warnings = []


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def load_yaml(path):
    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        err(f"missing file {os.path.relpath(path, REPO)}")
    except yaml.YAMLError as e:
        err(f"YAML error in {os.path.relpath(path, REPO)}: {e}")
    return None


def check_id(where, value):
    if not isinstance(value, str) or not ID_RE.match(value):
        err(f"{where}: id {value!r} is not lowercase snake_case ASCII")
        return False
    return True


def check_bilingual(where, value, allow_same_en=False, optional=False):
    if value is None:
        if not optional:
            err(f"{where}: missing bilingual text")
        return
    if not isinstance(value, dict) or set(value.keys()) - {"en", "hi"}:
        err(f"{where}: bilingual text must be a mapping with keys en, hi")
        return
    en, hi = value.get("en"), value.get("hi")
    if not isinstance(en, str) or not en.strip():
        err(f"{where}: empty or missing 'en'")
    if not isinstance(hi, str) or not hi.strip():
        err(f"{where}: empty or missing 'hi'")
        return
    if not DEVANAGARI.search(hi):
        if allow_same_en and hi == en:
            warn(f"{where}: Hindi text repeats English (allowed for course titles)")
        else:
            err(f"{where}: 'hi' has no Devanagari characters")


def check_keywords(where, kw):
    if not isinstance(kw, dict) or set(kw.keys()) != {"en", "hi"}:
        err(f"{where}: keywords must have exactly keys en and hi")
        return {"en": [], "hi": []}
    out = {}
    for lang in ("en", "hi"):
        lst = kw.get(lang)
        if not isinstance(lst, list) or not all(isinstance(x, str) and x.strip() for x in lst):
            err(f"{where}: keywords.{lang} must be a list of non-empty strings")
            out[lang] = []
            continue
        if lang == "hi":
            for x in lst:
                if not DEVANAGARI.search(x):
                    warn(f"{where}: Hindi keyword {x!r} has no Devanagari")
        out[lang] = lst
    return out


def norm_kw(s):
    return " ".join(s.lower().split())


def find_cycle(graph):
    """Return one cycle (list of nodes) or None. graph: node -> iterable of prerequisite nodes."""
    WHITE, GREY, BLACK = 0, 1, 2
    color = defaultdict(int)
    stack = []

    def dfs(n):
        color[n] = GREY
        stack.append(n)
        for m in graph.get(n, ()):
            if m not in graph:
                continue
            if color[m] == GREY:
                return stack[stack.index(m):] + [m]
            if color[m] == WHITE:
                c = dfs(m)
                if c:
                    return c
        stack.pop()
        color[n] = BLACK
        return None

    sys.setrecursionlimit(10000)
    for n in list(graph):
        if color[n] == WHITE:
            c = dfs(n)
            if c:
                return c
    return None


def check_version(where, doc):
    if not isinstance(doc, dict):
        err(f"{where}: top level must be a mapping")
        return False
    if doc.get("version") != 1:
        err(f"{where}: version must be 1")
    return True


# ---------------------------------------------------------------- skills
def validate_skill_groups(doc):
    groups = {}
    raw = doc.get("skill_groups")
    if not isinstance(raw, list) or not raw:
        err("skills.yaml: skill_groups must be a non-empty list")
        return groups
    for i, g in enumerate(raw):
        where = f"skill_groups[{i}]"
        if not isinstance(g, dict) or not check_id(where, g.get("id")):
            continue
        if set(g) - {"id", "title"}:
            err(f"skill group {g['id']}: unexpected keys {sorted(set(g) - {'id', 'title'})}")
        if g["id"] in groups:
            err(f"skill group {g['id']}: duplicate id")
        groups[g["id"]] = g
        check_bilingual(f"skill group {g['id']}.title", g.get("title"))
    return groups


def validate_skills(doc):
    skills = {}
    if not doc or not check_version("skills.yaml", doc):
        return skills
    groups = validate_skill_groups(doc)
    kw_owner = {}
    for i, s in enumerate(doc.get("skills") or []):
        where = f"skills[{i}]"
        if not isinstance(s, dict):
            err(f"{where}: not a mapping")
            continue
        for k in ("id", "name", "category", "level", "prerequisites", "onboarding", "keywords"):
            if k not in s:
                err(f"{where}: missing key {k}")
        sid = s.get("id")
        if not check_id(where, sid):
            continue
        where = f"skill {sid}"
        if sid in skills:
            err(f"{where}: duplicate id")
        skills[sid] = s
        check_bilingual(f"{where}.name", s.get("name"))
        if s.get("category") not in SKILL_CATEGORIES:
            err(f"{where}: category {s.get('category')!r} not in {sorted(SKILL_CATEGORIES)}")
        if s.get("level") not in (1, 2, 3):
            err(f"{where}: level must be 1, 2 or 3")
        if not isinstance(s.get("onboarding"), bool):
            err(f"{where}: onboarding must be true/false")
        if not isinstance(s.get("prerequisites"), list):
            err(f"{where}: prerequisites must be a list")
        if s.get("group") not in groups:
            err(f"{where}: group {s.get('group')!r} must be one of skill_groups {sorted(groups)}")
        cd = s.get("can_do")
        if cd is not None:
            if not isinstance(cd, list) or not 2 <= len(cd) <= 4:
                err(f"{where}: can_do must be a list of 2-4 bilingual outcomes")
            else:
                for j, item in enumerate(cd):
                    check_bilingual(f"{where}.can_do[{j}]", item)
        kws = check_keywords(f"{where}.keywords", s.get("keywords"))
        if not kws["en"]:
            warn(f"{where}: no English keywords")
        for lang in ("en", "hi"):
            for k in kws[lang]:
                nk = (lang, norm_kw(k))
                if nk in kw_owner and kw_owner[nk] != sid:
                    err(f"{where}: keyword {k!r} also used by skill {kw_owner[nk]}")
                kw_owner[nk] = sid
    for sid, s in skills.items():
        for p in s.get("prerequisites") or []:
            if p not in skills:
                err(f"skill {sid}: unknown prerequisite {p!r}")
            if p == sid:
                err(f"skill {sid}: lists itself as prerequisite")
    cyc = find_cycle({sid: (s.get("prerequisites") or []) for sid, s in skills.items()})
    if cyc:
        err("skill prerequisite cycle: " + " -> ".join(cyc))
    for gid in groups:
        if not any(s.get("group") == gid for s in skills.values()):
            warn(f"skill group {gid}: has no skills")
    n_onb = sum(1 for s in skills.values() if s.get("onboarding") is True)
    if not 25 <= n_onb <= 40:
        warn(f"{n_onb} onboarding skills (target 25-40)")
    return skills


# ---------------------------------------------------------------- roles
SEARCH_PHRASE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .&+-]{1,39}$")


def derived_search_phrase(title_en):
    """Default job-search phrase (same rule as the back end): title without (...) parts, first part before ' / '."""
    t = re.sub(r"\s*\([^)]*\)", "", title_en or "")
    return t.split(" / ")[0].strip()


def validate_roles(doc, skills):
    fields, roles = {}, {}
    if not doc or not check_version("roles.yaml", doc):
        return fields, roles
    for i, f in enumerate(doc.get("fields") or []):
        where = f"fields[{i}]"
        if not isinstance(f, dict) or not check_id(where, f.get("id")):
            continue
        if f["id"] in fields:
            err(f"field {f['id']}: duplicate id")
        fields[f["id"]] = f
        check_bilingual(f"field {f['id']}.name", f.get("name"))
    job_kw_owner = {}
    for i, r in enumerate(doc.get("roles") or []):
        where = f"roles[{i}]"
        if not isinstance(r, dict):
            err(f"{where}: not a mapping")
            continue
        for k in ("id", "field", "title", "summary", "min_qualification", "english_min", "device_min",
                  "interests", "required_skills", "nice_skills", "job_keywords"):
            if k not in r:
                err(f"{where}: missing key {k}")
        rid = r.get("id")
        if not check_id(where, rid):
            continue
        where = f"role {rid}"
        if rid in roles:
            err(f"{where}: duplicate id")
        roles[rid] = r
        if r.get("field") not in fields:
            err(f"{where}: unknown field {r.get('field')!r}")
        check_bilingual(f"{where}.title", r.get("title"))
        check_bilingual(f"{where}.summary", r.get("summary"))
        if r.get("min_qualification") not in QUALS:
            err(f"{where}: min_qualification {r.get('min_qualification')!r} not in {sorted(QUALS)}")
        for key in ("accepted_subjects", "preferred_subjects"):
            subj = r.get(key, [])
            if not isinstance(subj, list) or any(x not in SUBJECTS for x in subj):
                err(f"{where}: {key} must be a subset of {sorted(SUBJECTS)} (web Subject values)")
        trades = r.get("preferred_trades", [])
        if not isinstance(trades, list) or any(x not in TRADES for x in trades):
            bad = [x for x in trades if x not in TRADES] if isinstance(trades, list) else trades
            err(f"{where}: preferred_trades must be a subset of the trade ids in CONTRACT.md §2 (bad: {bad})")
        elif len(set(trades)) != len(trades):
            err(f"{where}: preferred_trades has duplicates")
        mth = r.get("min_training_hours")
        if mth is not None and (not isinstance(mth, (int, float)) or isinstance(mth, bool) or mth <= 0):
            err(f"{where}: min_training_hours must be a positive number")
        xth = r.get("max_training_hours")
        if xth is not None and (not isinstance(xth, (int, float)) or isinstance(xth, bool) or xth <= 0):
            err(f"{where}: max_training_hours must be a positive number")
        elif xth is not None and isinstance(mth, (int, float)) and not isinstance(mth, bool) and mth > xth:
            err(f"{where}: min_training_hours ({mth}) > max_training_hours ({xth})")
        tq = r.get("requires_teaching_qual", [])
        if not isinstance(tq, list) or any(x not in TEACH_QUALS for x in tq):
            err(f"{where}: requires_teaching_qual must be a subset of {sorted(TEACH_QUALS)}")
        if r.get("english_min") not in ENGLISH:
            err(f"{where}: english_min must be one of {sorted(ENGLISH)}")
        if r.get("device_min") not in ROLE_DEVICES:
            err(f"{where}: device_min must be one of {sorted(ROLE_DEVICES)}")
        ints = r.get("interests") or []
        if not ints or any(x not in INTERESTS for x in ints):
            err(f"{where}: interests must be a non-empty subset of {sorted(INTERESTS)}")
        req = r.get("required_skills") or []
        nice = r.get("nice_skills") or []
        if not 3 <= len(req) <= 7:
            warn(f"{where}: {len(req)} required skills (target 3-7)")
        for s in req + nice:
            if s not in skills:
                err(f"{where}: unknown skill {s!r}")
        both = set(req) & set(nice)
        if both:
            warn(f"{where}: skills both required and nice: {sorted(both)}")
        kws = check_keywords(f"{where}.job_keywords", r.get("job_keywords"))
        if not kws["en"]:
            err(f"{where}: needs English job_keywords")
        for lang in ("en", "hi"):
            for k in kws[lang]:
                nk = (lang, norm_kw(k))
                if nk in job_kw_owner and job_kw_owner[nk] != rid:
                    warn(f"{where}: job keyword {k!r} also used by role {job_kw_owner[nk]}")
                job_kw_owner[nk] = rid
        sp = r.get("search_phrase")
        if sp is not None:
            if not isinstance(sp, str) or not SEARCH_PHRASE_RE.match(sp):
                err(f"{where}: search_phrase must be 2-40 plain ASCII characters (letters, digits, space, - & . +), got {sp!r}")
        elif isinstance(r.get("title"), dict) and len(derived_search_phrase(r["title"].get("en") or "")) > 40:
            warn(f"{where}: title is long for job-search links; add a short search_phrase")
        sal = r.get("typical_salary_inr_month")
        if sal is not None:
            if (not isinstance(sal, list) or len(sal) != 2 or not all(isinstance(x, int) for x in sal)
                    or sal[0] <= 0 or sal[0] > sal[1]):
                err(f"{where}: typical_salary_inr_month must be [min, max] positive integers")
    return fields, roles


# ---------------------------------------------------------------- courses
def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_cost_detail(where, c):
    """CONTRACT §3 "How the cost is made up": cost_type & co. Every paid course states them."""
    cost = c.get("cost_inr")
    present = [k for k in COST_DETAIL_KEYS if c.get(k) is not None]
    if not (_int(cost) and cost > 0):
        if present:
            err(f"{where}: {', '.join(present)} only apply to paid courses (cost_inr > 0)")
        return
    ct = c.get("cost_type")
    if ct is None:
        err(f"{where}: paid course needs cost_type ({'|'.join(sorted(COST_TYPES))})")
    elif ct not in COST_TYPES:
        err(f"{where}: cost_type must be one of {sorted(COST_TYPES)}")
    if not isinstance(c.get("cost_estimate"), bool):
        err(f"{where}: paid course needs cost_estimate true/false (true = our estimate, not a published price)")
    for k in ("financial_aid", "audit_free"):
        if c.get(k) is not None and not isinstance(c[k], bool):
            err(f"{where}: {k} must be true/false or absent")
    ftd = c.get("free_trial_days")
    if ftd is not None and not (_int(ftd) and 1 <= ftd <= 90):
        err(f"{where}: free_trial_days must be a whole number 1..90 or absent")
    sub = ("monthly_inr", "months")
    yr = ("yearly_inr", "years")
    for keys, kind in ((sub, "subscription"), (yr, "per_year")):
        if ct != kind:
            extra = [k for k in keys if c.get(k) is not None]
            if extra:
                err(f"{where}: {', '.join(extra)} only apply when cost_type is {kind}")
    if ct == "subscription":
        m, months = c.get("monthly_inr"), c.get("months")
        ok_m = _int(m) and m > 0
        ok_months = (isinstance(months, list) and len(months) == 2 and all(_int(x) for x in months)
                     and 1 <= months[0] <= months[1] <= 60)
        if not ok_m:
            err(f"{where}: subscription needs monthly_inr (positive whole rupees)")
        if not ok_months:
            err(f"{where}: subscription needs months: [min, max] (whole months, 1 <= min <= max <= 60)")
        if ok_m and ok_months and not (m * months[0] * 0.9 <= cost <= m * months[1] * 1.1):
            err(f"{where}: cost_inr {cost} is not monthly_inr x months ({m} x {months[0]}-{months[1]})")
    if ct == "per_year":
        y, years = c.get("yearly_inr"), c.get("years")
        if not (_int(y) and y > 0):
            err(f"{where}: per_year needs yearly_inr (positive whole rupees)")
        elif not (_int(years) and 1 <= years <= 10):
            err(f"{where}: per_year needs years (whole number 1..10)")
        elif abs(y * years - cost) > 0.1 * cost:
            err(f"{where}: cost_inr {cost} is not yearly_inr x years ({y} x {years})")


def is_recommendable(c):
    return (c.get("cost_inr") is not None and c.get("total_hours") is not None
            and c.get("languages") and c.get("device") is not None and c.get("skills"))


def validate_courses(doc, skills, fields, empty_fields_ok=frozenset()):
    """empty_fields_ok: ids of courses (from courses_life.yaml) that may have fields: []."""
    courses = {}
    if not doc or not check_version("courses.yaml", doc):
        return courses
    urls = {}
    required = ("id", "title", "provider", "url", "cost_inr", "total_hours", "languages", "device",
                "credential", "recognition", "prerequisites", "skills", "fields", "free_alternative_id",
                "why_paid", "level", "source", "source_url", "verified", "verified_at", "notes")
    for i, c in enumerate(doc.get("courses") or []):
        where = f"courses[{i}]"
        if not isinstance(c, dict):
            err(f"{where}: not a mapping")
            continue
        for k in required:
            if k not in c:
                err(f"{where} ({c.get('id')}): missing key {k}")
        cid = c.get("id")
        if not check_id(where, cid):
            continue
        where = f"course {cid}"
        if cid in courses:
            err(f"{where}: duplicate id")
        courses[cid] = c
        check_bilingual(f"{where}.title", c.get("title"), allow_same_en=True)
        check_bilingual(f"{where}.credential", c.get("credential"))
        lk = c.get("link_kind")
        if lk is not None and lk not in ("course", "portal"):
            err(f"{where}: link_kind must be course or portal, got {lk!r}")
        if lk == "portal":
            if c.get("link_hint") is None:
                err(f"{where}: link_kind portal needs a link_hint {{en, hi}}")
            else:
                check_bilingual(f"{where}.link_hint", c.get("link_hint"))
        elif c.get("link_hint") is not None:
            check_bilingual(f"{where}.link_hint", c.get("link_hint"))
        check_bilingual(f"{where}.cost_note", c.get("cost_note"), optional=True)
        if not isinstance(c.get("provider"), str) or not c["provider"].strip():
            err(f"{where}: provider missing")
        for k in ("url", "source_url"):
            u = c.get(k)
            if not isinstance(u, str) or not re.match(r"^https?://\S+$", u):
                err(f"{where}: {k} must be an http(s) URL")
        nu = (c.get("url") or "").rstrip("/").lower()
        urls.setdefault(nu, []).append(cid)
        cost = c.get("cost_inr")
        if cost is not None and (not isinstance(cost, int) or isinstance(cost, bool) or cost < 0):
            err(f"{where}: cost_inr must be a non-negative integer or null")
        hrs = c.get("total_hours")
        if hrs is not None and (not isinstance(hrs, (int, float)) or isinstance(hrs, bool) or hrs <= 0):
            err(f"{where}: total_hours must be a positive number or null")
        langs = c.get("languages")
        if langs is not None and (not isinstance(langs, list) or not langs or any(x not in LANGS for x in langs)):
            err(f"{where}: languages must be a non-empty subset of {sorted(LANGS)} or null")
        if c.get("device") is not None and c.get("device") not in COURSE_DEVICES:
            err(f"{where}: device must be phone|computer|null")
        if c.get("mode") is not None and c.get("mode") not in COURSE_MODES:
            err(f"{where}: mode must be one of {sorted(COURSE_MODES)} or null")
        shw = c.get("schedule_hours_per_week")
        if shw is not None:
            if not isinstance(shw, (int, float)) or isinstance(shw, bool) or not 0 < shw <= 60:
                err(f"{where}: schedule_hours_per_week must be a number in (0, 60] or absent")
            elif c.get("mode") not in ("in_person", "blended"):
                warn(f"{where}: schedule_hours_per_week only matters for in_person / blended courses")
        if c.get("recognition") is not None and c.get("recognition") not in RECOGNITION:
            err(f"{where}: recognition must be one of {sorted(RECOGNITION)} or null")
        check_cost_detail(where, c)
        if c.get("level") not in (1, 2, 3):
            err(f"{where}: level must be 1..3")
        sk = c.get("skills") or []
        if not sk:
            warn(f"{where}: teaches no skills (will be incomplete)")
        for s in sk:
            if s not in skills:
                err(f"{where}: unknown skill {s!r}")
        sd = c.get("skill_depth")
        if sd is not None:
            if not isinstance(sd, dict):
                err(f"{where}: skill_depth must be a mapping {{skill_id: {'|'.join(DEPTHS)}}}")
            else:
                for k, v in sd.items():
                    if k not in sk:
                        err(f"{where}: skill_depth has {k!r}, which the course does not teach (skills)")
                    if v not in DEPTHS:
                        err(f"{where}: skill_depth.{k} must be one of {list(DEPTHS)}, got {v!r}")
        fl = c.get("fields")
        if not isinstance(fl, list):
            err(f"{where}: fields must be a list")
            fl = []
        if not fl and cid not in empty_fields_ok:
            err(f"{where}: needs at least one field (only {LIFE_FILE} courses may have fields: [])")
        for f in fl:
            if f not in fields:
                err(f"{where}: unknown field {f!r}")
        if not isinstance(c.get("verified"), bool):
            err(f"{where}: verified must be true/false")
        elif c["verified"]:
            if not isinstance(c.get("verified_at"), str) or not DATE_RE.match(c["verified_at"]):
                err(f"{where}: verified courses need verified_at YYYY-MM-DD")
        if not isinstance(c.get("notes", ""), str):
            err(f"{where}: notes must be a string")
        elif not c["verified"] and not c.get("notes", "").strip():
            err(f"{where}: unverified course must say in notes what needs checking")
        if not isinstance(c.get("source"), str) or not c.get("source"):
            err(f"{where}: source missing")
    # cross references
    for cid, c in courses.items():
        where = f"course {cid}"
        for p in c.get("prerequisites") or []:
            if p not in courses:
                err(f"{where}: unknown prerequisite course {p!r}")
        alt = c.get("free_alternative_id")
        cost = c.get("cost_inr")
        if alt is not None:
            if alt not in courses:
                err(f"{where}: unknown free_alternative_id {alt!r}")
            elif alt == cid:
                err(f"{where}: free_alternative_id points to itself")
            elif courses[alt].get("cost_inr") != 0:
                warn(f"{where}: free alternative {alt} is not free (cost_inr={courses[alt].get('cost_inr')})")
            if cost and cost > 0:
                if c.get("why_paid") is None:
                    err(f"{where}: paid course with a free alternative needs why_paid")
        if c.get("why_paid") is not None:
            check_bilingual(f"{where}.why_paid", c.get("why_paid"))
        if cost and cost > 0 and alt is None and c.get("why_paid") is None:
            warn(f"{where}: paid course without free alternative or why_paid")
    cyc = find_cycle({cid: (c.get("prerequisites") or []) for cid, c in courses.items()})
    if cyc:
        err("course prerequisite cycle: " + " -> ".join(cyc))
    for u, ids in urls.items():
        if len(ids) > 1:
            warn(f"{len(ids)} courses share URL {u} ({', '.join(ids[:4])}{'…' if len(ids) > 4 else ''}) — "
                 "loader merges by normalised URL; make sure these are meant to be distinct")
    return courses


# ---------------------------------------------------------------- cities
def validate_cities():
    try:
        with open(P_CITIES, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        err("missing file shared/reference/cities.json")
        return []
    except json.JSONDecodeError as e:
        err(f"cities.json is not valid JSON: {e}")
        return []
    cities = doc.get("cities") if isinstance(doc, dict) else None
    if not isinstance(cities, list):
        err("cities.json: expected {\"cities\": [...]} like the web fixture")
        return []
    seen = set()
    for i, c in enumerate(cities):
        where = f"cities[{i}]"
        if not isinstance(c, dict) or not check_id(where, c.get("id")):
            continue
        if c["id"] in seen:
            err(f"city {c['id']}: duplicate id")
        seen.add(c["id"])
        extra = set(c) - {"id", "name", "state", "tier", "aliases"}
        if extra:
            err(f"city {c['id']}: unexpected keys {sorted(extra)}")
        check_bilingual(f"city {c['id']}.name", c.get("name"))
        check_bilingual(f"city {c['id']}.state", c.get("state"))
        if c.get("tier") not in (1, 2, 3):
            err(f"city {c['id']}: tier must be 1, 2 or 3")
        if "aliases" in c and (not isinstance(c["aliases"], list) or not all(isinstance(a, str) for a in c["aliases"])):
            err(f"city {c['id']}: aliases must be a list of strings")
    if os.path.exists(P_FIXTURE):
        with open(P_FIXTURE, encoding="utf-8") as f:
            fx = json.load(f)
        mine = {c.get("id"): c for c in cities if isinstance(c, dict)}
        for c in fx.get("cities", []):
            if c["id"] not in mine:
                err(f"city {c['id']} from web fixture is missing")
            elif mine[c["id"]] != c:
                err(f"city {c['id']} differs from the web fixture record")
    else:
        warn("web fixture cities.json not found; skipped identity check")
    return cities


def validate_videos(skills):
    """CONTRACT.md §3b: one free YouTube video per skill (extra help, never a course)."""
    if not os.path.exists(P_VIDEOS):
        err("missing file shared/videos/skill_videos.yaml")
        return 0
    doc = load_yaml(P_VIDEOS) or {}
    if not isinstance(doc, dict) or doc.get("version") != 1:
        err("skill_videos.yaml: version must be 1")
        return 0
    if not DATE_RE.match(str(doc.get("checked_at") or "")):
        err("skill_videos.yaml: checked_at must be YYYY-MM-DD")
    videos = doc.get("videos")
    if not isinstance(videos, list):
        err("skill_videos.yaml: videos must be a list")
        return 0
    seen_skill, seen_id = set(), {}
    for i, v in enumerate(videos):
        where = f"skill_videos[{i}]"
        if not isinstance(v, dict):
            err(f"{where}: must be a mapping")
            continue
        sid = v.get("skill")
        if sid not in skills:
            err(f"{where}: unknown skill {sid!r}")
        elif sid in seen_skill:
            err(f"{where}: second video for skill {sid} (one per skill)")
        seen_skill.add(sid)
        yid = v.get("youtube_id")
        if not isinstance(yid, str) or not YT_ID_RE.match(yid):
            err(f"{where} ({sid}): youtube_id must be an 11-character YouTube id")
        elif yid in seen_id:
            err(f"{where} ({sid}): same video as {seen_id[yid]}")
        else:
            seen_id[yid] = sid
        for k in ("title", "channel"):
            if not isinstance(v.get(k), str) or not v[k].strip():
                err(f"{where} ({sid}): {k} is required")
        if v.get("language") not in LANGS:
            err(f"{where} ({sid}): language must be one of {sorted(LANGS)}")
        for k in ("minutes", "views"):
            if not isinstance(v.get(k), int) or isinstance(v.get(k), bool) or v[k] < 1:
                err(f"{where} ({sid}): {k} must be a positive integer")
        if v.get("likes") is not None and (not isinstance(v["likes"], int) or v["likes"] < 0):
            err(f"{where} ({sid}): likes must be a non-negative integer or null")
        if not DATE_RE.match(str(v.get("published") or "")):
            err(f"{where} ({sid}): published must be YYYY-MM-DD")
    missing = sorted(set(skills) - seen_skill)
    if missing:
        err(f"skill_videos.yaml: no video for {len(missing)} skill(s): {missing[:10]}")
    sys.path.insert(0, HERE)
    from export_skill_videos import render  # noqa: E402  (same folder)
    try:
        with open(P_VIDEOS_WEB, encoding="utf-8") as f:
            current = f.read()
    except FileNotFoundError:
        current = None
    if current != render(doc):
        err("web/src/data/skill-videos.json is out of date: run python3 shared/export_skill_videos.py")
    return len(videos)


# ---------------------------------------------------------------- report
def validate_subskills(skills):
    """CONTRACT.md §1b: a few smaller topics per skill for the website's "Learn one topic" box."""
    if not os.path.exists(P_SUBSKILLS):
        err("missing file shared/taxonomy/subskills.yaml")
        return 0
    doc = load_yaml(P_SUBSKILLS) or {}
    if not isinstance(doc, dict) or doc.get("version") != 1:
        err("subskills.yaml: version must be 1")
        return 0
    subs = doc.get("subskills")
    if not isinstance(subs, dict):
        err("subskills.yaml: subskills must be a mapping {skill_id: [[en, hi], ...]}")
        return 0
    lo, hi_max = SUBSKILLS_PER_SKILL
    n = 0
    for sid, items in subs.items():
        where = f"subskills.{sid}"
        if sid not in skills:
            err(f"{where}: unknown skill")
        if not isinstance(items, list) or not lo <= len(items) <= hi_max:
            err(f"{where}: needs a list of {lo}-{hi_max} topics")
            continue
        seen = set()
        for j, e in enumerate(items):
            if not (isinstance(e, list) and len(e) == 2 and all(isinstance(x, str) and x.strip() for x in e)):
                err(f"{where}[{j}]: must be [\"English name\", \"Hindi name\"]")
                continue
            en, hi = e
            n += 1
            if en.strip().lower() in seen:
                err(f"{where}[{j}]: {en!r} is listed twice")
            seen.add(en.strip().lower())
            if en.strip().lower() == (skills.get(sid) or {}).get("name", {}).get("en", "").strip().lower():
                err(f"{where}[{j}]: {en!r} is the skill itself, not a smaller topic")
            if max(len(en), len(hi)) > SUBSKILL_MAX_LEN:
                err(f"{where}[{j}]: {en!r} is longer than {SUBSKILL_MAX_LEN} characters (it is a chip on a phone)")
            if hi != en and not DEVANAGARI.search(hi):
                err(f"{where}[{j}]: Hindi name {hi!r} has no Devanagari (repeat the English name only for brand names)")
    missing = sorted(set(skills) - set(subs))
    if missing:
        err(f"subskills.yaml: no topics for {len(missing)} skill(s): {missing[:10]}")
    words = doc.get("search_words")
    if not isinstance(words, dict):
        err("subskills.yaml: search_words must be a mapping {skill_id: \"short English word\"}")
        words = {}
    for sid, w in words.items():
        if sid not in skills:
            err(f"search_words.{sid}: unknown skill")
        if not isinstance(w, str) or not w.strip() or len(w) > 30 or DEVANAGARI.search(w):
            err(f"search_words.{sid}: needs a short English search word (at most 30 characters)")
    missing = sorted(set(skills) - set(words))
    if missing:
        err(f"subskills.yaml: no search word for {len(missing)} skill(s): {missing[:10]}")
    sys.path.insert(0, HERE)
    from export_subskills import load_catalogue, render_index, render_subskills  # noqa: E402  (same folder)
    for path, want, name in (
        (P_SUBSKILLS_WEB, render_subskills(doc), "subskills.json"),
        (P_COURSE_INDEX_WEB, render_index(load_yaml(P_SKILLS) or {}, load_catalogue()), "course-index.json"),
    ):
        try:
            with open(path, encoding="utf-8") as f:
                current = f.read()
        except FileNotFoundError:
            current = None
        if current != want:
            err(f"web/src/data/{name} is out of date: run python3 shared/export_subskills.py")
    return n


def coverage(fields, roles, courses, skills):
    teachers = defaultdict(list)
    for cid, c in courses.items():
        if is_recommendable(c):
            for s in c.get("skills") or []:
                teachers[s].append(cid)
    rows = []
    for fid, f in fields.items():
        froles = [r for r in roles.values() if r.get("field") == fid]
        fcourses = [c for c in courses.values() if fid in (c.get("fields") or [])]
        rec = [c for c in fcourses if is_recommendable(c)]
        free = [c for c in rec if c.get("cost_inr") == 0]
        hindi = [c for c in fcourses if "hi" in (c.get("languages") or [])]
        ver = [c for c in fcourses if c.get("verified")]
        gaps = sorted({s for r in froles for s in r.get("required_skills") or [] if not teachers.get(s)})
        rows.append((fid, len(froles), len(fcourses), len(rec), len(free), len(hindi),
                     (100 * len(ver) // len(fcourses)) if fcourses else 0, gaps))
        if len(fcourses) < 4:
            warn(f"field {fid}: only {len(fcourses)} courses (target 4-8+)")
        if not froles:
            warn(f"field {fid}: no roles")
    for r in roles.values():
        for s in r.get("required_skills") or []:
            if not teachers.get(s):
                warn(f"role {r['id']}: required skill {s} not taught by any recommendable course")
    return rows, teachers


def main():
    quiet = "--quiet" in sys.argv
    skills = validate_skills(load_yaml(P_SKILLS))
    fields, roles = validate_roles(load_yaml(P_ROLES), skills)
    courses_doc = load_yaml(P_COURSES)
    # Every other shared/curated/*.yaml (courses_web.yaml, courses_life.yaml, ...) is validated together with
    # courses.yaml, like the loader reads them, so cross-file prerequisites / free alternatives resolve and
    # duplicate ids across files are caught. admin_overrides.yaml is applied separately below.
    empty_fields_ok = set()
    extra = sorted(f for f in os.listdir(P_CURATED_DIR)
                   if f.endswith(".yaml") and f not in (os.path.basename(P_COURSES), os.path.basename(P_ADMIN_OVERRIDES)))
    for fname in extra if courses_doc else []:
        path = os.path.join(P_CURATED_DIR, fname)
        doc = load_yaml(path) or {}
        if not isinstance(doc, dict) or doc.get("version") != 1:
            err(f"{fname}: version must be 1")
            continue
        more = doc.get("courses") or []
        if fname == LIFE_FILE:
            empty_fields_ok |= {c.get("id") for c in more if isinstance(c, dict)}
        courses_doc = {**courses_doc, "courses": (courses_doc.get("courses") or []) + more}
    # admin_overrides.yaml replaces records with the same id (that is how the loader applies it),
    # so the catalogue is validated as it will actually be served.
    if courses_doc and os.path.exists(P_ADMIN_OVERRIDES):
        over = [c for c in ((load_yaml(P_ADMIN_OVERRIDES) or {}).get("courses") or []) if isinstance(c, dict)]
        by_id = {c.get("id"): c for c in over}
        merged = [by_id.pop(c.get("id"), c) if isinstance(c, dict) else c for c in courses_doc.get("courses") or []]
        courses_doc = {**courses_doc, "courses": merged + list(by_id.values())}
    courses = validate_courses(courses_doc, skills, fields, frozenset(empty_fields_ok))
    cities = validate_cities()
    n_videos = validate_videos(skills)
    n_subskills = validate_subskills(skills)
    rows, teachers = coverage(fields, roles, courses, skills)
    top = sorted(teachers, key=lambda s: (-len(teachers[s]), s))[:TOP_DEPTH_SKILLS]
    for cid, c in courses.items():
        missing = [s for s in c.get("skills") or [] if s in top and s not in (c.get("skill_depth") or {})]
        if missing:
            err(f"course {cid}: needs skill_depth for top-{TOP_DEPTH_SKILLS} skill(s) {missing}")

    if not quiet:
        print("Coverage by field (courses counted if tagged with the field; rec = recommendable)")
        hdr = f"{'field':26} {'roles':>5} {'courses':>7} {'rec':>4} {'free':>4} {'hindi':>5} {'verif%':>6}  gaps"
        print(hdr)
        print("-" * len(hdr))
        for fid, nr, nc, nrec, nfree, nhi, vp, gaps in rows:
            print(f"{fid:26} {nr:5} {nc:7} {nrec:4} {nfree:4} {nhi:5} {vp:5}%  {', '.join(gaps) if gaps else '-'}")
        print()
    total = len(courses)
    rec = sum(1 for c in courses.values() if is_recommendable(c))
    free = sum(1 for c in courses.values() if c.get("cost_inr") == 0)
    hindi = sum(1 for c in courses.values() if "hi" in (c.get("languages") or []))
    ver = sum(1 for c in courses.values() if c.get("verified"))
    onb = sum(1 for s in skills.values() if s.get("onboarding") is True)
    with_depth = sum(1 for c in courses.values() if c.get("skill_depth"))
    if not quiet:
        print(f"top {TOP_DEPTH_SKILLS} skills by recommendable courses (need skill_depth): "
              + ", ".join(f"{s}({len(teachers[s])})" for s in top))
        print(f"courses with skill_depth: {with_depth}/{len(courses)}")
    print(f"fields={len(fields)} roles={len(roles)} skills={len(skills)} onboarding_skills={onb} "
          f"courses={total} recommendable={rec} free={free} hindi={hindi} verified={ver} "
          f"({(100 * ver // total) if total else 0}%) cities={len(cities)} skill_videos={n_videos} "
          f"subskills={n_subskills}")
    if warnings:
        print(f"\n{len(warnings)} warning(s):")
        for w in warnings if not quiet else warnings[:20]:
            print("  WARN ", w)
    if errors:
        print(f"\n{len(errors)} error(s):")
        for e in errors:
            print("  ERROR", e)
        sys.exit(1)
    print("\nOK: no errors")


if __name__ == "__main__":
    main()
