# CourseDigi scraper

Collects **entry-level job postings** (0–2 years) for **Jaipur and Lucknow** in four role
families (IT support, manual QA, data entry, customer support) and stores them as a clean
DuckDB dataset. Later CourseDigi stages will read this dataset to learn what employers ask for.
It also collects a **targeted course catalogue** (free/low-cost entry-level courses from
Microsoft Learn, SWAYAM, NPTEL, Skill India Digital Hub, NIELIT, IBM SkillsBuild, Google
Skillshop, Great Learning, TCS iON, Infosys Springboard; Coursera/edX/Udemy opt-in only),
**tags postings and courses with skill ids** from `shared/taxonomy/`, and writes the
exports defined in [`shared/CONTRACT.md`](../shared/CONTRACT.md). Recommendations and the web UI live elsewhere.

```
jobs:     fetch ──► raw_responses ──► parse ──► postings ──► dedupe ─┐
courses:  fetch ──► course_raw_responses ──► courses parse ──► courses ─┤
                                                                         ├─► tag ──► export
shared/taxonomy/skills.yaml + roles.yaml ───────────────────────────────┘     │
                                                                               ├─ data/exports/postings.csv|.parquet
shared/reference/cities.json ─────────────────────────────────────────────────►├─ exports/skill_demand.csv, role_demand.csv, role_coverage.csv
                                                                               └─ exports/courses.jsonl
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
| `coursedigi-scraper export` | Writes canonical postings to `data/exports/postings.csv` and `.parquet`, **and** the CONTRACT.md files `exports/skill_demand.csv`, `exports/role_demand.csv`, `exports/role_coverage.csv`, `exports/courses.jsonl` (`--no-contract` to skip them). |
| `coursedigi-scraper import-raw` | Stores a saved response file as a raw response, for offline work. |
| `coursedigi-scraper import-firecrawl-seed [DIR ...]` | Stores Firecrawl / web-search job seed files as raw responses (default: `seed/firecrawl_jobs/` **and** `seed/parallel_jobs/`; dirs or glob patterns accepted). Parallel files with an `extracted` block become source `parallel_jobs`, the rest `firecrawl_jobs`. Portal counts go to the `portal_counts` table. Idempotent. See "Firecrawl job collection". |
| `coursedigi-scraper import-apify-seed [DIR ...]` | Stores Apify actor-run seed files (`seed/apify_jobs/`, Indeed / Naukri / NCS) as raw responses (source `apify_jobs`); `parse` turns them into postings with source `indeed` / `naukri` / `ncs`. Idempotent. See "Apify job seed". |
| `coursedigi-scraper tag` | Tags postings and courses with skill ids and assigns a role to each posting. Rebuilds the tag tables, so it is safe to re-run. |
| `coursedigi-scraper courses sources` | Lists course adapters, enabled/opt-in status, missing credentials, and how fragile each one is. |
| `coursedigi-scraper courses collect` | Fetches enabled course sources into `course_raw_responses` (`--source`, `--limit`, `--dry-run`). |
| `coursedigi-scraper courses parse` | Rebuilds `courses` from `course_raw_responses` (`--source`, `--rebuild`). Idempotent. |
| `coursedigi-scraper courses stats` | Courses per source, with cost/hours/language/level coverage and tagged counts, plus the last run's status. |
| `coursedigi-scraper courses export` | Writes `exports/courses.jsonl` only (`--all` / `--tagged-only`, `--out`). |
| `coursedigi-scraper courses import-raw` | Stores a saved course response file, for offline work. |

Typical full run:

```bash
coursedigi-scraper collect && coursedigi-scraper parse          # jobs
coursedigi-scraper courses collect && coursedigi-scraper courses parse
coursedigi-scraper tag                                           # needs shared/taxonomy/*.yaml
coursedigi-scraper export                                        # needs shared/reference/cities.json for demand
```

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

## Apify job seed (Indeed India / Naukri / NCS, import-only)

`seed/apify_jobs/` holds one JSON file per Apify actor run (owner decision 2026-09-29, see DATA_NOTES.md and
`seed/apify_jobs/MANIFEST.md`). The pipeline never calls Apify itself; it only imports these files:

```bash
coursedigi-scraper import-apify-seed                 # default: seed/apify_jobs/ next to config.yaml
coursedigi-scraper import-apify-seed 'path/to/*'     # other directories / glob patterns
coursedigi-scraper parse && coursedigi-scraper tag && coursedigi-scraper export
```

```json
{"format": "coursedigi.apify_jobs.v1", "actor": "valig/naukri-jobs-scraper", "run_id": "...", "fetched_at": "ISO8601",
 "city": "pune", "source": "indeed" | "naukri" | "ncs", "query": "...", "roles": ["electrician", ...],
 "items": [{"source_job_id", "title", "company", "location", "salary_text", "experience_text",
            "employment_type", "posted_at", "job_url"}]}
```

* Each file becomes one raw response with source **`apify_jobs`** (`seed://apify/<board>/<run_id>`, PII-scrubbed body,
  stable hash, so re-importing is a no-op). Files with a wrong `format`, an unknown board or no `items` list are skipped.
* `parse` (`sources/apify_jobs.py`) makes one posting per item with **`source` = the board** (`indeed`, `naukri`,
  `ncs`) and id `<board>|<board job id>`, so the same ad returned by two runs is one posting and the usual listing /
  source-kind rules apply. Items older than `sources.apify_jobs.max_age_days` (30) before `fetched_at` are dropped;
  `location` must name a configured city (the collector writes "(outside the city)" otherwise). Cross-board copies of
  one ad are linked by `dedupe` (same title + company + city, no description).
* `sources.apify_jobs.require_role_family: false` keeps postings of any roles.yaml role (read from the raw's source).
* Role coverage: a run that returned an `items` list marks every role in its `roles` list as `sampled=1`.
* `parse --rebuild --source apify_jobs` removes the board postings built from these raws before re-parsing.

### Refreshing the job data (every 3-4 weeks)

The website's 30-day job window ends on the newest date in the data, but only while that is at most 60 days old
(backend `catalog.MAX_JOBS_DATA_AGE_DAYS`), so re-collect well before then. The 2026-10-26 refresh is the template:

1. `seed/apify_jobs/refresh_2026-10-26.plan.json` lists every run (6 role groups x Indeed + Naukri x 21 cities):
   actor, query, location, roles and filters. Copy it with new file numbers for the next refresh.
2. For each run: start the actor through the Apify MCP tools (`memory: 256`, a `maxTotalChargeUsd` cap), read the
   dataset with only the converter's fields, save it as `{"items": [...]}`, then
   `python tools/apify_to_seed.py PLAN FILE --run RUN_ID --fetched-at ISO --items RAW.json` writes the seed file
   with the same location / salary / PII rules as the earlier hand-made files (see the script's docstring).
   Employers that look like a private person's name are listed as `check:`; drop them with `--drop ID`.
3. `import-apify-seed && parse && tag && export`, copy the exports to `exports/`, and add the runs to MANIFEST.md.
4. Update the home page's built-in numbers: `cd ../backend && .venv/bin/coursedigi-backend site-stats` (writes
   `web/src/data/site-stats.json`; the backend test `test_site_stats.py` fails until you do), then commit it.

## Firecrawl job collection (paid API, disabled by default)

Job boards are where Tier-2 entry-level jobs are actually posted, so there are two ways to get
Firecrawl-extracted postings into the pipeline as source **`firecrawl_jobs`**. Both end in the
normal `parse → dedupe → tag → export` flow and produce `exports/skill_demand.csv` and
`exports/role_demand.csv` (CONTRACT §4). **Read the ToS caveats in DATA_NOTES.md first.**

### 1. Import seed files (no API key needed here)

```bash
coursedigi-scraper import-firecrawl-seed                 # default: seed/firecrawl_jobs/ + seed/parallel_jobs/ (next to config.yaml)
coursedigi-scraper import-firecrawl-seed path/to/dir     # or other directories (searched recursively for *.json)
coursedigi-scraper import-firecrawl-seed 'seed/*_jobs'   # glob patterns work too (quote them)
coursedigi-scraper parse && coursedigi-scraper tag && coursedigi-scraper export
```

One JSON file per tool call:

```json
{"format": "coursedigi.firecrawl_jobs.v1", "tool": "firecrawl_scrape" | "firecrawl_search" | "parallel_web_search",
 "fetched_at": "ISO8601", "city": "jaipur" | "lucknow", "role_hint": "<role id or null>", "query": "... | null",
 "page_url": "... | null", "request": {...}, "response": {...tool JSON...}, "checks": "..."}
```

* Each valid file becomes **one** raw response (raw-first). E-mails and phone numbers are removed from every
  text value first (URL fields untouched). The body is serialised with sorted keys, so the content hash is
  stable and re-importing, or importing a renamed copy, stores nothing new.
  `url` = `page_url` for scrapes, else `seed://<tool>?q=<query>`; `fetched_at` = the file's timestamp.
* Files with bad JSON, a wrong `format`/`tool` or no `response` are skipped and listed in the output.
* `firecrawl_scrape`: postings come from `response.json.postings` (also accepted: `response.data.json.postings`,
  `response.postings`). A `metadata.statusCode` other than 200, or an `{"error": ...}` response, gives no postings.
* `firecrawl_search` / `parallel_web_search`: hits come from `response.web[]`, `response.data.web[]` or `response.results[]`
  (title / url / description or excerpts). A hit becomes a **weak** posting only if it looks like ONE job ad: its URL
  matches the board's job-ad pattern (`/job-listings-`, `/viewjob`, `/job/` ...), or the title reads
  "<title> - <company>" / "<title> at <company>". Listing-style titles ("250+ Telecaller Vacancies in Lucknow") are
  always ignored. Turn this off with `sources.firecrawl_jobs.parse_search_hits: false`.
* `parallel_web_search` **with an `extracted` block** (`seed/parallel_jobs/`, see its MANIFEST.md): stored as source
  **`parallel_jobs`** (import-only adapter, `sources.parallel_jobs`, never fetches). `extracted.postings` are job cards
  the collector copied from the search excerpts, with the same keys as Firecrawl cards. They become real postings
  through the same mapping as below. `job_url` is `<listing url>#<n>` and is kept as `source_url`, but the id is
  `<domain>:h:<hash(title, company, location, salary, experience)>`, so a card repeated on a page, or copied
  from the same page by two searches, is one posting. `extracted.portal_counts` (the portal's own "N jobs"
  headline) is stored in the `portal_counts` table and exported to `exports/portal_counts.csv`
  (`city_id,role_id,domain,count,text,fetched_at`). It is **not** used in the demand CSVs yet and is kept as a
  future signal.
* Role coverage: a seed counts toward `role_coverage.csv` `sampled=1` when its call succeeded. For a Parallel file with
  `extracted` that means "returned a results list", even if it produced 0 postings for the role.

Posting mapping (same rules as every other source, via `make_posting`):

| card field | posting |
|---|---|
| `title`, `company` | `title_raw`, `company` (Devanagari kept) |
| `location` | `location_raw` and city/locality. **A card with no location gets the file's city.** A location that names no target city (e.g. "Prayagraj") gives no city, so the posting is dropped as `not_target_city`. `page_city_for_unmatched_location: true` changes this (risky) |
| `salary_text`, `experience_text`, `education_text` | parsed with `parsing.py` ("₹12,000 - 15,000 a month" → 12000–15000/month, "Fresher" → 0–0, "0-1 Yrs" → 0–1). Nothing is guessed, and "Not disclosed" stays unparsed |
| `snippet` + `skills_listed` | `description_text` = snippet + `"Skills: a, b, c"` |
| `skills_listed` | also kept as a JSON list in `postings.skills_listed`, and tagged separately (below) |
| `posted_text` | `posted_at` ("2 days ago", relative to `fetched_at`) |
| `job_url` | `source_url` (resolved against `page_url`). If it is missing, equals the page URL, or repeats within the page, `source_url` = `page_url#<index>` |
| id | `source_job_id` = `<domain>:<job_url>`, or `h:` + hash(title, company, city) when there is no per-job URL, so ids stay stable across re-imports |

`firecrawl_jobs` sets `require_role_family: false` (a per-source override of `filters.require_role_family`), so
postings for **any** roles.yaml role (electrician, delivery, sales ...) are kept, not only the four
config role families. The seniority/experience/city filters still apply. Postings that `tag` cannot give a roles.yaml
role are left out of the demand export.

**Tagging `skills_listed`.** The skill tags on a card are the best signal. `tag` runs each listed tag through the
same keyword matcher, and a hit gets `tagging.listed_skill_confidence` (0.95). The higher of this and the
title/description confidence is kept.

### 2. Live collection with the adapter

`sources.firecrawl_jobs` (in `config.yaml`) is **disabled** and ToS-restricted. `collect --source firecrawl_jobs` refuses
to run until `enabled: true` is set. Listing pages come first:

1. for each keyword × city × domain (naukri.com, in.indeed.com, apna.co, workindia.in, shine.com, timesjobs.com,
   foundit.in, internshala.com, ncs.gov.in): `POST /v2/search {"query": "site:<domain> <keyword> jobs in <city>",
   "limit": 10, "sources": ["web"]}`;
2. up to `scrape_per_search` (2) on-domain result URLs that match the domain's **listing** pattern (`url_pattern`)
   and that the target's robots.txt allows: `POST /v2/scrape` with a JSON schema for `postings[]` {title, company,
   location, experience_text, salary_text, education_text, skills_listed[], employment_type, posted_text, job_url,
   snippet}, `proxy: "basic"`, `redactPII: true`, `location: {"country": "IN"}`, `onlyMainContent`, `blockAds`,
   `maxAge` (2 days).

Keywords: `keywords` if set (default: 6 entry-level terms). Otherwise `keywords_from: role_families` uses the
role-family search queries, and failing that the first English `job_keywords` entry of each roles.yaml role is used
(optionally only the ids in `roles`). The list is capped by `max_keywords` (6).

**Credits and cost.** Search costs credits. A JSON-mode scrape costs several (the collector's seed scrapes report
`creditsUsed` ≈ 9 per listing page). The defaults are 6 keywords × 2 cities × 9 domains = 108 searches, plus scrapes.
Two caps stop the run: the global `max_requests` (**220** calls) and `max_scrapes_per_domain` (**35**). So one full
run can cost roughly 1,000–1,500 credits. Start with `--dry-run`, then a small `--limit`:

```bash
export FIRECRAWL_API_KEY=fc-...        # without it: zero requests
coursedigi-scraper collect --source firecrawl_jobs --dry-run
coursedigi-scraper collect --source firecrawl_jobs --city Jaipur --limit 5
coursedigi-scraper parse --source firecrawl_jobs && coursedigi-scraper tag && coursedigi-scraper export
```

The course adapter's safety machinery is reused (`assert_safe_job_body` wraps `assert_safe_body`):
* whitelisted body keys only;
* proxy always `basic`;
* no actions/profile/headers/cookies/mobile;
* `redactPII` must be `true`;
* `location` may only be `{"country": "IN"}`;
* only search + single scrape, with no crawl/map/extract/batch/agent;
* the target robots.txt is checked;
* calls are paced ≥ 1 s apart and never retried;
* a domain is dropped on its first blocked/captcha/401/403/429 scrape;
* the whole source stops on an API 401/402/403/429.

Each call and its `creditsUsed` are logged (`firecrawl_jobs_call`). The `collect` summary line shows the totals.
Responses are PII-scrubbed before storage.

## Courses

`courses collect` runs every enabled source in `courses.sources`. Collection is **targeted**:
query-based sources run one search per entry in `courses.search_terms` (the major entry-level
fields: IT support, testing, Excel/data entry, customer service, retail, Tally/GST, banking,
healthcare, teaching, hospitality, logistics, electrician/solar, welding/CNC, EV, plumbing,
mobile repair, beauty, tailoring, digital marketing, design/video, web development,
agriculture, spoken English, computer basics, communication). Microsoft Learn has no text
search, so it uses its own `filters` (product/role) with `level=beginner`. Fixed pages
(`pages:`) are used where a site has no search (NIELIT, Infosys Springboard, TCS iON Career Edge).

The same polite `Fetcher` is used as for jobs (honest UA, robots.txt, per-host spacing with
jitter, backoff, blocked-source handling). Each source is capped at `max_requests` per run
(default `courses.default_max_requests` = 100). A source stops on the first 401/403/407/429,
captcha, or Cloudflare/Incapsula/PerimeterX/DataDome challenge page.

**Opt-in sources** (Coursera, edX, Udemy; `enabled: false` by default, ToS warning in each
module docstring, `config.yaml` and DATA_NOTES.md) only call official JSON APIs, never HTML,
and get stricter rules automatically:

* robots.txt must allow the path, even when `http.respect_robots` is false;
* no retries at all (a 429 is final), and the source stops on the first 401/403/429,
  challenge page, 5xx, or HTML where JSON was expected;
* at least `courses.opt_in_min_delay_seconds` (10 s) between requests to the host; a source
  config can make this slower, never faster;
* at most `max_requests` requests per run (default `courses.opt_in_max_requests` = 50);
* edX and Udemy need your own API credentials (`EDX_CLIENT_ID`/`EDX_CLIENT_SECRET`,
  `UDEMY_CLIENT_ID`/`UDEMY_CLIENT_SECRET`). Without them the adapter makes **zero** requests
  (status `skipped`). Credentials go only into request headers/form data. They are never
  stored in `course_raw_responses` or logged.

### Firecrawl (paid third-party API, disabled by default)

`courses.sources.firecrawl` uses the [Firecrawl](https://www.firecrawl.dev) v2 API to find and
read course pages on the domains listed in `firecrawl.domains` (Coursera, edX, Udemy,
SWAYAM, NPTEL, Skill India Digital Hub, Microsoft Learn, IBM SkillsBuild). For each (domain, term) it runs
`POST /v2/search` with `site:<domain> <term>`. It then scrapes the top `scrape_per_search` (5)
course-looking URLs with `POST /v2/scrape` in JSON mode, using a fixed course schema.
The results go through the same normalisation as every other source (`source: "firecrawl"`).

**Cost warning.** Every call spends Firecrawl credits, and a JSON-mode scrape costs several.
The worst case per run is about `max_requests` (300) calls. The per-domain cap is `max_scrapes_per_domain` (40).
The defaults (8 domains × `max_terms` 10) give 80 searches plus up to 5 scrapes each, and the global cap stops the run at 300. Each
call and the `creditsUsed` it reports are logged, and the run's summary line shows the totals.

To enable it:

1. Create an account at firecrawl.dev and copy your API key (`fc-...`) from the dashboard.
2. `export FIRECRAWL_API_KEY=fc-...`. Without the key the adapter makes **zero** requests. The key is only
   sent as an `Authorization` header and is never stored or logged.
3. Read the Firecrawl caveats in DATA_NOTES.md. The target sites' ToS still apply.
4. Set `courses.sources.firecrawl.enabled: true`, and start small:

```bash
coursedigi-scraper courses collect --source firecrawl --dry-run     # prints the planned searches, no calls
coursedigi-scraper courses collect --source firecrawl --limit 5     # stop after 5 stored responses
coursedigi-scraper courses parse --source firecrawl && coursedigi-scraper courses stats
```

Safety rules enforced in code:
* Only `/v2/search` and `/v2/scrape` are used, never crawl/map/extract/batch/agent.
* Request bodies come from a whitelist and are checked by `assert_safe_body`:
  * `proxy` is always sent as `"basic"`, because Firecrawl's default `"auto"` can escalate to stealth proxies;
  * `stealth`/`enhanced`/`auto`, `actions`, `profile`, `headers`/cookies and `location` are never sent.
* The **target** page's robots.txt is checked before each scrape. An unreachable robots.txt counts as a disallow.
* A domain is dropped for the rest of the run on the first Firecrawl-reported 401/403/407/429, captcha or "blocked" result.
* The whole source stops on an API 401/402/403/429.
* API calls are paced 1–2 s apart (never below 1 s) and never retried.
* Every API response is stored raw (search responses under `https://api.firecrawl.dev/v2/search?q=...`, scrape
  responses under the target page URL, with `{"endpoint", "domain", "term"}` in `query`), so `courses parse` re-runs
  offline for free.

### Normalisation rules (`coursedigi_scraper/courses/normalise.py`)

* **Cost → `cost_inr`**: "Free"/"मुफ़्त"/price 0/`isFree` → 0 with note "Free"; a free audit
  track → 0 with note "Free to audit; a certificate may cost extra". A single INR amount
  (`₹1,499`, `Rs. 590/-`, `INR 2,50,000`, `{449, "INR"}`) → that integer. INR "+ GST" → null
  (the total is not stated), with the listed text in `cost_note`. Any foreign currency → null, with
  "Listed price USD 49 (not converted to INR)". Ranges, bare numbers without a currency, and
  unknown values → null. For platforms whose own policy is that every course is free to learn
  (Microsoft Learn, SWAYAM, NPTEL, IBM SkillsBuild, Google Skillshop, Infosys Springboard), a
  missing price becomes 0 with a note. SWAYAM/NPTEL get "Free to learn; the certificate exam may have a fee".
* **Duration → `total_hours`**: explicit minutes (API field) / 60; "20 hours", "1h 30m",
  "45 minutes", "30 घंटे", ISO `PT4H30M`. "N weeks" × "X hours/week" only when **both are single
  explicit numbers** ("4 weeks, 3 hours/week" → 12). Ranges ("2–3 hrs/week", "2-3 hours"),
  calendar-only durations ("12 weeks", "3 months", ISO days) and per-week hours without a week count → null.
* **Languages**: only from metadata (`locale`, `inLanguage`, `primaryLanguages`, language
  fields/columns). `en*`/English → `en`, `hi*`/Hindi/हिंदी → `hi`. Metadata present but neither → `[]`,
  and no metadata → null. Never guessed from the title's script.
* **Level**: Beginner/Introductory/Basic/Foundation → 1, Intermediate → 2, Advanced → 3. Mixed → the lowest.
  Anything else → null.
* **Recognition**: `courses.recognition_by_provider` (a case-insensitive substring of the
  provider, then of the source name). Unmatched → `courses.default_recognition` (`completion`).
* **Device** is null unless the source states it (none currently do; see DATA_NOTES).
* **Title**: `{en, hi}` both set to the source title (no translation). **Ids**: `<source>_<source id>`,
  snake_case ASCII. A URL used as an id is reduced to its path. Non-ASCII ids are hashed.

## Skill tagging and demand exports

`tag` loads `skills.yaml` and `roles.yaml` from `taxonomy_dir` (default `../shared/taxonomy`,
relative to the config file) and rebuilds four tables:

* **Skills** (postings and courses): each skill's `keywords.en` + `keywords.hi` are matched
  case-insensitively as phrases on Unicode word boundaries. The boundaries are written by hand, because
  regex `\b` breaks inside Devanagari words. So "excel" ≠ "excellent" and "एक्सेल" ≠ "एक्सेलेंट".
  Text is NFC-normalised, and nukta, chandrabindu/anusvara, hyphen and whitespace differences are ignored.
  Confidence is 1.0 for a match in the title. A match only in the description scores 0.6, plus 0.1 for each
  extra distinct keyword, up to a cap of 0.9. Only skills with at least `tagging.min_confidence` (0.5) are
  exported.
* **Role** (postings): the role with the most `job_keywords` matches in the **title** wins. Ties
  go to the longest keyword, then to the most description matches, then to roles.yaml order. With no title
  match, the same ranking is done on the **description**. With no match there either, the fallback is
  `tagging.role_family_to_role[role_family_guess]` (candidate ids, the first that exists wins). Otherwise the
  posting gets no role. `posting_roles.method` records which rule was used.
* **Course fields**: the fields of every role whose `required_skills` + `nice_skills` include one of
  the course's skills.

`export` then writes (CONTRACT.md §3–4):

* `exports/skill_demand.csv` and `exports/role_demand.csv` use **canonical** postings only (after
  dedupe) that have a role and a city mapped to a `shared/reference/cities.json` id. The city is
  matched by id, English/Hindi name or alias. Remote postings with no city and unmapped cities are skipped and
  counted in the command output. Rows with zero postings having the skill are omitted.
  `window_start`/`window_end` are the oldest/newest posting date (`posted_at`, else `first_seen_at`).
  `demand.window_days` restricts the export to the last N days.
* `exports/role_coverage.csv` has one row per (city with any data) × (every role in `taxonomy_dir/roles.yaml`):
  `sampled` = 1 if a successfully imported Firecrawl/web-search seed file for that city has `role_hint` = the
  role (a seed succeeded when it has no error, HTTP < 400, and ≥ 1 extracted posting (scrape) or result
  (search)), or if ≥ 1 counted canonical posting in that city got the role. `postings_found` = the role_demand
  count (0 if none). Non-seed adapters don't record which role a query was for, so for them only the second
  rule applies. The back end uses this file to say "we haven't collected job posts for this role yet"
  instead of "no job posts found".
* `exports/courses.jsonl` has one CONTRACT §3 record per course. By default only courses with ≥ 1 skill are written
  (`courses.export_only_tagged`, or `--courses-all`). `skills_confidence` is the mean
  confidence of the exported skills, and the per-skill values are in the extra key `skill_confidences`.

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

**`course_raw_responses`**: same columns as `raw_responses` (`query` = search term / filter
label). It is a **separate table** rather than `raw_responses` plus a `kind` column, so the job `parse`
never sees course bodies, source names cannot collide, and existing databases need no migration.

**`courses`**: one row per course per source. The columns are `CourseRecord` in
`coursedigi_scraper/courses/models.py`. Bilingual/list fields (`title`, `cost_note`,
`languages`, `credential`, `prerequisites`, `why_paid`) are stored as JSON text. Extra
provenance columns: `source_course_id`, `raw_id`, `first_seen_at`, `search_term`, `price_raw`,
`duration_raw`, `language_raw`, `level_raw`. **`course_source_runs`** has the same shape as
`source_runs` (extra statuses: `skipped` = missing credentials, `capped` = opt-in request cap reached).

**Tag tables** (rebuilt by `tag`): `posting_skills(posting_id, skill_id, confidence)`,
`posting_roles(posting_id, role_id, score, method)`, `course_skills(course_id, skill_id, confidence)`,
`course_fields(course_id, field_id)`.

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
| `filters.*` | `max_experience_years`, `require_target_city`, `include_remote`, `require_role_family`, `exclude_title_keywords`. A source may override `require_role_family` in its own block (`firecrawl_jobs` does) |
| `dedupe.similarity_threshold`, `dedupe.shingle_size` | Near-duplicate settings |
| `sources.<name>.enabled` | On/off switch. Other keys are specific to each source (see below) |

| `contract_export_dir` | Where `export` writes the CONTRACT.md files (default `exports`, **relative to the config file's directory**, i.e. `scraper/exports/`, which is where the backend loader looks by default: `backend/coursedigi_backend/config.py` → `REPO_ROOT/scraper/exports`, override with `COURSEDIGI_EXPORTS_DIR`) |
| `taxonomy_dir`, `reference_dir` | `shared/taxonomy` and `shared/reference`, relative to the config file (read only) |
| `courses.search_terms` | Search terms for query-based course sources |
| `courses.recognition_by_provider`, `default_recognition` | Provider/source substring → recognition |
| `courses.default_max_requests` | Per-source request cap per run for enabled sources (100) |
| `courses.opt_in_min_delay_seconds`, `opt_in_max_delay_seconds`, `opt_in_max_requests` | Opt-in floor spacing (10–15 s) and default cap (50) |
| `courses.export_only_tagged` | `courses.jsonl` contains only courses with ≥ 1 skill (default true) |
| `courses.sources.firecrawl` | `domains` (strings or `{domain, url_pattern}`), `max_requests` (global call cap, 300), `max_scrapes_per_domain` (40), `scrape_per_search` (5), `search_limit`, `min/max_delay_seconds` (1–2), `max_age_ms` (cache age accepted), `timeout_ms`, `max_terms` |
| `courses.sources.<name>` | `enabled`, `max_requests`, `search_terms`, `max_terms`; listing sources: `search_url` (`{query}`), `pages`, `selectors`, `follow_links_matching`, `max_links_per_page`; `microsoft_learn`: `locales`, `types`, `level`, `filters`; `coursera`: `max_pages`, `page_size`; `edx`: `token_url`, `search_url`; `udemy`: `languages`, `price_filter` |
| `tagging.*` | Confidence weights, `min_confidence`, `role_family_to_role` |
| `demand.window_days` | Only count postings from the last N days (null = all) |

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

## Adding a course source

1. **Listing/search pages** (the usual case): subclass `ListingCourseAdapter` in
   `coursedigi_scraper/courses/` and set `name`, `default_provider`, `hosts`,
   `default_search_url` (with `{query}`) and/or `default_pages`. Also set a `card_spec` (CSS selectors) and/or
   an `embedded_spec` (keys in `__NEXT_DATA__`-style JSON). schema.org `Course` JSON-LD is always
   tried first, so a site with good JSON-LD needs no selectors. Override `enrich()` to fix
   ids/providers. Set `free_platform_note` only if the platform's own policy is that every course is free.
2. **JSON APIs**: subclass `CourseAdapter` and implement `plan()` (a list of `CourseRequest`: url,
   params, headers, query), `parse(raw)` (return `self.build_many(raw, items, extract)` where
   `extract` maps one item to `CourseFields`). Optionally add `follow(raw, req)` for pagination and
   `ready()` for credentials. `make_record` does all normalisation (cost, hours, languages,
   level, recognition, ids).
3. If the site's ToS restrict automated access, set `opt_in = True` (and `expects_json = True`
   for APIs), keep `enabled: false`, and put the warning in the module docstring, config.yaml and
   DATA_NOTES.md. The pipeline then applies the opt-in safety rules by itself.
4. Register it in `coursedigi_scraper/courses/registry.py`, add `courses.sources.<name>` to
   `config.yaml`, add a fixture under `tests/fixtures/courses/` and a test in
   `tests/test_course_sources.py`.
5. Check it with `courses collect --source <name> --dry-run`, then `--limit 1`, then `courses parse` and `courses stats`.

## Tests

```bash
pytest -q
```

The tests make no network calls. Fetcher, robots and rate-limit tests use `httpx.MockTransport`
and a fake clock. Every source parser is tested against the fixtures in `tests/fixtures/`,
which include Devanagari postings. The pipeline tests run collect → parse (twice, to check
idempotency) → dedupe → stats → export against a temporary DuckDB file.

Course and tagging tests (`test_course_*.py`, `test_tagging.py`, `test_contract_exports.py`)
parse every course adapter's fixture in `tests/fixtures/courses/` and cover the normalisation rules.
They check the opt-in safety behaviour with `httpx.MockTransport`: disabled by default, no requests without
credentials, robots refusal, stop on 403/429/Cloudflare, no retries, request cap, ≥ 10 s
spacing, and secrets never stored. They also test the tagger (Devanagari boundaries, false-positive guard), role
assignment and the demand numbers, and run an offline end-to-end CLI run (import fixtures →
parse → courses parse → tag → export) that checks every export against CONTRACT.md. They use their **own** small
taxonomy and cities in `tests/fixtures/taxonomy/` and `tests/fixtures/reference/`, never the
real `shared/` files.

`test_firecrawl_jobs.py` uses hand-made seed files in `tests/fixtures/firecrawl_jobs/`: a scrape with Hindi
cards, a search, a malformed file and a wrong-format file. It checks:
* the importer: idempotency, renamed copies, and malformed files reported;
* parsing: salary/experience, Devanagari, job-URL identity, city fallback, weak search hits;
* that no e-mail or phone survives in postings or stored raws;
* `skills_listed` tagging;
* the demand CSV numbers;
* a CLI import → parse → tag → export run.

Its adapter tests use `httpx.MockTransport`. They cover:
* disabled by default;
* no key → no requests;
* forbidden options refused, and `redactPII`/`location`/`proxy` always set;
* global and per-domain caps;
* target block drops the domain;
* API 401/402/403/429 stops the source;
* target robots.txt;
* dry run.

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
                  (firecrawl_jobs.py = paid-API job-board listings, opt-in)
  firecrawl_seed.py  import-firecrawl-seed (coursedigi.firecrawl_jobs.v1 files -> raw_responses, portal_counts)
                  (sources/parallel_jobs.py = import-only parser for Parallel seed files)
  courses/        course sources: models, base interface, normalise, extract (JSON-LD /
                  embedded JSON / CSS cards), microsoft_learn, india_portals, industry_portals,
                  coursera / edx / udemy (opt-in), firecrawl (paid API), registry, pipeline
  tagging.py      skill tagger + role assignment
  contract_exports.py  skill_demand.csv / role_demand.csv / role_coverage.csv / courses.jsonl
seed/firecrawl_jobs/  seed files for import-firecrawl-seed (filled by a separate collector)
seed/parallel_jobs/   Parallel web-search seed files with hand-copied `extracted` cards (see its MANIFEST.md)
tests/            pytest suite and fixtures (fixtures/courses, fixtures/taxonomy, fixtures/reference, fixtures/firecrawl_jobs, fixtures/parallel_jobs)
```
