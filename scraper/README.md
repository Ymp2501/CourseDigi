# CourseDigi scraper

Collects **entry-level job postings** (0–2 years) for **Jaipur and Lucknow** in four role
families (IT support, manual QA, data entry, customer support) and stores them as a clean
DuckDB dataset. Later CourseDigi stages will read this dataset to learn what employers ask for.
This package only collects, cleans and deduplicates postings. Skill extraction,
recommendations and the web UI live elsewhere.

```
fetch ──► raw_responses ──► parse ──► postings ──► dedupe ──► export (CSV + Parquet)
         (every response,            (normalised,   (canonical_id
          stored before parsing)      filtered)      links copies)
```

See [DATA_NOTES.md](DATA_NOTES.md) for which sources are used, which are disabled and why,
and the known gaps in the data.

## Setup

Requires Python 3.11+.

```bash
cd scraper
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

Before collecting anything, open `config.yaml` and set `http.contact_email` to a real
address. It goes into the User-Agent so site operators can contact you.

## Commands

Run all commands from `scraper/`. Global options go **before** the command name:
`--config/-c PATH` (default `config.yaml`), `--db PATH` (overrides `db_path`), `--log-level`.
Logs are JSON lines on stderr. Command results are printed to stdout.

| Command | What it does |
|---|---|
| `coursedigi-scraper sources` | Lists every adapter, whether it is enabled, and whether its ToS restricts scraping. |
| `coursedigi-scraper collect` | Fetches the enabled sources and stores each raw response. It does not parse. |
| `coursedigi-scraper parse` | Rebuilds `postings` from `raw_responses`, then runs dedupe. Safe to re-run. |
| `coursedigi-scraper dedupe` | Recomputes `canonical_id` (the near-duplicate links). |
| `coursedigi-scraper stats` | Counts by source, city, role family and language, field coverage, duplicate rate, and the status of each source in the last run. |
| `coursedigi-scraper export` | Writes canonical postings to `data/exports/postings.csv` and `.parquet`. |
| `coursedigi-scraper import-raw` | Stores a saved response file as a raw response, for offline work. |

### collect

```bash
coursedigi-scraper collect                          # all enabled sources
coursedigi-scraper collect --source lever --source ashby
coursedigi-scraper collect --source ncs --city Lucknow --limit 5
coursedigi-scraper collect --dry-run                # print the URLs it would fetch; no network, no writes
```

* `--limit N` caps the number of responses stored per source.
* `--city` limits query-based sources (NCS, Naukri, ...) to one city. Board sources
  (Greenhouse/Lever/Ashby) always fetch whole boards and filter by city at parse time.
* A source that is blocked (HTTP 401/403/407/429, or a captcha/challenge page), that robots.txt
  disallows, or that fails `max_consecutive_failures` times in a row is logged in `source_runs`
  and skipped. The run then moves on to the next source.
* Disabled sources are not run, even if you name them with `--source`. For the ToS-restricted
  ones, the only way to turn them on is `enabled: true` in the config.

### parse / dedupe / stats / export

```bash
coursedigi-scraper parse                 # upsert postings from all raw responses (+ dedupe)
coursedigi-scraper parse --source ncs    # only re-parse one source
coursedigi-scraper parse --rebuild       # delete postings first (use after changing filters)
coursedigi-scraper dedupe --threshold 0.5
coursedigi-scraper stats                 # or: stats --json
coursedigi-scraper export --out data/exports
```

Parsing uses only the stored `raw_responses` rows, so you can improve a parser and re-run
`parse` without fetching anything again. Posting ids are deterministic
(`sha256(source | source job id or URL)`), so re-running gives the same rows.

### Working offline with saved pages

```bash
coursedigi-scraper import-raw -s greenhouse -f tests/fixtures/greenhouse_board.json \
    --url "https://boards-api.greenhouse.io/v1/boards/phonepe/jobs?content=true"
coursedigi-scraper parse && coursedigi-scraper stats
```

## Data model

**`raw_responses`**: one row per HTTP response, stored before any parsing:
`id` (hash of source + url + content hash), `source`, `url`, `fetched_at` (UTC), `status`,
`content_type`, `body`, `content_hash` (sha256 of body), `query`, `city`, `run_id`.
Board sources store the board token in `query`. If the same response is fetched again, it is not stored a second time.

**`postings`**: one row per job per source. Columns are the `JobPosting` model in
`coursedigi_scraper/models.py`:

| column | notes |
|---|---|
| `id`, `canonical_id` | `canonical_id == id` for canonical rows; duplicates point at their canonical |
| `source`, `source_job_id`, `source_url`, `raw_id`, `raw_hash` | provenance, linking back to `raw_responses` |
| `fetched_at`, `first_seen_at`, `posted_at` | UTC. `fetched_at` is the latest fetch, `first_seen_at` the earliest |
| `title_raw`, `title_normalised` | normalised = lower-case, no brackets/city names/"urgent hiring" |
| `company`, `city`, `state`, `locality`, `location_raw`, `remote_flag` | `city` is null for remote postings outside the target cities |
| `experience_min/max` (years), `experience_raw`, `experience_unknown` | see parsing rules below |
| `salary_min/max` (INR), `salary_period` (`month`/`year`/`day`/`hour`), `salary_raw` | never converted between periods |
| `education_raw`, `employment_type` | as given, or a sentence taken from the description |
| `description_text` | HTML stripped and whitespace normalised. Devanagari is kept exactly as written |
| `language_detected` | `en` / `hi` / `mixed`, from the ratio of Devanagari to Latin letters |
| `role_family_guess` | first role family whose keyword appears in the title |

Extra fields beyond the original spec: `source_job_id`, `first_seen_at`, `location_raw`,
`experience_unknown`, `raw_id`.

**`source_runs`**: one row per source per `collect` run, with the status
(`ok`, `blocked`, `failed`, `robots_disallowed`, `disabled` or `dry_run`) and the request and new/duplicate counts.

The export adds `duplicate_count` and `seen_on_sources` columns.

### Parsing rules (`coursedigi_scraper/parsing.py`)

* Salary: handles `2–5 LPA`, `2-5 Lacs P.A.`, `₹15,000/month`, `Rs. 12,000 - 18,000 per month`,
  `15k-20k`, `₹ 3,00,000 - 4,50,000 a year`, `₹3L – ₹5L`, `Up to 20,000 per month`, en/em dashes, "to",
  lakh/lac/LPA/CTC/k. When the ad writes "lakh" or "LPA" and gives no other period, the period is `year`. Otherwise the period is only
  set when the text states it (`15k-20k` gives amounts with period null). "Not disclosed",
  foreign currency, more than two numbers, and conflicting periods all give null amounts.
* Experience: handles `Fresher` (0–0), `Freshers can apply` (0–null), `0-1 Yrs`, `1+ years` (1–null),
  `6 months` (0.5–null), `Up to 2 years` (null–2), and Hindi `वर्ष/साल/महीने`. If the source
  has no experience field, the first phrase like "0-2 years of experience" in the description
  is used, and `experience_raw` holds that phrase.
* Filters, applied at parse time (the raw rows are always kept): target city (or remote), a matched role
  family, `experience_min <= 2`, and no excluded title words (senior, manager, lead, ...).
  Postings with unknown experience are kept, with `experience_unknown = true`.

### Dedupe rule (`coursedigi_scraper/dedupe.py`)

1. Group postings by (normalised title, normalised company, city).
2. Within a group, two postings are duplicates when the Jaccard similarity of their description
   3-word shingles is at least `dedupe.similarity_threshold` (0.6 by default). Two postings that both have no description also count as duplicates.
3. The canonical posting is the **richest** record, meaning the one with the most filled key fields. Ties go to the one
   **seen first** (`first_seen_at`), then to the lower id.

## Config reference (`config.yaml`)

| key | meaning |
|---|---|
| `db_path`, `export_dir` | DuckDB file (default `data/coursedigi.duckdb`) and export folder. `data/` is gitignored |
| `http.contact_email`, `http.user_agent` | Honest User-Agent. `{contact_email}` is substituted into it |
| `http.respect_robots` | Check robots.txt before fetching (default `true`). An unreadable robots.txt (5xx, 401/403) is treated as "disallow". A missing one (404) means everything is allowed |
| `http.min_delay_seconds`, `max_delay_seconds` | Random delay between two requests to the same host (default 3–5 s) |
| `http.per_host_delay` | Per-host `[min, max]` override |
| `http.max_retries`, `backoff_base_seconds`, `backoff_max_seconds` | Retries on 429/5xx/network errors. The wait is `base * 2^attempt` plus jitter, or `Retry-After` when the server sends it |
| `http.max_consecutive_failures` | Give up on a source for this run after this many failures in a row |
| `cities[]` | `name`, `state`, `aliases` (Latin and Devanagari spellings) |
| `role_families.<name>.keywords` | Matched against job titles (word boundaries for Latin script) |
| `role_families.<name>.search_queries` | Search terms that query-based sources type into the site's search |
| `filters.*` | `max_experience_years`, `require_target_city`, `include_remote`, `require_role_family`, `exclude_title_keywords` |
| `dedupe.similarity_threshold`, `dedupe.shingle_size` | Near-duplicate settings |
| `sources.<name>.enabled` | On/off switch. Other keys are specific to each source (see below) |

Per-source keys: `greenhouse.boards` / `ashby.boards` / `lever.companies` take a list of `{token, company}`.
`ncs` takes `search_url` (with `{query}`, `{city}` and optional `{page}`), `max_pages` and an optional `selectors` map.
`schema_org` takes `pages: [{url, company, follow_links_matching}]` and `max_links_per_page`.
naukri/indeed/shine/apna take `max_pages`.

The Greenhouse/Lever/Ashby tokens in `config.yaml` are **examples to verify**. Open
`https://boards.greenhouse.io/<token>`, `https://jobs.lever.co/<token>` or
`https://jobs.ashbyhq.com/<token>` to check that each one exists and lists India jobs. A wrong token
returns 404, which is logged and skipped.

## Adding a new source

1. **Create `coursedigi_scraper/sources/mysource.py`** with a `SourceAdapter` subclass:

   ```python
   from urllib.parse import quote_plus

   from ..models import JobPosting, RawResponse
   from .base import PostingFields, SourceAdapter


   class MySourceAdapter(SourceAdapter):
       name = "mysource"        # the key used in config.yaml
       query_based = True       # searched once per (search query x city); False = fetch once

       def search(self, query, city):
           url = f"https://jobs.example.in/api/search?q={quote_plus(query)}&city={quote_plus(city)}"
           raw = self.fetch(url, query=query, city=city)   # polite fetch: robots, rate limit, retries
           if raw is not None:                             # None in --dry-run
               yield raw                                   # the pipeline stores it BEFORE parsing

       def parse(self, raw: RawResponse) -> list[JobPosting]:
           if raw.status != 200:
               return []

           def extract(job: dict) -> PostingFields:
               return PostingFields(
                   title=job["title"],
                   source_job_id=str(job["id"]),
                   source_url=job.get("url"),
                   company=job.get("company"),
                   locations=[job.get("location") or ""],
                   description=job.get("description_html"),
                   posted_at=job.get("posted"),
                   salary_raw=job.get("salary"),          # parsed by parsing.parse_salary
                   experience_raw=job.get("experience"),  # parsed by parsing.parse_experience
                   experience_is_field=True,
               )

           # build_many handles each posting on its own: a bad one is logged and skipped.
           return self.build_many(raw, self.load_json(raw)["jobs"], extract)
   ```

   `make_posting` (called by `build_many`) does the shared work: city and locality
   matching, salary and experience parsing, HTML→text, language detection, role family, and ids.
   Override `plan()` when the source is neither "one request" nor "query × city".
2. **Register it** in `coursedigi_scraper/sources/__init__.py` (`REGISTRY`).
3. **Add config**: `sources: {mysource: {enabled: true}}`. If the site's ToS restrict
   scraping, set `tos_restricted = True` on the class, keep `enabled: false`, and put a warning
   in the module docstring, the config and DATA_NOTES.md.
4. **Add a fixture** in `tests/fixtures/`, using a realistic saved or hand-made response, and a test in
   `tests/test_sources.py` that parses it and checks the important fields.
5. Run `pytest`, then `coursedigi-scraper collect --source mysource --limit 1` followed by `parse` and `stats`.

## Tests

```bash
pytest -q
```

The tests make no network calls. Fetcher, robots and rate-limit tests use `httpx.MockTransport`
and a fake clock. Every source parser is tested against the fixtures in `tests/fixtures/`,
which include Devanagari postings. The pipeline tests run collect → parse (twice, to check
idempotency) → dedupe → stats → export against a temporary DuckDB file.

## Layout

```
coursedigi_scraper/
  cli.py          typer CLI
  config.py       pydantic config models
  models.py       RawResponse, JobPosting
  fetcher.py      rate limiter, robots cache, retrying fetcher
  parsing.py      salary / experience / text / language / date parsing
  pipeline.py     collect + parse + filters
  dedupe.py       near-duplicate linking
  reporting.py    stats + export
  db.py           DuckDB schema and queries
  logging_setup.py JSON logging
  sources/        one module per source + base interface + registry
tests/            pytest suite and fixtures
```
