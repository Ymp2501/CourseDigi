# CourseDigi

CourseDigi gives low-income Indian job-seekers a personalised roadmap of courses
toward realistic, entry-level jobs, based on what employers in their city ask for.

| Folder | What it is | Docs |
|---|---|---|
| [`web/`](web/) | Mobile-first React + Vite + TypeScript front end (Hindi default, English switchable), running on mock data behind one API module | [README](web/README.md) · [DEVIATIONS](web/DEVIATIONS.md) |
| [`scraper/`](scraper/) | Python pipeline (httpx, pydantic, DuckDB): job postings + course catalogues (incl. opt-in Firecrawl), skill tagging, demand exports | [README](scraper/README.md) · [DATA_NOTES](scraper/DATA_NOTES.md) |
| [`shared/`](shared/) | Data contract, skill taxonomy (160 skills), 75 roles in 24 fields, 421 curated courses, 246 cities, `validate.py` | [CONTRACT](shared/CONTRACT.md) · [README](shared/README.md) |
| [`backend/`](backend/) | FastAPI + MySQL (SQLAlchemy/Alembic) app database, loaders, rule-based recommender | [README](backend/README.md) · [RECOMMENDER](backend/RECOMMENDER.md) |
| [`admin/`](admin/) | Password-protected admin web app (React + Vite + TS) on the back end's `/admin/api`: dashboard, course fixes (overrides survive reloads, YAML export), recommender tester, demand coverage, audit log | [README](admin/README.md) |

## Quick start

```bash
# Front end
cd web && npm install && npm run dev        # no sign-in: data stays on the device

# Scraper
cd scraper && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/coursedigi-scraper --help

# Shared data check
scraper/.venv/bin/python shared/validate.py

# Back end (see backend/README.md for MySQL via docker-compose)
cd backend && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/coursedigi-backend db upgrade && .venv/bin/coursedigi-backend load all
.venv/bin/coursedigi-backend serve        # then run web with VITE_RECS_API_BASE_URL=http://localhost:8000

# Admin app (see admin/README.md): create an account once, then
cd backend && .venv/bin/coursedigi-backend admin create-user --username <name>   # prompts for the password
ADMIN_COOKIE_SECURE=false .venv/bin/coursedigi-backend serve                      # local http only
cd admin && npm install && npm run dev                                           # http://localhost:5174
```

Data flow: `scraper` (DuckDB) → `exports/*.csv|jsonl` + `shared/*.yaml` → `backend load` → MySQL → recommender API → `web`.

Out of scope for v1: real authentication, the recommendation engine, SMS/WhatsApp
reminders, analytics, deployment, skill extraction.

## Deploying

Free setup (Vercel for the website + Render for the API; admin stays on your laptop), step by step: **[DEPLOY.md](DEPLOY.md)**.

### Learner site on Vercel

`vercel.json` at the repo root builds `web/` (`npm ci && npm run build` in `web/`, output `web/dist`),
so the Vercel project needs **no** Root Directory or framework settings. The deployed site runs on the
built-in mock data. To use the real recommender, deploy `backend/` somewhere that runs Python + MySQL
(not Vercel) and set `VITE_RECS_API_BASE_URL` in the Vercel project's Environment Variables, then redeploy.
The admin app (`admin/`) is intentionally not deployed with it.
