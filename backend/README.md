# CourseDigi back end (v1): data store + recommender API

Python 3.11 · FastAPI · SQLAlchemy 2.0 · MySQL 8 (PyMySQL) · Alembic · pydantic v2 · typer.

```
shared/taxonomy/*.yaml, shared/reference/cities.json, shared/curated/*.yaml   (hand-maintained)
scraper/exports/courses.jsonl, skill_demand.csv, role_demand.csv              (scraper, DuckDB -> files)
        │  coursedigi-backend load …   (idempotent upserts, bad rows logged + skipped, audit in data_loads)
        ▼
      MySQL 8 ──► in-memory Snapshot (reloaded when data_loads changes) ──► rule-based recommender
        ▼
FastAPI: GET /config/skills · GET /cities?q= · GET /cities/{id} · GET /roles · POST /roadmap/preview · GET /fields ·
GET /fields/{id}/courses · GET /jobs · GET /jobs/cities · GET /skills/catalog · POST /skill-roadmap/preview · GET /health
```

The JSON shapes are exactly those in `web/src/api/types.ts` (camelCase, bilingual `{hi, en}`); formats of
every input file are in `shared/CONTRACT.md`. How recommendations are made: [RECOMMENDER.md](RECOMMENDER.md).

## Setup

```bash
cd backend
python3.11 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/coursedigi-backend --help
```

## MySQL

**With Docker** (MySQL 8 + the API; run from `backend/`):

```bash
docker compose up -d --build                           # mysql:8.0 on :3306, API on :8000 (migrates on start)
docker compose exec api coursedigi-backend load all    # shared/ and scraper/exports/ are mounted read-only
```

**Without Docker**: any MySQL 8.0+ with a utf8mb4 database:

```sql
CREATE DATABASE coursedigi CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'coursedigi'@'%' IDENTIFIED BY 'coursedigi';
GRANT ALL ON coursedigi.* TO 'coursedigi'@'%';
```

Every table is InnoDB, `utf8mb4` / `utf8mb4_0900_ai_ci` (Devanagari-safe), with foreign keys and indexes.
Keep `?charset=utf8mb4` in `DATABASE_URL`. (The mysql CLI shows `????` for Hindi unless started with
`--default-character-set=utf8mb4`; the data itself is fine.)

## Migrations

```bash
.venv/bin/coursedigi-backend db upgrade        # to head
.venv/bin/coursedigi-backend db current
.venv/bin/coursedigi-backend db downgrade base # drops everything
```

Migrations live in `coursedigi_backend/migrations/versions/` (`0001` initial schema, `0002` `courses.mode`, `0003` `roles.preferred_subjects` + `roles.min_training_hours`, `0004` `roles.preferred_trades`, `0005` `role_coverage` table, `0006` `roles.max_training_hours` + `courses.schedule_hours_per_week`, `0007` admin area: `admin_users`, `admin_sessions`, `admin_audit`, `course_overrides`, `0008` jobs: `job_listings`, `job_post_counts`, `roles.search_phrase`). After changing `models.py`:
`DATABASE_URL=… .venv/bin/alembic revision --autogenerate -m "…"` (from `backend/`), then review the file —
keep `server_default=sa.func.now()` (not `text('now()')`) so it also runs on SQLite.

### Tables

| Table | Contents |
|---|---|
| `fields`, `skills`, `skill_prerequisites` | skill taxonomy (skills.yaml); `skills.onboarding` feeds `/config/skills`; `skills.group_id` + `skills.can_do` (migration `0010`) |
| `skill_groups` | skills.yaml `skill_groups` (migration `0010`), headings of `/skills/catalog` |
| `roles`, `role_skills` (required/nice), `role_keywords` | roles.yaml |
| `courses`, `course_skills`, `course_prerequisites`, `course_fields` | every CONTRACT §3 field (+ `mode`, `skill_depth` JSON, migration `0010`); bilingual text as `*_en`/`*_hi`; `url_normalized` + `url_hash`; `origin` (source file); `is_complete` (= recommendable); `active` |
| `cities` | cities.json (`aliases` JSON) |
| `skill_demand`, `role_demand` | scraper exports (one row per city+role(+skill), latest window) |
| `role_coverage` | which roles were searched in each city (`sampled`, `postings_found`; migration `0005`). Absent file = every role in a city with data counts as searched |
| `job_post_counts` | posts per city, role and day from every source (`scraper/exports/job_post_counts.csv`; numbers only) |
| `job_listings` | individual postings from `scraper/exports/job_listings.csv` (CONTRACT §4b; migration `0008`), **only** from listable sources (NCS, employer career pages / ATS APIs; never job boards): title, employer, locality, salary/experience text, posted/seen dates, http(s) link, source. No descriptions or contacts |
| `data_loads` | audit of every file loaded: kind, path, sha256, rows read/loaded/skipped, warnings |
| `admin_users`, `admin_sessions`, `admin_audit`, `course_overrides` | admin area (migration `0007`): scrypt password hashes, sha256 of session tokens, audit trail, admin course edits re-applied by every `load courses` |
| `users`, `user_answers`, `course_progress`, `outcomes` | **placeholders** matching the web types; nothing reads or writes them in v1 (auth is out of scope) |

Rows that disappear from an input file are **deactivated** (`active = false`), never deleted, because other
tables (demand, progress) may point at them. Demand exports are complete snapshots, so rows missing from a
new export are deleted (`--no-prune` keeps them).

## Loading data

```bash
.venv/bin/coursedigi-backend load all          # taxonomy -> cities -> courses -> demand -> job counts + listings, one transaction
.venv/bin/coursedigi-backend load taxonomy     # skills.yaml + roles.yaml
.venv/bin/coursedigi-backend load cities
.venv/bin/coursedigi-backend load courses      # shared/curated/*.yaml + scraper/exports/courses.jsonl (if present)
.venv/bin/coursedigi-backend load demand       # skill_demand.csv + role_demand.csv + role_coverage.csv (each if present)
.venv/bin/coursedigi-backend load jobs         # job_post_counts.csv + job_listings.csv (missing file = 0 rows)
.venv/bin/coursedigi-backend -v load all       # log every skipped row / warning
```

Paths default to the repo layout and can be changed per command (`--skills --roles --cities --curated
--exports`) or with env vars (below). Every command prints read/loaded/skipped counts and the first
warnings. Loads are idempotent (MySQL `INSERT … ON DUPLICATE KEY UPDATE`, SQLite `ON CONFLICT DO UPDATE`;
link tables are replaced per parent). A bad row (bad id, missing field, unknown reference, invalid JSON
line, inconsistent numbers) is logged and skipped; an unknown *reference inside* a good row (e.g. a course's
unknown skill id) is dropped from that row with a warning.

**Course merge rule** (CONTRACT §3), highest precedence first:
`shared/curated/courses.yaml` > other `shared/curated/*.yaml` (A–Z, e.g. `courses_web.yaml`) >
`scraper/exports/courses.jsonl`. A record loses when a higher-precedence record has the same `id` or the
same normalised URL (https, no `www.`, no trailing slash / `utm_*`, sorted query; the `#fragment` is **kept**
because curated courses sharing one catalogue page are told apart by `#<course_id>`). Optional
`mode: online | in_person | blended` is stored (missing = online); unknown values are warned about and nulled.
**Roles**: `accepted_subjects` (hard) and the optional `preferred_subjects` (soft boost) must use the web
`Subject` values `commerce | arts | science | computer | education | other`. As a safety net the loader maps
common degree names onto them with a warning per value (computer ← "computer science", "computer
applications", "information technology", "bca", "mca", "bsc it", "engineering", "btech" …; science ←
"biology", "life sciences", "pharmacy", "nursing", "zoology", "botany", "physics", "chemistry", "maths" …;
commerce ← "b.com", "accounting", "finance", "economics", "bba", "mba"; arts ← "ba", "humanities", "hindi",
"english", "history", "sociology"; education ← "b.ed", "d.el.ed"); unknown values are dropped, and if that
empties `accepted_subjects` the restriction is dropped with a loud warning. Optional `min_training_hours`
(number) sets the readiness target for that role and optional `max_training_hours` its training-hours budget
(must be ≥ the minimum; RECOMMENDER.md §5). Courses may carry `schedule_hours_per_week` (in_person/blended:
the centre's timetable, 0–60). Optional `preferred_trades` (ITI trade /
diploma branch ids from CONTRACT.md §2) gives a soft boost to users with that trade; unknown ids are dropped with a
warning. A course is
`is_complete` (recommendable) only with non-null `cost_inr`, `total_hours`, `languages`, `device` and at
least one known skill — e.g. web-found courses with non-INR prices (`cost_inr: null`) are stored but never
recommended.

Typical refresh after a scraper run: `load courses && load demand && load jobs` (the API picks up the change on the next
request; no restart).

## Running the API

```bash
.venv/bin/coursedigi-backend serve --port 8000          # or:
DATABASE_URL=… .venv/bin/uvicorn coursedigi_backend.main:app --port 8000
curl localhost:8000/health
curl 'localhost:8000/cities?q=jai'
curl -X POST localhost:8000/roadmap/preview -H 'Content-Type: application/json' \
  -d '{"answers":{"qualification":"class12","english":"low","device":"phone","cityId":"lucknow","hours":"5to10","budget":"0"}}'
```

`GET /courses?ids=a,b` (≤ 100 ids) returns `[{id, title}]` for any stored course, including ones no longer
recommendable — a small addition used by the web hybrid mode to title courses in progress data.

### Courses by field and jobs (back-end additions)

Fields are the `fields` of roles.yaml. A course is in a field when it teaches ≥ 1 skill that a role of that
field **requires**; only recommendable courses count (the same set the roadmap uses). `relevance` = how many
distinct field skills it teaches. Order: relevance ↓, free first, Hindi available first, English title.

Jobs use a "safe mix": **counts** come from `job_post_counts` (all sources, numbers only); **listed postings**
come from `job_listings`, which only holds reuse-friendly sources (government NCS, employer career pages /
ATS APIs) — job-board ads are never shown, only counted. Instead, `searchLinks` point to job-search pages
(NCS, Indeed, Naukri, Google jobs) for the role + city, from `coursedigi_backend/recommender/job_search_links.yaml`.

| Endpoint | Response (camelCase) |
|---|---|
| `GET /fields` | `[{id, title: Bilingual, courseCount, freeCount, roleCount}]` in roles.yaml order |
| `GET /fields/{fieldId}/courses?free=true\|false&lang=hi\|en&device=phone&limit=50&offset=0` | `{field: {id, title}, total, courses: [Course & {relevance: int, skills: Bilingual[]}]}` — a roadmap `Course`, except `skills` = names of the field skills it teaches (most-wanted first, ≤ 5). `free=false` = paid only. Unknown field → 404 `not_found` |
| `GET /jobs?city=&role=&field=&limit=20&offset=0` | `{total, windowDays: 30, asOf: "YYYY-MM-DD", jobs: [JobListing], searchLinks: [SearchLink]}`. `total` = posts in the window (counts); `jobs` = listable postings, newest first (limit/offset page these); `searchLinks` only when `city` and `role` or `field` are given, else `[]`. All filters optional; unknown id → 404 |
| `GET /jobs/cities` | `[{cityId, name: Bilingual, count}]`, cities with ≥ 1 post (counts) in the window, most first |

`JobListing` = `{id, title, company|null, locality|null, cityId, cityName: Bilingual, salaryText|null,
experienceText|null, employmentType|null, date: "YYYY-MM-DD", dateKind: "posted"|"seen", daysAgo, url,
sourceDomain, roleId, roleTitle: Bilingual, sourceKind: "official"|"employer", sourceName|null}`.
`SearchLink` = `{site, label: Bilingual, url}`. A date = posted date, else the date the scraper first saw the
post; only dates ≥ today − 30 days (server date) count. Roadmap `roles[]` items also carry `jobsCount` (posts
for the role in the learner's city; if 0 and `relocation` is `state`/`india`, the same state; then, for
`india`, anywhere), `recentJobs` (≤ 3 listable postings from that same area) and `searchLinks` (learner's city).
The search phrase is the role's `search_phrase` in roles.yaml, else its English title without brackets and
before " / " (a field: its English name before "(", "," or " / ").

### Learn a skill (back-end addition)

One skill, an ordered course path from the learner's level to a chosen depth. Algorithm: `recommender/skill_path.py`
and [RECOMMENDER.md](RECOMMENDER.md) "Learn a skill". Answers only — no personal data.

| Endpoint | Response (camelCase) |
|---|---|
| `GET /skills/catalog` | `{groups: [{id, title: Bilingual, skills: [{id, label: Bilingual, courseCount, freeCount, hindiCount}]}]}` — only skills with ≥ 1 recommendable course; skills by `courseCount` ↓; groups in skills.yaml `skill_groups` order, empty groups left out; skills without a (known) `group` under `{id: "other", title: "Other skills" / "अन्य स्किल"}` (last) |
| `POST /skill-roadmap/preview` `{skillId, answers: {level: none\|some\|confident, goal: basics\|confident\|certificate, device: phone\|shared_computer\|own_computer, language?: hi\|en\|any (any), hours?: lt5\|5to10\|10to20\|20plus (5to10), budget?: 0\|1000\|5000\|more (0)}}` | `{kind: "skill", skill: {id, label, group: {id, title}}, steps: [RoadmapStep & {depth: basic\|intermediate\|advanced}], totalWeeks, totalCostInr, weeklyHours, notes: Bilingual[], canDo: Bilingual[], prereqsAdded: Bilingual[], usedInRoles: [{roleId, title}], goalReached: boolean}`. Unknown skill or one without a recommendable course → 404 `not_found`; bad answers → 422 `validation` |

Interactive docs: `http://localhost:8000/docs`. Errors are always `{"code": ApiErrorCode, "message"}`:
`validation` (422: bad/missing answers, unknown `cityId`), `not_found` (404), `server` (500/503). Every other
endpoint in the web README table (auth, `/me`, progress, outcome, consent, `GET /roadmap`) answers
**501** `{"code":"server","message":"not implemented in v1"}` — they are listed in `/docs` so the contract
stays visible.

One-off roadmap from the command line: `coursedigi-backend recommend answers.json [--role accounts_assistant]`.

## Environment variables

| Variable | Default | Used for |
|---|---|---|
| `DATABASE_URL` | `mysql+pymysql://coursedigi:coursedigi@127.0.0.1:3306/coursedigi?charset=utf8mb4` | everything |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:4173` (+ `127.0.0.1` variants) | API |
| `COURSEDIGI_SKILLS_YAML` / `COURSEDIGI_ROLES_YAML` | `shared/taxonomy/…` | loaders |
| `COURSEDIGI_CITIES_JSON` | `shared/reference/cities.json` | loaders |
| `COURSEDIGI_CURATED_DIR` | `shared/curated` (dir of `*.yaml`, or one file) | loaders |
| `COURSEDIGI_EXPORTS_DIR` | `scraper/exports` | loaders |
| `COURSEDIGI_JOB_LISTINGS_CSV` | `<exports dir>/job_listings.csv` | `load jobs` / `load all` |
| `COURSEDIGI_JOB_POST_COUNTS_CSV` | `<exports dir>/job_post_counts.csv` | `load jobs` / `load all` |
| `COURSEDIGI_LISTABLE_SOURCES` | `ncs,schema_org,greenhouse,lever,ashby` | sources whose postings `load jobs` accepts into `job_listings` |
| `COURSEDIGI_JOB_SEARCH_LINKS` | `coursedigi_backend/recommender/job_search_links.yaml` | external job-search link templates |
| `COURSEDIGI_IMPLIED_SKILLS` | `coursedigi_backend/recommender/implied_skills.yaml` | rules for skills implied by answers |
| `COURSEDIGI_RECS_CONFIG` | – | JSON overrides for recommender knobs ([RECOMMENDER.md](RECOMMENDER.md#configuration)) |
| `ADMIN_ALLOWED_ORIGINS` | `http://localhost:5174,http://127.0.0.1:5174` | origins allowed to call `/admin/api` with credentials |
| `ADMIN_COOKIE_SECURE` | `true` | `Secure` flag on the admin session cookie; set `false` only for local http |
| `COURSEDIGI_TEST_MYSQL_URL` | – | opt-in MySQL test (wipes that database) |

See `.env.example`.

## Connecting the web app (hybrid mode)

```bash
.venv/bin/coursedigi-backend serve                                   # :8000
cd ../web && VITE_RECS_API_BASE_URL=http://127.0.0.1:8000 npm run dev # :5173
```

Skills checklist, city search, roles and roadmaps then come from this back end; login, consent, progress and
settings stay on the web app's in-browser mock (demo OTP `123456`). Details and caveats: `web/README.md`
"Hybrid mode".

## Tests

```bash
.venv/bin/python -m pytest -q                      # SQLite in-memory, no network, ~15 s
COURSEDIGI_TEST_MYSQL_URL='mysql+pymysql://coursedigi:coursedigi@127.0.0.1:3306/coursedigi_test?charset=utf8mb4' \
  .venv/bin/python -m pytest -q tests/test_mysql.py  # real MySQL: migrate, load twice, recommend, downgrade
```

| File | Covers |
|---|---|
| `test_loader.py` | counts, idempotency, curated/web/scraped precedence, bad-row skip, deactivation, prune, cycle guard, Alembic on SQLite |
| `test_recommender.py` | eligibility (qualification, subject, teaching qual, English stretch/exclude, device), budget/language/device filters, free-first + whyPaid + freeAlternative, prerequisites + topological order, weeks math, determinism, overqualification, trade / branch (boost, reason, implied skills, ignored when stale) |
| `test_demand.py` | demand text, relocation widening city → state → India, thin/no-data fallbacks, demanded skills in the gap |
| `test_api.py` | every endpoint via TestClient; responses validated against the interfaces parsed from `web/src/api/types.ts` (`tests/ts_shapes.py`); `AnswersIn` keys = TS `Answers` keys, unknown `trade` ignored, errors, 501 stubs, CORS, cache reload |
| `test_admin.py` | admin area: scrypt hashing, CLI (`--password-env`, prompts), login / generic errors / lockout / per-IP limit, session idle + absolute expiry, logout revokes, CSRF header, admin vs learner CORS, security headers, every endpoint 401 without a session, PATCH validation + audit + overrides surviving `load courses`, YAML export validated by `shared/validate.py`, recommender debug (learner output unchanged) |
| `test_shared_data.py` | smoke over the real `shared/` files + personas incl. ITI electrician / diploma mechanical trade checks (skipped until those files exist) |
| `test_mysql.py` | opt-in, real MySQL 8 (incl. admin login, edit and reload) |

Fixtures (`tests/fixtures/`) are a small self-contained taxonomy/courses/cities/demand set with deliberate bad
rows; unit tests never read `shared/`.

## Admin area

A password-protected admin API under `/admin/api` backs the separate admin web app in [`../admin/`](../admin/README.md)
(dashboard, course editing, recommender tester, demand coverage, audit log). Code: `coursedigi_backend/admin/`.

```bash
.venv/bin/coursedigi-backend db upgrade                                  # creates the 0007 admin tables
.venv/bin/coursedigi-backend admin create-user --username AdminVardaan   # prompts twice for the password (min 12 chars)
.venv/bin/coursedigi-backend admin list-users
.venv/bin/coursedigi-backend admin set-password --username AdminVardaan  # also clears lockout + signs out everywhere
.venv/bin/coursedigi-backend admin revoke-sessions --username AdminVardaan
.venv/bin/coursedigi-backend admin unlock --username AdminVardaan
ADMIN_COOKIE_SECURE=false .venv/bin/coursedigi-backend serve             # local http only; keep the default (true) behind HTTPS
```

Passwords are never accepted as a command-line flag; `--password-env VAR` (read from an environment variable)
exists for automation. Endpoints (all but login need the `cd_admin` session cookie; every non-GET request needs
the header `X-CourseDigi-Admin: 1`):

| Endpoint | |
|---|---|
| `POST /admin/api/login` · `POST /logout` · `GET /me` | session cookie (HttpOnly, SameSite=Strict, Path=/admin/api, 8 h idle / 24 h absolute), lockout after 5 failures, 10 attempts / 15 min per IP |
| `GET /admin/api/meta` · `GET /cities?q=` | enums, skills, fields, roles, answer options; city search for the tester |
| `GET /admin/api/overview` | course / taxonomy / demand / data-load / user-table counts + "needs attention" lists |
| `GET /admin/api/courses?q=&provider=&field=&status=&mode=&page=&page_size=` | search + filters (`status`: incomplete, unverified, paid, free, hindi, inactive, overridden) |
| `GET /admin/api/courses/{id}` · `PATCH` · `DELETE …/override` | full record + override + audit; validated edit (422 with field errors); stop re-applying an override |
| `GET /admin/api/overrides/export` | YAML of every edited course's final record (CONTRACT §3) for pasting into `shared/curated/` |
| `POST /admin/api/recommend/debug {answers, roleId?}` | the normal Roadmap + per-role score components, excluded roles with reasons, implied skills, plan trace |
| `GET /admin/api/demand` | per city: role coverage, postings, top-5 skills, job-portal counts (`scraper/exports/portal_counts.csv` if present) |
| `GET /admin/api/users/summary` · `GET /admin/api/audit?limit=` | placeholder aggregates (`placeholder: true`); audit trail |

**Overrides:** an admin edit updates the live `courses` row, is stored in `course_overrides`, audited, and
re-applied at the end of every `load courses` / `load all` (a `course_overrides` line in the load report;
overrides for course ids that no longer exist are kept and reported). The recommender snapshot refreshes at once.
To make edits permanent, use the YAML export and paste the records into the curated file they came from.
The recommender tester uses an optional `debug` collector in `recommend()`; learner output is identical
with or without it. Security model and caveats: [admin/README.md](../admin/README.md#security-model).

## Examples

`coursedigi-backend examples` writes roadmaps for five personas to `examples/` (plus `_summary.json`), using
in-memory SQLite: the real `shared/` data when it is present and loads, else the test fixtures (recorded as
`dataSource` in every file).
