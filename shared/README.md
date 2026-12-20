# shared/ — CourseDigi reference data

This folder holds the reference data that the scraper, the backend and the web app all read. `CONTRACT.md` defines every file format and is the source of truth. Run `validate.py` after every edit.

| File | What it is |
|---|---|
| `taxonomy/skills.yaml` | 160 skills in six categories (foundation, digital, language, domain, soft, trade), each with a Hindi/English name, a level (1–3), prerequisite skills and matching keywords in English and Hindi. The 37 skills marked `onboarding: true` appear in the "what can you already do" checklist. |
| `taxonomy/roles.yaml` | 24 fields and 75 entry-level roles. Each role has a minimum qualification, minimum English, device needed, interests, 3–7 required skills, nice-to-have skills, job-ad keywords (English and Hindi/Hinglish) and a cautious monthly salary range for Tier-2/3 cities. Optional `preferred_trades` lists the ITI trades / diploma branches (ids in CONTRACT.md §2) that suit the role. |
| `taxonomy/subskills.yaml` | 4–5 smaller topics for every skill (877 in all, e.g. "Pandas" in Python, "VLOOKUP" in Advanced Excel), English and Hindi. Suggestions for the website's "Learn one topic" box only; never used by the recommender. `export_subskills.py` copies them, plus a searchable index of every recommendable course, to `web/src/data/` (`validate.py` fails if the copies are stale). |
| `curated/courses.yaml` | 222 hand-picked real courses: government (Skill India / PMKVY, NIELIT, NPTEL/SWAYAM, IGNOU, NIOS, DGT/ITI, Bharat Skills, RSETI, JSS, DDU-GKY, Suryamitra, Hunar Se Rozgar Tak, …), industry (Google, Microsoft, Cisco, IBM, Meta, HubSpot, Tally, TCS iON, Infosys, …) and free platforms (freeCodeCamp, Kaggle, Khan Academy, Spoken Tutorial, …). |
| `reference/cities.json` | 246 cities with the same JSON shape as `web/src/api/mock/fixtures/cities.json`. All 68 fixture records are copied exactly; the rest are district HQs and Tier-2/3 cities from every state and UT. |
| `videos/skill_videos.yaml` | One free YouTube video per skill (210), Hindi first, picked for high views and likes and checked as playable on `checked_at`. Extra help only: never a course, no certificate, never used by the recommender. `export_skill_videos.py` copies it to `web/src/data/skill-videos.json` (run it after every edit; `validate.py` fails if the copy is stale). |
| `validate.py` | Checks every file against the contract and every cross-reference, then prints a coverage report per field. |

## Running the validator

```bash
python3 -m venv shared/.venv && shared/.venv/bin/pip install pyyaml   # once
shared/.venv/bin/python shared/validate.py        # or: scraper/.venv/bin/python shared/validate.py
shared/validate.py --quiet                        # summary only
```

The exit code is 1 when there are errors. Errors cover:
- schema problems or wrong enum values
- duplicate or non-snake_case ids
- references to skills, fields, courses or prerequisites that don't exist
- cycles in the skill or course prerequisite graphs
- Hindi text with no Devanagari
- a paid course that names a free alternative but has no `why_paid`
- the same keyword used by two different skills
- any change to a fixture city

Coverage gaps are only warnings. A gap means a role's required skill is not taught by any *recommendable* course (one with non-null cost, hours, languages and device, and at least one skill). There are none right now.

## How to edit

**Add a skill.** Append an entry to `skills.yaml`. The id must be snake_case and unique.
- Give it a simple spoken-Hindi `name.hi`.
- Pick keywords that appear in real job ads and are specific enough to avoid false matches. For example, use `"cleaning staff"`, not `"cleaning"`, which would also match "data cleaning".
- A keyword can belong to only one skill.
- Set `onboarding: true` only if a job-seeker can honestly tick it in plain language. Keep the checklist to about 25–40 skills.

**Add a role.** Append it to `roles.yaml` under an existing `field`, or add a new field first.
- Give it 3–7 `required_skills`. Every one should be taught by at least one recommendable course.
- Use `requires_teaching_qual` for school-teacher jobs (B.Ed/D.El.Ed/CTET/STET).
- Keep salaries conservative.
- Leave out roles that legally need a licence we can't train for, such as nursing or pharmacist-in-charge.

**Add a course.** Copy an existing record and fill in every key.
- If you don't know a value, use `null`. The recommender then skips the course instead of guessing.
- Give a paid course a `free_alternative_id` (the closest free course) and a bilingual `why_paid`.
- Set `verified: true` and `verified_at` only after you have checked the URL, that the course exists and what it costs. Put anything estimated in `notes`.
- If several courses share one catalogue page, give each a unique `#fragment` on `url` and keep the plain page in `source_url`. The loader merges records that have the same normalised URL.

## Verification status (as of 2026-09-24)

These files were researched with about 60 `WebSearch` queries. Direct `WebFetch` of provider sites was blocked by the sandbox egress proxy (for example nielit.gov.in), so all verification came from search results.

- **76 of 222 courses (34%) are `verified: true`.** For each of these, search results confirmed that the course exists, its URL and its cost, as of 2026-09-24.
  - Hours are often still a rounded estimate, and `notes` says so.
  - The other 146 are `verified: false`, each with a note saying what to check.
- **46 unverified entries are PMKVY / Skill India job-role courses.** They all point to the Skill India Digital Hub catalogue, not a course page. Only four qualification-pack codes were confirmed: HSS/Q5101, ELE/Q8104, TEL/Q6400 and AMH/Q0301.
  - Their hours are typical rounded figures.
  - Their cost of 0 assumes a government-funded batch is available. Fee-based batches of the same courses exist.
- **Estimated fees.** ITI and NIOS fees are rough estimates, as are Coursera prices in rupees. Coursera prices are shown only for paid tracks; every one of those courses has a free alternative and a note about financial aid.
- **Unknown cost, left `null`.** These courses are stored but not recommended:
  - PMGDISHA (its main phase has ended)
  - ISTQB
  - IGNOU CPHA
  - MSME CNC and QC courses
  - ATDC
  - PSARA guard training
  - Red Cross first aid
  - the NIELIT online solar course
  - the TSSC portal
- **Things search flagged:**
  - HubSpot's SEO certification was retired in June 2026, so it is not listed.
  - Google Digital Garage's URL and its Hindi version could not be confirmed.
  - DIKSHA NISHTHA courses run in yearly windows; the 2026 window has closed.

### Thin or weakly verified fields

| Field | Issue |
|---|---|
| security_services | 6 courses, 4 recommendable, 16% verified. PSARA training has no national provider page. |
| beauty_wellness | 7 courses |
| mobile_telecom | 8 courses, 25% verified |
| agriculture_allied | 8 courses |
| mechanical_manufacturing | 7% verified |
| automotive | 10% verified |
| electrical_electronics | 18% verified |

Hindi-language options are scarce in software_testing, data_analytics, digital_marketing and design_video, where most good courses are English-only.

Priorities for the next pass:
1. Confirm current PMKVY/SIDH course pages and hours.
2. Confirm NIOS and ITI fees by state.
3. Find the NIELIT short-term course fees.

## Differences from the web mock

The skill ids in `web/src/api/mock/fixtures/skills.json` and `web/src/config/skills.config.json` match this taxonomy except for three:

| Web mock id | Taxonomy id(s) |
|---|---|
| `ms_office` | `ms_word` (and `ms_powerpoint`) |
| `tally_gst` | `tally_prime` + `gst_basics` |
| `testing_basics` | `manual_testing` |

The mock role ids are illustrative and differ from `roles.yaml`. For example, the mock's `it_support` is a field here, and the role is `it_helpdesk`.
