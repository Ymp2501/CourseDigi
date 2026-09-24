# CourseDigi data contract (v1)

Three parts of the repo exchange data through files in `shared/` and exports from
`scraper/`. This file is the single source of truth for those formats. If you change a
format, change it here first.

```
shared/taxonomy/skills.yaml     skill taxonomy          (hand-maintained)
shared/taxonomy/roles.yaml      fields + target roles   (hand-maintained)
shared/curated/courses.yaml     hand-verified courses   (hand-maintained)
shared/curated/courses_web.yaml courses found/verified via Firecrawl + Parallel Search (same format)
shared/reference/cities.json    cities                  (ids identical to web/src/api/mock/fixtures/cities.json)
shared/validate.py              checks every cross-reference below; must pass in CI/tests

scraper  --export-->  scraper/exports/courses.jsonl        scraped course catalog (normalised)
scraper  --export-->  scraper/exports/skill_demand.csv     job-posting skill demand per city+role
backend  --load---->  MySQL (reads all of the above)
```

All ids are lowercase `snake_case` ASCII. All human-readable text that reaches users is
bilingual: `{en: "...", hi: "..."}` (Hindi in Devanagari, simple spoken Hindi).

## 1. `skills.yaml`

```yaml
version: 1
skills:
  - id: excel_basic
    name: {en: "Basic Excel / spreadsheets", hi: "बेसिक एक्सेल / स्प्रेडशीट"}
    category: digital        # foundation | digital | language | domain | soft | trade
    level: 1                 # 1 = foundation/entry, 2 = intermediate, 3 = advanced
    prerequisites: [computer_basics]      # skill ids; must not form cycles
    onboarding: true         # true -> offered in the onboarding "current skills" checklist
    keywords:                # used by the tagger on job postings AND course text
      en: ["excel", "ms excel", "spreadsheet", "vlookup"]
      hi: ["एक्सेल"]
```
Keywords are matched case-insensitively on word boundaries after whitespace
normalisation. Multi-word keywords match as phrases. Keep them specific enough to avoid
false positives (e.g. not "office" alone).

## 2. `roles.yaml`

```yaml
version: 1
fields:
  - id: it_support
    name: {en: "IT & tech support", hi: "आईटी और टेक सपोर्ट"}
roles:
  - id: it_helpdesk
    field: it_support
    title: {en: "IT support / helpdesk executive", hi: "आईटी सपोर्ट / हेल्पडेस्क एग्ज़ीक्यूटिव"}
    summary: {en: "...", hi: "..."}           # one line, used as the "reason" base text
    min_qualification: class12   # class12 < iti = diploma < graduate = engineering < postgraduate ; 'other' = no minimum
    accepted_subjects: []        # optional hard filter, web Subject values: commerce|arts|science|computer|education|other
    preferred_subjects: []       # optional soft boost when the user's degree subject matches (same values)
    preferred_trades: []         # optional soft boost when the user's ITI trade / diploma branch matches (ids below)
    min_training_hours: 40       # optional; shortest path the recommender treats as "job-ready"
    max_training_hours: 120      # optional; hours a sensible path to this job should stay within (default by
                                 # field in the back-end config: entry ~100, skilled digital ~200, trade ~450)
    requires_teaching_qual: []   # optional; any-of list of bed|deled|ctet|stet
    english_min: medium          # low | medium | high
    device_min: phone            # phone | shared_computer | own_computer  (what the JOB needs to train for)
    interests: [computers]       # computers | people | numbers | teaching | field
    required_skills: [computer_basics, troubleshooting_basic]
    nice_skills: [networking_basic]
    job_keywords:                # maps a job posting title/description to this role
      en: ["it support", "helpdesk", "desktop support"]
      hi: []
    typical_salary_inr_month: [12000, 20000]   # optional, indicative only
```
Qualification order for eligibility: `other`/`class12` = 0, `iti` = 1, `diploma` = 1,
`graduate` = 2, `engineering` = 2, `postgraduate` = 3.

**Trade ids** (web `Answers.trade`, asked only when qualification is `iti` or `diploma`; used by
`preferred_trades`, checked by `validate.py`):

| Asked for | Ids |
|---|---|
| ITI trade | `electrician`, `wireman`, `fitter`, `turner`, `machinist`, `welder`, `mechanic_motor_vehicle`, `mechanic_diesel`, `mechanic_two_wheeler`, `electronics_mechanic`, `refrigeration_ac` (Refrigeration & AC technician), `copa` (Computer Operator & Programming Assistant), `plumber`, `carpenter`, `draughtsman_civil`, `draughtsman_mechanical`, `sewing_technology`, `cosmetology`, `other` |
| Diploma branch | `mechanical`, `civil`, `electrical`, `electronics` (ECE), `computer_it`, `automobile`, `chemical`, `pharmacy` (D.Pharm), `textile`, `other` |

`other` is a valid answer but must not appear in `preferred_trades`. A trade that does not belong to
the user's qualification (e.g. `copa` with `diploma`) is ignored by the back end, never an error.

## 3. `curated/courses.yaml` (hand-verified) and `exports/courses.jsonl` (scraped)

Both use the same record shape (JSONL = one JSON object per line). Keys mirror the web
app's `Course` type (`web/src/api/types.ts`) in snake_case:

```yaml
courses:
  - id: nptel_prog_c                 # stable; scraped ids are "<source>_<source_course_id>"
    title: {en: "...", hi: "..."}    # hi may equal en if no Hindi title exists
    provider: "NPTEL"
    url: "https://..."
    cost_inr: 0                      # total cost for the learner; 0 = free (audit/free cert). null = unknown
    cost_note: {en: "...", hi: "..."}   # optional, e.g. "free to learn, ₹1,000 for exam certificate"
    total_hours: 20                  # null = unknown
    languages: [en, hi]              # subset of en|hi ; null = unknown
    device: phone                    # phone | computer ; null = unknown
    mode: online                     # online | in_person | blended (training centre / study-centre practicals); null = treat as online
    schedule_hours_per_week: 30      # optional, in_person/blended only: the centre's timetable (hours a week).
                                     # Absent = back-end default (in_person 25, blended 12). Weeks = total_hours / this.
    credential: {en: "...", hi: "..."}
    recognition: government          # government | industry | university | completion ; null = unknown
    prerequisites: []                # course ids
    skills: [excel_basic]            # skill ids taught
    fields: [it_support]             # field ids it is relevant to
    free_alternative_id: null        # for paid courses: id of the closest free course
    why_paid: null                   # bilingual; required when cost_inr > 0 and free_alternative_id set
    level: 1                         # 1..3
    # provenance
    source: curated                  # curated | <scraper source name>
    source_url: "https://..."
    verified: true                   # true only if a human/agent confirmed the URL + facts
    verified_at: "2026-09-24"
    notes: ""
```
Scraped records may also carry `description`, `fetched_at`, `raw_hash`,
`skills_confidence` (0..1 from the tagger). Merge rule in the loader: every `shared/curated/*.yaml` file is loaded (courses.yaml wins over
courses_web.yaml on conflicts), and any curated record overrides a scraped record with the same
`id` or the same normalised `url`.
The recommender only recommends courses with non-null `cost_inr`, `total_hours`,
`languages`, `device` and at least one skill; others are stored but marked incomplete.

## 4. `exports/skill_demand.csv`

```
city_id,role_id,skill_id,postings_with_skill,postings_total,share,window_start,window_end
jaipur,it_helpdesk,excel_basic,41,120,0.3417,2026-08-01,2026-09-24
```
Computed from deduplicated canonical postings: role = best `job_keywords` match,
skills = tagger over title + description. `city_id` uses `shared/reference/cities.json` ids.
Also exported: `exports/role_demand.csv` = `city_id,role_id,postings_total,window_start,window_end`.

`exports/role_coverage.csv` says which roles were actually **looked for** in each city, so that
"not searched" is never read as "no jobs":

```
city_id,role_id,sampled,postings_found,window_start,window_end
jaipur,back_office_executive,1,21,2026-07-26,2026-09-24
jaipur,tailor,0,0,2026-07-26,2026-09-24
```
One row for every role in roles.yaml × every city that has any data. `sampled` is 1 when (a) a
successful seed search/scrape for that city had `role_hint` = the role (failed, blocked, blank or never-run
calls don't count), or (b) at least one canonical posting in that city was assigned the role. Sources without a
per-role query record (the non-seed adapters) only use (b). `postings_found` = that city+role's
`postings_total` in role_demand.csv, or 0. `sampled=1, postings_found=0` means "searched, found none";
`sampled=0` means "not searched yet". Consumers must tolerate the file being absent (older exports).

## 5. Backend HTTP API

Paths and JSON shapes are exactly those in `web/src/api/http-api.ts` and
`web/src/api/types.ts` (camelCase JSON). The recommender part is:
`GET /config/skills`, `GET /cities?q=`, `GET /cities/{id}`, `GET /roles`,
`POST /roadmap/preview {answers, roleId?}` -> `Roadmap`.
