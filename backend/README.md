# CourseDigi back end (v1): data store + recommender API

Python 3.11 · FastAPI · SQLAlchemy 2.0 · MySQL 8 (PyMySQL) · Alembic · pydantic v2 · typer.

```
shared/taxonomy/*.yaml, shared/reference/cities.json, shared/curated/*.yaml   (hand-maintained)
scraper/exports/courses.jsonl, skill_demand.csv, role_demand.csv              (scraper, DuckDB -> files)
        │  coursedigi-backend load …   (idempotent upserts, bad rows logged + skipped, audit in data_loads)
        ▼
      MySQL 8 ──► in-memory Snapshot (reloaded when data_loads changes) ──► rule-based recommender
        ▼
FastAPI: GET /config/skills · GET /cities?q= · GET /cities/{id} · GET /roles · POST /roadmap/preview · GET /health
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

Migrations live in `coursedigi_backend/migrations/versions/` (`0001` initial schema, `0002` `courses.mode`, `0003` `roles.preferred_subjects` + `roles.min_training_hours`, `0004` `roles.preferred_trades`, `0005` `role_coverage` table, `0006` `roles.max_training_hours` + `courses.schedule_hours_per_week`). After changing `models.py`:
`DATABASE_URL=… .venv/bin/alembic revision --autogenerate -m "…"` (from `backend/`), then review the file —
keep `server_default=sa.func.now()` (not `text('now()')`) so it also runs on SQLite.

### Tables

| Table | Contents |
|---|---|
| `fields`, `skills`, `skill_prerequisites` | skill taxonomy (skills.yaml); `skills.onboarding` feeds `/config/skills` |
| `roles`, `role_skills` (required/nice), `role_keywords` | roles.yaml |
| `courses`, `course_skills`, `course_prerequisites`, `course_fields` | every CONTRACT §3 field (+ `mode`); bilingual text as `*_en`/`*_hi`; `url_normalized` + `url_hash`; `origin` (source file); `is_complete` (= recommendable); `active` |
| `cities` | cities.json (`aliases` JSON) |
| `skill_demand`, `role_demand` | scraper exports (one row per city+role(+skill), latest window) |
| `role_coverage` | which roles were searched in each city (`sampled`, `postings_found`; migration `0005`). Absent file = every role in a city with data counts as searched |
| `data_loads` | audit of every file loaded: kind, path, sha256, rows read/loaded/skipped, warnings |
| `users`, `user_answers`, `course_progress`, `outcomes` | **placeholders** matching the web types; nothing reads or writes them in v1 (auth is out of scope) |

Rows that disappear from an input file are **deactivated** (`active = false`), never deleted, because other
tables (demand, progress) may point at them. Demand exports are complete snapshots, so rows missing from a
new export are deleted (`--no-prune` keeps them).

## Loading data

```bash
.venv/bin/coursedigi-backend load all          # taxonomy -> cities -> courses -> demand, one transaction
.venv/bin/coursedigi-backend load taxonomy     # skills.yaml + roles.yaml
.venv/bin/coursedigi-backend load cities
.venv/bin/coursedigi-backend load courses      # shared/curated/*.yaml + scraper/exports/courses.jsonl (if present)
.venv/bin/coursedigi-backend load demand       # skill_demand.csv + role_demand.csv + role_coverage.csv (each if present)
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

Typical refresh after a scraper run: `load courses && load demand` (the API picks up the change on the next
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
| `COURSEDIGI_IMPLIED_SKILLS` | `coursedigi_backend/recommender/implied_skills.yaml` | rules for skills implied by answers |
| `COURSEDIGI_RECS_CONFIG` | – | JSON overrides for recommender knobs ([RECOMMENDER.md](RECOMMENDER.md#configuration)) |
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
| `test_shared_data.py` | smoke over the real `shared/` files + personas incl. ITI electrician / diploma mechanical trade checks (skipped until those files exist) |
| `test_mysql.py` | opt-in, real MySQL 8 |

Fixtures (`tests/fixtures/`) are a small self-contained taxonomy/courses/cities/demand set with deliberate bad
rows; unit tests never read `shared/`.

## Examples

`coursedigi-backend examples` writes roadmaps for five personas to `examples/` (plus `_summary.json`), using
in-memory SQLite: the real `shared/` data when it is present and loads, else the test fixtures (recorded as
`dataSource` in every file).
