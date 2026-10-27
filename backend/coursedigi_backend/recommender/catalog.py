"""Browse views over the Snapshot: courses by field, and recent job postings. Pure functions.

Fields
  * A field = a `fields` entry of roles.yaml (roles point to it with `field`). Its skills = the union of
    the REQUIRED skills of its active roles.
  * A course belongs to a field when it teaches >= 1 of those skills. Only recommendable courses are
    considered (Snapshot.courses = active + complete, exactly what the roadmap uses).
  * relevance = number of distinct field skills the course teaches. Order: relevance desc, free first,
    Hindi available first, then English title (case-insensitive), then id.

Jobs ("safe mix")
  * COUNTS come from job_post_counts (every source, job boards included; numbers only).
  * LISTED postings come from job_listings, which holds only reuse-friendly sources (government NCS,
    employer career pages / ATS APIs) - job-board postings are never shown.
  * A date = posted date, else the date the scraper first saw the posting. Only dates within
    `JOBS_WINDOW_DAYS` (30) days of the window end count (end - 30 <= date). The window ends `today`, or on
    the newest date in the job data when that is earlier (window_end: the data is only as fresh as the last
    collection run, so an ageing export says "30 days up to 3 Oct", never a false "no posts"); data more than
    `MAX_JOBS_DATA_AGE_DAYS` (60) old no longer holds the window back. The end date is sent as `asOf` /
    `jobsAsOf`. Each city has its own window, ending on that city's newest date (window_end(..., city)); without a
    city (all-India totals) `asOf` is the newest date of any city. `today` is injectable.
  * Area for a roadmap role card: the learner's city; when it has no posts and the learner would move
    (relocation state/india), the same state; then (india only) anywhere. jobsCount and recentJobs use it.
  * searchLinks: links to external job-search pages for a role/field + city, from RecConfig.job_search_links
    (job_search_links.yaml). Nothing is fetched from those sites.
"""
from __future__ import annotations

import datetime as dt
import re
from typing import Any, Iterable
from urllib.parse import quote, quote_plus

from .snapshot import CourseDef, JobDef, RoleDef, Snapshot

JOBS_WINDOW_DAYS = 30
# Data older than this (newest date vs today) no longer moves the window end: the window ends today again, so very
# old posts drop out instead of being shown for months. Re-collect jobs well before this.
MAX_JOBS_DATA_AGE_DAYS = 60
ROADMAP_JOBS = 3
MAX_COURSE_SKILLS = 5


# ============================================================ fields


def field_roles(snap: Snapshot, field_id: str) -> list[RoleDef]:
    return [r for r in snap.roles.values() if r.field == field_id]


def field_skills(snap: Snapshot, field_id: str) -> dict[str, int]:
    """skill id -> how many of the field's roles require it (insertion order = first role, then skill order)."""
    out: dict[str, int] = {}
    for r in field_roles(snap, field_id):
        for s in dict.fromkeys(r.required_skills):
            out[s] = out.get(s, 0) + 1
    return out


def _course_key(c: CourseDef, relevance: int) -> tuple:
    return (-relevance, c.cost_inr != 0, "hi" not in c.languages, c.title.en.casefold(), c.id)


def field_courses(snap: Snapshot, field_id: str) -> list[tuple[CourseDef, list[str]]]:
    """(course, field skills it teaches - most-wanted first) for every course in the field, in display order."""
    weights = field_skills(snap, field_id)
    if not weights:
        return []
    rank = {s: i for i, s in enumerate(weights)}
    out = []
    for c in snap.courses.values():
        covered = sorted({s for s in c.skills if s in weights}, key=lambda s: (-weights[s], rank[s]))
        if covered:
            out.append((c, covered))
    out.sort(key=lambda x: _course_key(x[0], len(x[1])))
    return out


def fields_json(snap: Snapshot) -> list[dict[str, Any]]:
    out = []
    for f in sorted(snap.fields.values(), key=lambda f: (f.sort_order, f.id)):
        roles = field_roles(snap, f.id)
        if not roles:
            continue
        courses = field_courses(snap, f.id)
        out.append({
            "id": f.id, "title": f.name.json(), "courseCount": len(courses),
            "freeCount": sum(1 for c, _ in courses if c.cost_inr == 0), "roleCount": len(roles),
        })
    return out


def field_courses_json(
    snap: Snapshot, field_id: str, free: bool | None = None, lang: str | None = None, device: str | None = None,
    limit: int = 50, offset: int = 0,
) -> dict[str, Any]:
    """Caller checks that `field_id` is known (snap.fields)."""
    from .engine import course_json  # engine imports this module

    items = field_courses(snap, field_id)
    if free is not None:
        items = [x for x in items if (x[0].cost_inr == 0) == free]
    if lang:
        items = [x for x in items if lang in x[0].languages]
    if device == "phone":
        items = [x for x in items if x[0].device == "phone"]
    page = items[offset : offset + limit]
    courses = []
    for c, covered in page:
        alt = c.free_alternative_id if c.cost_inr > 0 and c.free_alternative_id in snap.courses else None
        cj = course_json(c, c.why_paid if c.cost_inr > 0 else None, alt)
        cj["relevance"] = len(covered)
        cj["skills"] = [snap.skills[s].name.json() for s in covered[:MAX_COURSE_SKILLS] if s in snap.skills]
        courses.append(cj)
    f = snap.fields[field_id]
    return {"field": {"id": f.id, "title": f.name.json()}, "total": len(items), "courses": courses}


# ============================================================ jobs


def job_date(j: JobDef) -> tuple[dt.date, str]:
    return (j.posted_on, "posted") if j.posted_on else (j.seen_on or j.listed_on, "seen")


def window_start(today: dt.date, days: int = JOBS_WINDOW_DAYS) -> dt.date:
    return today - dt.timedelta(days=days)


def window_end(snap: Snapshot, today: dt.date, city: str | None = None) -> dt.date:
    """The last day of the job window: today, or the newest date in the job data if that is earlier (but at most
    MAX_JOBS_DATA_AGE_DAYS old). With `city`: that city's own newest date (each city has its own window)."""
    through = getattr(snap, "jobs_through", None)
    if city is not None:
        through = getattr(snap, "jobs_through_by_city", {}).get(city, through)
    if through is None or through >= today or (today - through).days > MAX_JOBS_DATA_AGE_DAYS:
        return today
    return through


def recent_jobs(snap: Snapshot, today: dt.date, days: int = JOBS_WINDOW_DAYS) -> list[JobDef]:
    """Listable postings dated within `days` of their city's window end, newest first (future dates count as today)."""
    starts: dict[str, dt.date] = {}

    def start(city: str) -> dt.date:
        if city not in starts:
            starts[city] = window_start(window_end(snap, today, city), days)
        return starts[city]

    return [j for j in snap.jobs if job_date(j)[0] >= start(j.city_id)]


def filter_jobs(
    jobs: Iterable[JobDef], cities: set[str] | None = None, roles: set[str] | None = None,
) -> list[JobDef]:
    return [j for j in jobs if (cities is None or j.city_id in cities) and (roles is None or j.role_id in roles)]


def post_counts(
    snap: Snapshot, today: dt.date, cities: set[str] | None = None, roles: set[str] | None = None,
) -> dict[tuple[str, str], int]:
    """(city_id, role_id) -> posts (all sources) dated within the window, for the given cities/roles (None = all)."""
    out: dict[tuple[str, str], int] = {}
    for (c, r), days in snap.job_counts.items():
        if (cities is None or c in cities) and (roles is None or r in roles):
            start = window_start(window_end(snap, today, c))
            n = sum(k for d, k in days if d >= start)
            if n:
                out[(c, r)] = n
    return out


def count_posts(snap: Snapshot, today: dt.date, cities: set[str] | None = None, roles: set[str] | None = None,
                listed: list[JobDef] | None = None) -> int:
    """Posts in the window. Normally from the counts; if an area has listed postings but no counts (e.g. an
    older export without job_post_counts.csv), the listed ones are counted so the number is never too low."""
    by_key = post_counts(snap, today, cities, roles)
    if listed:
        for (c, r) in {(j.city_id, j.role_id) for j in listed}:
            by_key[(c, r)] = max(by_key.get((c, r), 0), sum(1 for j in listed if (j.city_id, j.role_id) == (c, r)))
    return sum(by_key.values())


# listable scraper source -> (sourceKind, sourceName; None = the employer's name)
SOURCE_KINDS: dict[str, tuple[str, str | None]] = {
    "ncs": ("official", "National Career Service"),
    "schema_org": ("employer", None), "greenhouse": ("employer", None), "lever": ("employer", None),
    "ashby": ("employer", None),
    # job boards (listed only when COURSEDIGI_LISTABLE_SOURCES includes them); sourceName = the employer
    "parallel_jobs": ("board", None), "firecrawl_jobs": ("board", None), "naukri": ("board", None),
    "indeed": ("board", None), "shine": ("board", None), "apna": ("board", None),
}


def job_json(snap: Snapshot, j: JobDef, today: dt.date) -> dict[str, Any]:
    d, kind = job_date(j)
    city, role = snap.cities[j.city_id], snap.roles[j.role_id]
    return {
        "id": j.id, "title": j.title, "company": j.company, "locality": j.locality, "cityId": j.city_id,
        "cityName": city.name.json(), "salaryText": j.salary_text, "experienceText": j.experience_text,
        "employmentType": j.employment_type, "date": d.isoformat(), "dateKind": kind,
        "daysAgo": max(0, (today - d).days), "url": j.url, "sourceDomain": j.source_domain, "roleId": j.role_id,
        "roleTitle": role.title.json(),
        "sourceKind": SOURCE_KINDS.get(j.source, ("employer", None))[0],
        "sourceName": SOURCE_KINDS.get(j.source, ("employer", None))[1] or j.company,
    }


# ---------------------------------------------------------------- external job-search links


def _clean_phrase(text: str) -> str:
    text = re.sub(r"\s*\([^)]*\)", "", text or "")
    text = re.split(r" / |,", text)[0]
    return re.sub(r"\s+", " ", text).strip()


def role_search_phrase(role: RoleDef) -> str:
    """roles.yaml `search_phrase`, else the English title without brackets, before " / "."""
    if role.search_phrase:
        return role.search_phrase
    t = re.sub(r"\s*\([^)]*\)", "", role.title.en or "")
    return re.sub(r"\s+", " ", t.split(" / ")[0]).strip() or role.id.replace("_", " ")


def field_search_phrase(snap: Snapshot, field_id: str) -> str:
    f = snap.fields.get(field_id)
    return _clean_phrase(f.name.en if f else "") or field_id.replace("_", " ")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def search_links(templates: Iterable[Any], phrase: str, city_name: str) -> list[dict[str, Any]]:
    """[{site, label, url}] for one search phrase + city. Every value inserted into a template is URL-encoded."""
    values = {
        "q": quote_plus(phrase), "city": quote_plus(city_name),
        "q_slug": quote(_slug(phrase), safe=""), "city_slug": quote(_slug(city_name), safe=""),
    }
    return [
        {"site": t.site, "label": {"hi": t.label_hi, "en": t.label_en}, "url": t.url.format(**values)}
        for t in templates
    ]


# ---------------------------------------------------------------- endpoints


def jobs_page_json(
    snap: Snapshot, today: dt.date, city: str | None = None, role: str | None = None, field: str | None = None,
    limit: int = 20, offset: int = 0, link_templates: Iterable[Any] = (),
) -> dict[str, Any]:
    """Caller checks that the ids are known. total = all posts (counts); jobs = listable postings only.
    searchLinks only when a city and a role or field are given (else [])."""
    roles: set[str] | None = None
    if role:
        roles = {role}
    if field:
        in_field = {r.id for r in field_roles(snap, field)}
        roles = in_field if roles is None else roles & in_field
    cities = {city} if city else None
    listed = filter_jobs(recent_jobs(snap, today), cities, roles)
    links: list[dict[str, Any]] = []
    if city and (role or field):
        phrase = role_search_phrase(snap.roles[role]) if role else field_search_phrase(snap, field or "")
        links = search_links(link_templates, phrase, snap.cities[city].name.en)
    return {
        "total": count_posts(snap, today, cities, roles, listed), "windowDays": JOBS_WINDOW_DAYS,
        "asOf": window_end(snap, today, city).isoformat(), "jobs": [job_json(snap, j, today) for j in listed[offset : offset + limit]],
        "searchLinks": links,
    }


def job_cities_json(snap: Snapshot, today: dt.date) -> list[dict[str, Any]]:
    """Cities with >= 1 post in the window (all sources), most first."""
    listed = recent_jobs(snap, today)
    counts: dict[str, int] = {}
    for c in {c for c, _ in snap.job_counts} | {j.city_id for j in listed}:
        n = count_posts(snap, today, {c}, None, [j for j in listed if j.city_id == c])
        if n:
            counts[c] = n
    rows = sorted(counts.items(), key=lambda x: (-x[1], snap.cities[x[0]].name.en, x[0]))
    return [{"cityId": c, "name": snap.cities[c].name.json(), "count": n} for c, n in rows]


def stats_json(snap: Snapshot, today: dt.date) -> dict[str, Any]:
    """GET /stats: live catalogue and job numbers for the landing page."""
    courses = list(snap.courses.values())
    cities = job_cities_json(snap, today)
    return {
        "courses": len(courses),
        "freeCourses": sum(1 for c in courses if c.cost_inr == 0),
        "paidCourses": sum(1 for c in courses if c.cost_inr > 0),
        "hindiCourses": sum(1 for c in courses if "hi" in c.languages),
        "skills": len(snap.skills),
        "roles": len(snap.roles),
        "fields": len(snap.fields),
        "jobCities": len(cities),
        "jobPosts": sum(c["count"] for c in cities),
    }


def roadmap_jobs(
    snap: Snapshot, home_city: str, relocation: str, role_id: str, today: dt.date, recent: list[JobDef] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """(up to ROADMAP_JOBS listable postings as JSON, posts in that area) for one role card.
    Area: the home city; if it has no posts and the learner would move, the home state; then (india) anywhere."""
    pool = filter_jobs(recent if recent is not None else recent_jobs(snap, today), roles={role_id})
    scopes: list[set[str] | None] = [{home_city}]
    home = snap.cities.get(home_city)
    if relocation in ("state", "india") and home is not None:
        scopes.append(set(snap.cities_by_state.get(home.state.en, [home_city])))
    if relocation == "india":
        scopes.append(None)
    for scope in scopes:
        listed = filter_jobs(pool, cities=scope)
        n = count_posts(snap, today, scope, {role_id}, listed)
        if n:
            return [job_json(snap, j, today) for j in listed[:ROADMAP_JOBS]], n
    return [], 0
