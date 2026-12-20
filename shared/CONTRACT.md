# CourseDigi data contract (v1)

Three parts of the repo exchange data through files in `shared/` and exports from
`scraper/`. This file is the single source of truth for those formats. If you change a
format, change it here first.

```
shared/taxonomy/skills.yaml     skill taxonomy          (hand-maintained)
shared/taxonomy/roles.yaml      fields + target roles   (hand-maintained)
shared/taxonomy/subskills.yaml  a few smaller topics per skill, for the website's topic box (§1b)
shared/curated/courses.yaml     hand-verified courses   (hand-maintained)
shared/curated/courses_web.yaml courses found/verified via Firecrawl + Parallel Search (same format)
shared/curated/courses_life.yaml life-skill courses (money, digital life, govt services, English, health, small business; same format)
shared/curated/courses_skills2.yaml courses for the second "Learn a skill" batch (trades, digital; same format)
shared/curated/courses_emerging.yaml courses for emerging fields (AI, cloud, cyber, EV, solar, drones, ...; many paid certificates; same format)
shared/reference/cities.json    cities                  (ids identical to web/src/api/mock/fixtures/cities.json)
shared/videos/skill_videos.yaml one free YouTube video per skill (extra help, no certificate; §3b)
shared/validate.py              checks every cross-reference below; must pass in CI/tests

scraper  --export-->  scraper/exports/courses.jsonl        scraped course catalog (normalised)
scraper  --export-->  scraper/exports/skill_demand.csv     job-posting skill demand per city+role
scraper  --export-->  scraper/exports/job_post_counts.csv  posting counts per city+role+day (all sources) §4b
scraper  --export-->  scraper/exports/job_listings.csv     individual postings, reuse-friendly sources only  §4b
backend  --load---->  MySQL (reads all of the above)
```

All ids are lowercase `snake_case` ASCII. All human-readable text that reaches users is
bilingual: `{en: "...", hi: "..."}` (Hindi in Devanagari, simple spoken Hindi).

## 1. `skills.yaml`

```yaml
version: 1
skill_groups:                # "Learn a skill" browsing groups, shown in this order
  - id: computer_office
    title: {en: "Computer and office work", hi: "कंप्यूटर और ऑफ़िस का काम"}
skills:
  - id: excel_basic
    name: {en: "Basic Excel / spreadsheets", hi: "बेसिक एक्सेल / स्प्रेडशीट"}
    category: digital        # foundation | digital | language | domain | soft | trade
    group: computer_office   # required: one skill_groups id
    level: 1                 # 1 = foundation/entry, 2 = intermediate, 3 = advanced
    prerequisites: [computer_basics]      # skill ids; must not form cycles
    onboarding: true         # true -> offered in the onboarding "current skills" checklist
    keywords:                # used by the tagger on job postings AND course text
      en: ["excel", "ms excel", "spreadsheet", "vlookup"]
      hi: ["एक्सेल"]
    can_do:                  # optional: 2-4 short, concrete "you'll be able to..." outcomes
      - {en: "Make a budget sheet with totals", hi: "टोटल के साथ बजट शीट बनाना"}
      - {en: "Use SUM and IF formulas", hi: "SUM और IF फ़ॉर्मूला इस्तेमाल करना"}
```
**Skill groups** (ids): `computer_office`, `it_software`, `communication_language`, `money_safety`,
`trades_repair`, `health_care`, `teaching_childcare`, `sales_business`, `creative_media`, `farming_food`,
`logistics_security`, `everyday_life`. Every skill has exactly one `group`; `validate.py` checks that each
group exists, each skill's group is known, and `can_do` (when present) is a list of 2-4 bilingual items.
Keywords are matched case-insensitively on word boundaries after whitespace
normalisation. Multi-word keywords match as phrases. Keep them specific enough to avoid
false positives (e.g. not "office" alone).

## 1b. `subskills.yaml` (smaller topics inside a skill)

Suggestions for the website's "Learn one topic" box (a skill page and the skills list): "Pandas" inside
Python, "VLOOKUP" inside Advanced Excel, "Blouse cutting" inside Tailoring. They are **not** skills: the
recommender, job tagging and plans never use them. Tapping one searches our own courses for it and
offers free YouTube lessons (no certificate).

```yaml
version: 1
subskills:                       # every skill id in skills.yaml, 3-6 topics each
  python_basics: [["Pandas", "Pandas"], ["Loops", "लूप"], ["Lists and dictionaries", "लिस्ट और डिक्शनरी"]]
search_words:                    # every skill id: one short English word for YouTube searches
  python_basics: "Python"        # "Loops" on the Python page searches "Loops Python in Hindi"
```

Each topic is `["English name", "Hindi name"]`, at most 40 characters (a chip on a phone), not repeated
within its skill and not the skill itself. The Hindi name is in Devanagari; it may repeat the English
name only for a brand or tool name people search in English ("Pandas", "Figma"). The English name is
what the website searches for, so use the words a learner would type. The website adds the skill's
search word to a topic when it opens YouTube lessons, unless the topic already contains one of its words.

`shared/export_subskills.py` writes the web copies: `web/src/data/subskills.json` (the topics) and
`web/src/data/course-index.json` (every recommendable course of `curated/*.yaml` after
`admin_overrides.yaml`, in the §5 course JSON shape plus `words`: distinct words of the course's notes
that can say what it covers). `validate.py` fails if either copy is stale; the site-data GitHub workflow
re-runs the script on every push that changes `shared/`.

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
    search_phrase: "IT support executive"     # optional: short English job-search words (2-40 plain ASCII chars)
                                               # for external job-search links; default = English title without
                                               # (...) parts, before " / "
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
    # link_kind: portal              # optional: url is a website, not the course page (default: course)
    # link_hint: {en: "...", hi: "..."}  # required with portal: what to search / click on that site
    cost_inr: 0                      # total cost for the learner; 0 = free (audit/free cert). null = unknown
    cost_note: {en: "...", hi: "..."}   # optional, e.g. "free to learn, ₹1,000 for exam certificate"
    # how cost_inr is made up (paid courses only; required by validate.py when cost_inr > 0 — see "Cost detail" below)
    cost_type: one_time              # one_time | subscription | per_exam | per_year
    cost_estimate: false             # true = cost_inr is our estimate, not a published price
    # monthly_inr: 4100              # subscription only: monthly price (may be an estimate)
    # months: [3, 6]                 # subscription only: [min, max] months it usually takes
    # yearly_inr: 4000               # per_year only: fee per year
    # years: 2                       # per_year only: how many years
    # free_trial_days: 7             # optional: "Enroll for free" is really a trial of this many days
    # financial_aid: true            # optional: the provider's financial aid can make it free
    # audit_free: true               # optional: can be watched free without the certificate
    total_hours: 20                  # null = unknown
    languages: [en, hi]              # subset of en|hi ; null = unknown
    device: phone                    # phone | computer ; null = unknown (see "Device" below)
    mode: online                     # online | in_person | blended (training centre / study-centre practicals); null = treat as online
    schedule_hours_per_week: 30      # optional, in_person/blended only: the centre's timetable (hours a week).
                                     # Absent = back-end default (in_person 25, blended 12). Weeks = total_hours / this.
    credential: {en: "...", hi: "..."}
    recognition: government          # government | industry | university | completion ; null = unknown
    prerequisites: []                # course ids
    skills: [excel_basic]            # skill ids taught
    skill_depth: {excel_basic: basic}   # optional: how deeply the course teaches each of its skills
    fields: [it_support]             # field ids it is relevant to (>= 1; only courses_life.yaml may use [])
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
**Skill depth.** `skill_depth` maps each skill the course teaches (keys must be in `skills`) to
`basic` | `intermediate` | `advanced`, and drives the "Learn a skill" path (basics / confident / certificate):

| depth | meaning | typical course |
|---|---|---|
| `basic` | first steps / awareness: you know what it is and can do simple tasks with help | intro, basics, beginner, awareness; roughly ≤ 10-25 h |
| `intermediate` | can do everyday work in the skill on your own (entry-job level) | 25-500 h job-role / certificate courses (PMKVY, NIOS, IGNOU certificates, most 30-60 h online courses) |
| `advanced` | in-depth or professional: long trade/diploma training or a professional certificate | ITI 1-2 year trades, diplomas, professional certificates, ≥ 500 h (≥ 1,000 h for level-1 courses) |

A skill that a long course teaches only on the side (e.g. `workplace_safety` in a cook course, `basic_maths`
in an ITI trade) gets one step less than the course's main skill. `validate.py` requires `skill_depth` for
every course that teaches one of the 20 skills with the most recommendable courses; today every curated
course carries it. The loader drops entries for skills the course doesn't teach.

**Device.** `device` is what the learner must have to follow the course. For online courses: `phone` = can be
done on a smartphone, `computer` = needs a computer. For `in_person` / `blended` courses the centre provides
tools and equipment: `phone` = no computer involved (trades, care, beauty, sales ... - a learner with only a
phone can join), `computer` = the training is computer work (data entry, accounts/Tally, computer basics,
DTP, non-voice CRM), so the learner practises on a computer at the centre and should have access to one.

**Cost detail.** `cost_inr` is always the learner's **total** cost for the whole course. For every paid
course (`cost_inr > 0`) the curated files also say how that total is made up:

| `cost_type` | Meaning | Extra keys (required) | Rule checked by `validate.py` |
|---|---|---|---|
| `one_time` | paid once (course / programme fee, or a one-off purchase) | — | — |
| `subscription` | billed monthly until you stop (e.g. Coursera) | `monthly_inr`, `months: [min, max]` | `monthly_inr × months[0] × 0.9 ≤ cost_inr ≤ monthly_inr × months[1] × 1.1`; say in `notes` which month count was used |
| `per_exam` | an exam fee, paid again for every attempt | — | — |
| `per_year` | a yearly fee (e.g. ITI) | `yearly_inr`, `years` | `cost_inr` within 10% of `yearly_inr × years` |

`cost_estimate: true` when `cost_inr` is our estimate (rounded, a list price that changes with sales, a
foreign price converted to rupees, a guess from similar courses) rather than a published rupee price;
the web then shows "about ₹X total". `free_trial_days`, `financial_aid` and `audit_free` are optional
facts for the learner. Free courses (`cost_inr: 0`) and unknown-cost courses (`cost_inr: null`, shown as
"cost not known — check the website") carry none of these keys. The loader treats a paid course without
`cost_type` as `one_time` (scraped records) and the course JSON sends them as `costType`,
`costEstimate`, `monthlyInr`, `months`, `yearlyInr`, `years`, `freeTrialDays`, `financialAid`, `auditFree`
(paid courses only; `costType`/`costEstimate` always present for them).

Scraped records may also carry `description`, `fetched_at`, `raw_hash`,
`skills_confidence` (0..1 from the tagger). Merge rule in the loader: every `shared/curated/*.yaml` file is loaded (courses.yaml wins over
courses_web.yaml / courses_life.yaml on conflicts; `validate.py` validates all of them together and rejects
duplicate ids across files), and any curated record overrides a scraped record with the same
`id` or the same normalised `url`.
The recommender only recommends courses with non-null `cost_inr`, `total_hours`,
`languages`, `device` and at least one skill; others are stored but marked incomplete.

## 3b. `videos/skill_videos.yaml` (one free YouTube video per skill)

Extra help only: a video is **not** a course, never gives a certificate, is never recommended as a
step and never counts toward a roadmap. The web app shows it beside a skill as "free video — no
certificate". It is kept out of `curated/` because every file there is loaded as courses.

```yaml
version: 1
checked_at: "2026-11-17"        # day every entry below was opened on YouTube
videos:                          # exactly one entry per skill in taxonomy/skills.yaml
  - skill: excel_basic           # skill id (required, unique)
    youtube_id: OX-iyb-21tk      # 11-char YouTube video id (required); link = https://www.youtube.com/watch?v=<id>
    title: "Excel Tutorial For Beginners in Hindi | ..."   # as shown on YouTube
    channel: Rishabh Mishra
    language: hi                 # hi (Hindi / Hinglish) | en
    minutes: 76                  # length, rounded
    views: 10563870              # snapshot on checked_at (used only to explain the pick)
    likes: 302584                # null when the channel hides likes
    published: "2022-12-23"
```

How a video is picked: one per skill, Hindi first; a single well-watched, well-liked video from a
teaching channel (not a short, not an advert, not a "buy my course" pitch); public and playable
when checked. `shared/export_skill_videos.py` writes the web copy
`web/src/data/skill-videos.json`: the videos plus, per field, the skills its roles need (most-needed
first), used by the "add-on" column beside a field's course list. `validate.py` fails if the copy is
stale, so re-run the script after editing skill_videos.yaml, skills.yaml or roles.yaml.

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

## 4b. Jobs: `exports/job_post_counts.csv` and `exports/job_listings.csv` ("safe mix")

Job boards (Naukri, Indeed, Shine, Apna, and the boards behind `firecrawl_jobs` / `parallel_jobs`) restrict
automated collection and republishing. So their postings are used **only as numbers**; individual postings
are exported only from reuse-friendly sources.

**`job_post_counts.csv`** — counts only, every source:
```
city_id,role_id,date,count
jaipur,data_entry_operator,2026-09-24,5
```
* Exactly the `role_demand.csv` population (canonical, role assigned, `cities.json` city, inside the
  demand window), grouped by `date` = `posted_at`, else the date first seen. Per (city_id, role_id) the counts
  add up to `postings_total` in role_demand.csv. No titles, employers or links.

**`job_listings.csv`** — individual postings the app may show and link to:
```
listing_id,city_id,role_id,title,company,locality,salary_text,experience_text,employment_type,posted_at,seen_at,url,source_domain,source
3d4b2748b57271c242aeb4c5,jaipur,data_entry_operator,Data Entry Operator,Acme Pvt Ltd,Malviya Nagar,"₹12,000 - 15,000 a month",0-1 Yrs,Full Time,2026-09-20,2026-09-24,https://www.ncs.gov.in/...,ncs.gov.in,ncs
```
* **Only** postings whose scraper `source` is in `scraper/config.yaml` `exports.listable_sources`
  (default `ncs` = National Career Service (government), `schema_org` = employers' own career pages publishing
  JobPosting JSON-LD for search engines, `greenhouse` / `lever` / `ashby` = employers' public ATS job APIs).
  Job-board postings are never written. The file may have 0 rows (header only); consumers must accept that.
* Otherwise the same population as the counts, limited to rows with a title and a safe URL.
* `listing_id` = the scraper's stable posting id. `posted_at` = ISO date or empty (unknown);
  `seen_at` = ISO date the posting was first seen (always set). Consumers use `posted_at`, else `seen_at`.
* `url`: `http`/`https` only, with a host; no credentials, whitespace, e-mail addresses or phone numbers.
  A `#<n>` fragment the importers add to a listing-page URL is removed; any other URL is kept unchanged.
  Rows without a safe URL are dropped. `source_domain` = URL host without `www.`.
* Never exported: description text, phone numbers, e-mails, contact-person names. Every text column is
  PII-scrubbed; a row whose `title` or `company` contained a phone/e-mail (or `[redacted]`) is dropped,
  any other column that did is written empty.
* At most 25 newest rows per (city_id, role_id), newest first. Text is copied verbatim (not translated).
* The back end re-applies the allow-list (`COURSEDIGI_LISTABLE_SOURCES`), ignores a file without the
  `source` column, and shows only the last 30 days at request time. Both files may be absent.

## 5. Backend HTTP API

Paths and JSON shapes are exactly those in `web/src/api/http-api.ts` and
`web/src/api/types.ts` (camelCase JSON). The recommender part is:
`GET /config/skills`, `GET /cities?q=`, `GET /cities/{id}`, `GET /roles`,
`POST /roadmap/preview {answers, roleId?}` -> `Roadmap`.

Back-end additions (courses by field, recent jobs; see `backend/README.md` for full shapes):
`GET /fields`, `GET /fields/{fieldId}/courses?free=&lang=&device=&limit=&offset=`,
`GET /jobs?city=&role=&field=&limit=&offset=`, `GET /jobs/cities`. Roadmap `roles[]` items also carry
`recentJobs` (≤ 3 `JobListing`, listable sources only), `jobsCount` (from the counts), `jobsAsOf` (the last day
of the 30-day window: today, or the newest date in the job data when that is earlier, by at most 60 days; same
as `asOf` on `GET /jobs`) and `searchLinks` (links to external job-search pages for the role in the learner's
city).
