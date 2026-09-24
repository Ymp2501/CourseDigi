# CourseDigi

CourseDigi gives low-income Indian job-seekers a personalised roadmap of courses
toward realistic entry-level jobs, based on what employers in their city ask for.

| Folder | What it is | Docs |
|---|---|---|
| [`web/`](web/) | Mobile-first React + Vite + TypeScript front end (Hindi default, English switchable), running on mock data behind one API module | [README](web/README.md) · [DEVIATIONS](web/DEVIATIONS.md) |
| [`scraper/`](scraper/) | Python job-posting collection pipeline (httpx, pydantic, DuckDB) with CLI `collect / parse / dedupe / stats / export` | [README](scraper/README.md) · [DATA_NOTES](scraper/DATA_NOTES.md) |

## Quick start

```bash
# Front end
cd web && npm install && npm run dev        # demo OTP is 123456

# Scraper
cd scraper && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/coursedigi-scraper --help
```

Out of scope for v1: real authentication, the recommendation engine, SMS/WhatsApp
reminders, analytics, deployment, skill extraction.
