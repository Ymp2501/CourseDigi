# Data notes

What this dataset contains, what it leaves out, and how far to trust each field.
Last updated 2026-09-30.

## Sources used (enabled by default)

| source | how | why it is OK to use |
|---|---|---|
| **Greenhouse** | `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` | Public job-board API, documented for embedding job lists elsewhere |
| **Lever** | `api.lever.co/v0/postings/{company}?mode=json` | Public postings API, documented |
| **Ashby** | `api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true` | Public job posting API, documented |
| **National Career Service (ncs.gov.in)** | Public search listing page, parsed best-effort | Government portal meant to spread job information. We fetch slowly (6–9 s per request) and respect robots.txt |
| **schema.org JobPosting (JSON-LD)** | Configured company career pages | Employers add this markup so search engines can index their jobs |

We fetch with an honest User-Agent (`CourseDigiResearchBot/0.1 (+mailto:...)`), check
robots.txt first, and make at most one request per host at a time, with 3–5 s of random
spacing between requests. On 429/5xx we back off exponentially and honour `Retry-After`. A source that blocks us is logged
in `source_runs` and skipped.

The Greenhouse/Lever/Ashby company tokens in `config.yaml` (PhonePe, Groww, InMobi, Druva,
Paytm, Meesho, CRED, upGrad, Zepto, Sarvam AI) are **unverified examples**. None of them could be
checked from the build environment (see below). A wrong token returns 404, which is logged and
skipped.

## Sources disabled on purpose

| source | status | reason |
|---|---|---|
| **Naukri** | adapter written, `enabled: false` | Its Terms of Use prohibit scraping or automated access without permission. It parses the undocumented `/jobapi/v3/search` JSON |
| **Indeed** | adapter written, `enabled: false` | Its ToS forbid scraping, and its robots.txt restricts many search paths (with `respect_robots: true` it may be refused anyway) |
| **Shine** | adapter written, `enabled: false` | Its ToS restrict automated collection. It parses Next.js `__NEXT_DATA__`, and the field names are best guesses |
| **Apna** | adapter written, `enabled: false` | Its ToS restrict automated access. It parses `__NEXT_DATA__`, and the field names are best guesses |
| **Firecrawl job listings** (`firecrawl_jobs`) | adapter written, `enabled: false`; seed import available | Paid API, and the target job boards' ToS restrict automated collection. See "Firecrawl job data" below |
| **LinkedIn** | **not built at all** | Its ToS explicitly ban scraping, LinkedIn has gone to court against scrapers, and it needs a login |

The four opt-in adapters carry a ToS warning in their module docstring and in `config.yaml`.
`coursedigi-scraper sources` flags them too. Even `--source naukri` refuses to run them unless
`enabled: true` is set in the config. Turn them on only with written permission from the
site, or after reviewing its current ToS and robots.txt yourself. Their fixture tests show
that the parsers work on our hand-made samples. They have **not** been checked against live pages.

## Known gaps and caveats

* **We may not reach "a few thousand" postings for Jaipur and Lucknow from compliant sources.** ATS
  boards (Greenhouse/Lever/Ashby) are used mostly by startups and tech companies hiring in
  Bengaluru, Gurugram, Mumbai, Pune and Hyderabad. Entry-level data-entry, BPO and helpdesk jobs in
  Tier-2 cities are mostly posted on Naukri/Apna/WorkIndia, WhatsApp groups and local
  consultancies. Expect tens to low hundreds of postings from ATS boards. NCS is likely the
  biggest compliant source for these cities. Remote postings (`remote_flag = true`, `city` null)
  are kept by default because they are open to job-seekers in these cities. Set
  `filters.include_remote: false` to drop them. Growing the list of career pages for
  `schema_org` (BPOs, banks, retail chains, hospitals with offices in Jaipur/Lucknow) is the
  most useful way to add more data within the rules.
* **NCS is fragile.** The portal is ASP.NET/SharePoint. Much of the search runs on JavaScript,
  pagination uses postbacks (so only the first page per query is fetched unless a `{page}` URL
  works), and job details need a login. The adapter reads JSON-LD if present, and otherwise
  reads HTML cards using CSS selectors that can be overridden in config. If NCS serves only a
  JavaScript shell, `collect` will store responses but `parse` will produce 0 NCS postings.
  Watch `stats`. When an NCS card has no location, we use the city that was searched for.
* **Salary is rarely disclosed.** ATS postings in India almost never include pay, and "Not
  disclosed" is common elsewhere. `salary_raw` keeps the original text. Amounts are only filled
  when the parse is unambiguous. The period is only set when stated, or implied by "LPA"/"lakh",
  which in Indian ads means per year. Amounts are never converted between periods.
* **Experience is heuristic for ATS sources.** Greenhouse, Lever and Ashby have no experience
  field. We take the first phrase like "0-2 years of experience" or "freshers" from the
  description, and `experience_raw` shows exactly which phrase was used. The first mention
  can refer to something else (e.g. "our 10 years of experience"). Postings with no
  experience information are kept, with `experience_unknown = true` and null min and max.
  Postings with `experience_min > 2` are dropped at parse time but stay in `raw_responses`.
* **Education** is the source field if one exists. Otherwise it is the first sentence in the
  description that mentions a qualification (graduate, 12th, ITI, diploma, B.Tech, ...). It is
  not normalised to categories.
* **Language detection** is a simple script-ratio heuristic: the share of Devanagari letters
  among Devanagari + Latin letters (≥ 0.7 → `hi`, ≤ 0.1 → `en`, otherwise `mixed`). It
  cannot tell Hindi from Marathi or Nepali, and treats romanised Hindi ("Hinglish") as `en`.
* **Role family** comes only from keyword matches in the **title** (English and Devanagari
  keywords in `config.yaml`). Titles like "Associate" or "Executive - Operations" get no
  family and are dropped when `require_role_family: true`. The keyword lists need tuning
  against real data.
* **Dedupe threshold (0.6 Jaccard on 3-word shingles) is untuned.** It was chosen on the
  fixtures. Aggregators often shorten or rewrite descriptions, which lowers similarity, so
  cross-posts may be missed. Postings are only compared when title, company and city match
  after normalisation, so the same job with a different title ("CCE" vs "Customer Care
  Executive") will not be linked. Tune it with real data, for example by checking
  `dedupe --threshold 0.4` against a hand-labelled sample. The canonical posting is the richest record,
  with the earliest seen as the tie-break.
* **Multi-location postings** get one `city`: the first target city in the source's location
  order. The full location text is in `location_raw`.
* **Posting dates** like "30+ days ago" are left null. "N days ago" is converted relative to
  `fetched_at`.
* **Timestamps** are stored as naive UTC.

## Could a live run be done from the build environment?

**No.** The pipeline was built and tested in a sandbox whose outbound proxy refuses
connections to job-board hosts. A single live `collect --source greenhouse --limit 1`
(one board, `phonepe`) and one for Lever were attempted on 2026-09-24. The proxy answered
`403` to the CONNECT for `boards-api.greenhouse.io` and `api.lever.co`, so even robots.txt
could not be fetched. The pipeline handled this correctly: it logged each source as
`failed: <host> unreachable` and moved on, without hammering anything (robots failures are
cached per host). No live data has been collected yet, and all parsers were checked only
against the hand-made fixtures in `tests/fixtures/`. The first real run should be small
(`--limit`) and followed by `stats`, to confirm the example tokens, the NCS selectors and field
coverage.

---

# Courses, skill tags and demand exports

Added 2026-09-24. **Nothing in this section was verified against live responses.** The
sandbox's outbound proxy refuses CONNECT (HTTP 403) to every course host we would use
(learn.microsoft.com, swayam.gov.in, nptel.ac.in, skillindiadigital.gov.in, coursera, edX,
udemy, ...). No live course request was made while building this. Every adapter was
written from what we know of each API or page and tested only against the **hand-made** fixtures in
`tests/fixtures/courses/`. Treat URLs, CSS selectors and JSON keys as starting points.
Before relying on a source, run `courses collect --source X --limit 1`, then `courses parse`
and `courses stats`.

## Course sources enabled by default

| source | how | fragility |
|---|---|---|
| **Microsoft Learn** | Official public Catalog API `learn.microsoft.com/api/learn/catalog/`, no key. `level=beginner` plus product/role `filters`, locales `en-us` and `hi-in` | Most reliable (documented API). The filter slugs (`excel`, `microsoft-365`, `student` ...) are unverified. Check them against the `products`/`roles` lists the API returns. All content is free (cost 0) |
| **SWAYAM** | Explorer search page (`?searchText=`) → JSON-LD, or CSS cards | Angular app. The HTML may be a JS shell, and then `parse` finds 0 courses. Learning is free and the proctored exam costs extra, so cost 0 with an "exam may have a fee" note |
| **NPTEL** | Courses search page → cards | Same risk as SWAYAM. Same cost note. Recognition = `university` (IIT/IISc certificates) |
| **Skill India Digital Hub** | Search page → `__NEXT_DATA__` JSON | Next.js. Keys are guessed, and some courses need a login. There is no platform-wide free rule, so cost comes only from the data |
| **NIELIT** | Configured course-list pages (HTML tables) | No site search. Page URLs and column order differ per centre, so configure `pages`/`selectors`. Fees are often "₹ X + GST", which gives cost null (the total is not stated) |
| **IBM SkillsBuild** | Search page → JSON-LD `Course` / cards | JS-rendered. The programme is free for learners (cost 0 when no price is given) |
| **Google Skillshop** | Exceed LMS catalogue search → cards | Selectors guessed. Free. Digital Garage pages can be added under `pages` |
| **Great Learning Academy** | Search page → `__NEXT_DATA__` | Keys guessed. The site also sells expensive programmes: only `isFree: true` → 0, and paid INR prices are kept as given |
| **TCS iON** | WordPress-style search + course pages (JSON-LD). Career Edge page by default | Follows ≤ 3 course links per search page. Search is limited to 10 terms |
| **Infosys Springboard** | Home page only | Angular app with the catalogue behind a **login**. We never log in, so expect 0 courses. The fixture test asserts exactly that |

All of these use the same polite fetcher as the jobs pipeline: honest UA, robots.txt, 3–5 s per host
(6–9 s for the government portals), backoff, and they stop on the first block/challenge. There are at most 100 requests per source
per run, and query-based sources send one request per search term (31 terms in `config.yaml`).

## Course sources disabled on purpose (opt-in)

| source | what the adapter does | why it is off |
|---|---|---|
| **Coursera** | Calls only the JSON API `api.coursera.org/api/courses.v1?q=search`. Never HTML | Coursera's Terms of Use restrict automated access, and this legacy endpoint is no longer documented for third parties. Enable it only with permission (e.g. affiliate/partner programme) or after reviewing the ToS and robots.txt yourself |
| **edX** | Calls only the Discovery API with **your** OAuth client credentials (`EDX_CLIENT_ID`/`EDX_CLIENT_SECRET`). Never edx.org HTML | edX's ToS prohibit scraping, and the API is for partners. Without credentials the adapter makes zero requests |
| **Udemy** | Calls only Affiliate API 2.0 with **your** credentials (`UDEMY_CLIENT_ID`/`UDEMY_CLIENT_SECRET`). Never udemy.com HTML | udemy.com is Cloudflare-protected and its ToS prohibit scraping. The Affiliate API may have been retired. robots.txt may disallow `/api-2.0/`, and the adapter then refuses to run even with credentials. Without credentials it makes zero requests |

Safety rules applied to every opt-in source (in code, not just in config): it stays disabled unless
`enabled: true`. robots.txt must allow the exact path, even if `http.respect_robots` is off, and an
unreadable robots.txt counts as a disallow. It makes **no retries**. The whole source stops on the first 401/403/407/429,
5xx, captcha, or Cloudflare/Incapsula/PerimeterX/DataDome challenge, or when HTML arrives where JSON was expected.
There are ≥ 10 s (10–15 s with jitter) between requests, and config can only make that slower. At most 50 requests per run (`max_requests`). Credentials
are sent in headers or form data only, and are never stored in `course_raw_responses` or logs.
These rules follow the owner's instruction: *"don't do anything that will get my IP blocked
or lead to legal action."* Leave these sources off unless you have permission.

## Course field caveats

* **Cost** is never guessed. A foreign currency gives null (no FX conversion). "+ GST" gives null, with the listed text in
  `cost_note`. The "free platform" rule (cost 0 when no price is shown) is used only for platforms whose own
  policy is that all courses are free to learn: Microsoft Learn, SWAYAM, NPTEL, IBM SkillsBuild,
  Google Skillshop, Infosys Springboard. Coursera cost is always null because the API has no prices (audit
  availability is not in the data).
* **Hours** are only computed from explicit figures. Ranges ("2–3 hrs/week") give null rather than a midpoint.
  "12 weeks" alone gives null, and so do NPTEL/SWAYAM week-based durations. Expect low hours coverage for those portals.
* **Languages** come only from metadata. A Hindi-script title does not by itself make a course `hi`.
  Coursera uses `primaryLanguages`, and subtitles go in `notes` only. NIELIT tables usually have no language column, so null.
* **Device** is always null. No source states phone vs computer. Microsoft Learn modules run in a
  browser, but many units need a desktop, so this is left to human curation (`shared/curated`).
* **Title**: `hi` = `en` = the source title. Nothing is translated.
* **Credential** is set only when the source names one: MS Learn badge/trophy, or JSON-LD
  `educationalCredentialAwarded`.
* **Recognition** comes from a provider table in config. It says who issues or backs the certificate, not
  whether employers value it. Courses from a named partner on Coursera/edX (e.g. "IBM (Coursera)") take the partner's category.
* Listing pages can also contain unrelated courses (NIELIT centre lists, Microsoft Learn filters).
  They are stored, but `courses.jsonl` by default contains only courses that got at least one skill tag.
* Challenge detection is conservative: a small page mentioning "captcha" or "access denied" stops the
  source for that run (a false stop is preferred over hammering a site).

## Skill tagging caveats

* Keyword matching only. It has no understanding of negation ("no Excel needed" still tags Excel) or of
  sense ("we **excel** at service" tags Excel. "excellent" does not). Quality depends on the
  keyword lists in `shared/taxonomy/skills.yaml`, which should stay specific.
* Devanagari: the word boundaries are Unicode-aware. Nukta and chandrabindu variants are
  folded, but other spelling variants (हिंदी/हिन्दी, डाटा/डेटा) must be listed as separate keywords.
  Romanised Hindi only matches if listed.
* Roles: a title match is strong. The description-only fallback (used when no title matches) is weak, because
  a description can mention another role's keywords. `posting_roles.method` records which rule
  was used, so weak matches can be filtered downstream.
* Demand counts depend on the jobs dataset's own limits (see above): mostly Jaipur/Lucknow,
  four role families filtered at parse time, and a small N. Remote postings with no city are not in
  `skill_demand.csv`. `share` over a handful of postings is noisy, so check `postings_total`.
* The tests use their own small taxonomy (`tests/fixtures/taxonomy/`). The real
  `shared/taxonomy/*.yaml` was still being written when this was built, so `tag` has not been run
  against it. The role ids in `tagging.role_family_to_role` are candidates that must be checked against the final roles.yaml.

## Firecrawl (paid third-party API) - caveats

* **Disabled by default.** It also needs `FIRECRAWL_API_KEY`, and without it the adapter makes zero requests. **It costs
  money:** every call uses Firecrawl credits. JSON-mode scrapes cost several credits each (Firecrawl's docs say JSON
  mode adds 4 credits per page), and search costs credits too. A run is capped at `max_requests` (300) API calls and
  `max_scrapes_per_domain` (40). Check the summary line (`firecrawl calls: search=.. scrape=..;
  credits used: ..`) and the `firecrawl_call` log events.
* **Terms still apply.** Firecrawl's own terms of service apply to your account. Having a third party fetch a page
  for you does **not** remove the target site's Terms of Service: Coursera, edX and Udemy restrict automated
  access, and scraping them through Firecrawl carries the same legal risk as scraping them directly. Keep
  such domains out of `firecrawl.domains` unless you have permission. The government portals and Microsoft
  Learn are the lower-risk targets.
* **What the adapter does to limit risk.** It checks the target's robots.txt before every scrape. It always sends `proxy: "basic"`
  (Firecrawl's v2 default is `"auto"`, which may retry through stealth proxies). It never sends stealth/enhanced
  proxies, browser actions, profiles, cookies or location spoofing. It never crawls or maps sites, and it drops a domain on the first
  blocked/captcha result.
* **Cached content.** `maxAge` (default 2 days) lets Firecrawl answer from its own cache. That is cheaper and
  puts no load on the target, but the data can be up to 2 days old. `metadata.cacheState` in the stored raw shows
  whether the cache was hit.
* **LLM extraction.** The JSON is produced by Firecrawl's LLM from the page. The schema and prompt ask for values
  only when stated, and the normal rules then apply (INR only, never convert, hours only from explicit
  numbers, languages only when stated). An LLM can still misread or invent a value. Treat Firecrawl records
  as unverified (`verified: false`). `notes` says `extracted by Firecrawl LLM json mode`. Listed skills are
  appended to `description` so the tagger can see them.
* **Search results** are filtered to the configured domain plus a per-domain URL pattern (e.g. `/learn/` on
  Coursera) to skip blog and article pages. The patterns are guesses.
* **Nothing was tested live.** The request and response shapes follow Firecrawl's v2 docs and OpenAPI
  (search → `data.web[]`, scrape → `data.json` + `data.metadata.statusCode`, `creditsUsed`). They were checked only
  against the hand-made fixtures in `tests/fixtures/courses/firecrawl_*.json`. A single
  `curl https://api.firecrawl.dev/` from the build sandbox on 2026-09-24 failed with
  `CONNECT tunnel failed, response 403` (the sandbox proxy blocks it), and no API key was available.
  In the sandbox, the target sites' robots.txt is also unreachable, and by the existing rule
  (unreachable = disallow) every scrape would be skipped. On a normal network, the first run should
  be `--dry-run`, then `--limit 5`.

# Firecrawl job data (`source = firecrawl_jobs`)

## Where it comes from

* **Seed files** (`seed/firecrawl_jobs/`, imported with `import-firecrawl-seed`). A separate collector writes one
  file per tool call: Firecrawl scrapes of job-board **listing pages** (JSON extraction of the posting cards),
  Firecrawl searches, and Parallel web searches. Snapshot on 2026-09-24, while the collector was still running:
  * 11 files (9 scrapes, 1 Firecrawl search, 1 Parallel search);
  * 108 cards parsed and 100 kept (7 in another city, 1 senior title);
  * 98 left after dedupe, of which 79 have a roles.yaml role and are counted in the demand CSVs.
  One Indeed scrape failed (`error`: all engines failed), so it gave 0 postings. The Firecrawl search returned
  only listing pages, so it also gave 0 postings.
* **The live adapter** (`sources.firecrawl_jobs`, disabled). It covers naukri.com, in.indeed.com, apna.co,
  workindia.in, shine.com, timesjobs.com, foundit.in, internshala.com and ncs.gov.in, with listing pages first
  (see README).

## Legal / ToS

These job boards' Terms of Service restrict or prohibit automated collection. Having Firecrawl (a third party)
fetch the page does **not** change that, and Firecrawl's own terms also apply. Using this data, and
enabling the adapter, is **the project owner's choice and responsibility**. Keep volumes small (the caps
default to 220 calls and 35 scrapes per domain per run). Use the data only in aggregate (skill/role demand
counts). Do not republish individual postings.

Individual postings: `exports/job_listings.csv` (CONTRACT §4b) contains **only** sources listed in
`config.yaml` `exports.listable_sources` (government NCS, employers' own career pages / public ATS APIs). Postings
from job boards (including everything imported via `firecrawl_jobs` / `parallel_jobs`) never go into it; they
only feed the counts (`role_demand.csv`, `skill_demand.csv`, `job_post_counts.csv`). Add a source to the list only
after checking that its terms allow showing and linking individual postings.

**Owner decision, 2026-09-28:** the owner chose to list postings from **all** sources, job boards included,
accepting the terms-of-use risk (e.g. takedown requests). `listable_sources` in `config.yaml` and
`COURSEDIGI_LISTABLE_SOURCES` in `deploy/Dockerfile` therefore include the board sources. Still only short facts
(title, employer, area, salary text, experience, date) plus a link to the original are shown; descriptions,
phone numbers, e-mails and names are never stored. Many board links open a listing page rather than a single ad.
To revert: drop the board sources from both lists and re-export.

**Owner decision, 2026-09-29:** the owner chose to collect entry-level postings for 10 new cities (Pune, Ahmedabad,
Kolkata, Chennai, Nagpur, Surat, Varanasi, Ranchi, Bhubaneswar, Guwahati) from **Indeed India, Naukri and the
National Career Service** through Apify actors, accepting the job boards' terms-of-use risk, on a hard budget of
$3.50 (Apify free tier). The existing 10 cities were deliberately not refreshed. The postings keep their board as
`source` (`indeed`, `naukri`, `ncs`) and are listed like other board postings. See "Apify job data" below and
`seed/apify_jobs/MANIFEST.md`.

The adapter never uses stealth proxies, browser actions, logins or cookies. It checks the target's robots.txt
and stops a domain on the first block.

## PII

Scrape requests always send `redactPII: true`. On top of that, e-mail addresses and Indian phone numbers
(mobiles, `+91`/STD landlines, 1800 numbers) are replaced with `[redacted]`:
* in every text value of a response before it is stored (URL-valued fields are left alone, so job ids survive);
* again in every posting field at parse time.

The tests assert that no e-mail/phone pattern ends up in postings or stored raws. Names of recruiters can
still appear in free text if a card shows them. The seed files on disk are stored as the collector wrote them.

## Bias: a sample, not a census

* **Listing pages favour what boards show first**: promoted/featured ads, recently refreshed posts, and big
  recruiters and consultancies that post many similar ads. One listing page shows about 10–25 cards, so counts reflect
  the board's ranking, not the market. In the 2026-09-24 snapshot, 25 of 79 counted postings are Lucknow telecaller
  ads, because that is what was scraped, not because telecalling dominates Lucknow.
* **The keyword × city choice decides the role mix.** `role_demand.csv` from this source tells you what was looked
  for as much as what exists. Compare roles only within the same collection plan. `role_coverage.csv` records
  which roles were searched in each city. With the Firecrawl seed alone, Jaipur had 38 of 75 roles sampled and
  Lucknow 31 of 75 (after the Parallel top-up below: **Jaipur 63/75, Lucknow 56/75**), because Firecrawl credits ran out: most trade, healthcare and agriculture roles were never searched
  (0064–0066 were never executed; 0005, 0012, 0033, 0039, 0040, 0043, 0055 and 0056 failed or came back blank,
  and don't count). A role that is missing from `role_demand.csv` but has `sampled=0` is **unknown**, not zero.
  A few roles were searched and still got 0 postings (Jaipur `manual_tester`; Lucknow `primary_teacher`,
  `phlebotomist`, `ac_technician`, `beauty_therapist`), usually because the listing page's cards matched other
  roles' keywords or were outside the city.
* **Online boards under-represent informal and trade jobs** (electricians, helpers, tailors, shop staff hired
  via WhatsApp, word of mouth, local agents). They over-represent BPO/telecalling, sales and office work.
* **Weak search hits** (search results accepted as single job ads) have only a title, maybe a company and a
  snippet: no salary, often no experience. The title heuristics can mislabel an aggregator page. Their share is
  small, and `parse_search_hits: false` drops them.
* **LLM extraction.** Card fields come from Firecrawl's LLM. It can merge or mis-split cards, or put a
  skill into the wrong field. Salary and experience are parsed only from the copied text, never guessed.
  `skills_listed` sometimes holds non-skills ("Part Time", "BCom", "Remote"). The tagger ignores anything
  that is not a taxonomy keyword.
* **Locations.** A card whose location names another city (Prayagraj ads on a Lucknow page) is dropped. A card with
  no location is assigned the page's city.
* **Duplicates.** The same ad often appears on several boards or pages. `dedupe` links near-duplicates with the same
  description, but cross-board reposts with different snippets can survive, which inflates counts slightly.

# Parallel web-search job data (`source = parallel_jobs`)

Added 2026-09-24, after Firecrawl credits ran out (HTTP 402). Details and the per-file list are in
`seed/parallel_jobs/MANIFEST.md`.

## Method

* **Tool:** Parallel Search MCP `web_search` (free tier), one call per role x city for roles that had `sampled=0`,
  with 3 queries per call (English keyword, Hindi/Hinglish or portal-hinted variant, "vacancy <city> salary"). Calls were
  paced and backed off on rate limits (60 s, then 120 s). The run stopped after 3 consecutive rate-limit errors.
  Result: 52 calls, 39 successful (1 accidental duplicate), 13 rate-limited, **38 seed files**.
* **What a result is:** a search-index entry for a job-board page (mostly listing pages on myworkapp.in, apna.co,
  Indeed, SimplyHired, Quikr, Glassdoor, WorkIndia, Naukri, jobhai) with `excerpts` of that page's text. We never
  fetch the pages ourselves.
* **Extraction:** the collector read the excerpts and copied the job cards into `extracted.postings`
  (literal values only, one per card, target city only, repeats and obvious spam skipped, no personal names, phones
  or e-mails, private-person "companies" written as `[individual]`). `import-firecrawl-seed` stores those files as
  source `parallel_jobs`, and `parse` turns the cards into postings with the same normalisation as Firecrawl cards
  (`sources/parallel_jobs.py`). Parallel files without `extracted` keep the old weak-hit behaviour under
  `firecrawl_jobs`.
* **Coverage rule:** a successful call (`results` list returned, no error) marks that role x city `sampled=1` in
  `role_coverage.csv` even when it produced 0 postings for the role. Rate-limited calls do not count.
* **Portal counts:** the portal's own headline for that role and city ("39 live tailor jobs in Lucknow") goes to the
  `portal_counts` table and `exports/portal_counts.csv`. It is **not** used in `role_demand.csv` / `skill_demand.csv`.
  It is kept as a possible future signal, and would need per-portal normalisation first: portals count differently,
  pad city pages with other cities (apna's "Jaipur AC technician" page leads with New Delhi cards), overlap each
  other, and include expired or duplicate ads.

## Result (2026-09-24 rebuild: Firecrawl seed + Parallel seed)

* 450 cards copied (Jaipur 279, Lucknow 171). They give 412 postings (253 / 159) and 405 canonical after dedupe. 248
  of these get a roles.yaml role.
* All sources together: 944 canonical postings, of which 657 are counted in `role_demand.csv` (Jaipur 376, was 225;
  Lucknow 281, was 184). The demand window now starts on 2026-03-01 because some Quikr cards are dated March-April 2026.
* `role_coverage.csv`: **Jaipur 63/75 sampled (was 38), Lucknow 56/75 (was 31)**. Still never searched: Jaipur
  `four_wheeler_technician, ev_technician, construction_worker_skilled, autocad_draughtsman, mobile_repair_technician,
  telecom_tower_technician, digital_marketing_executive, junior_web_developer, junior_data_analyst, agri_input_sales,
  dairy_farm_supervisor, cctv_technician`. Lucknow `network_support, automation_tester, home_tutor, teaching_assistant,
  fnb_steward, fitter, four_wheeler_technician, ev_technician, construction_worker_skilled, site_supervisor,
  autocad_draughtsman, mobile_repair_technician, fibre_technician, telecom_tower_technician, hair_stylist, video_editor,
  junior_software_developer, junior_data_analyst, agri_input_sales` (a few of them are `sampled=1` only through
  condition (b), because postings found for other searches were tagged with them).
* Searched but 0 postings for the role: `bank_bc_agent`, `home_health_aide`, `forklift_operator` and
  `sewing_machine_operator` in both cities, Jaipur `electronics_repair_technician`, Lucknow `preschool_teacher`
  (its cards were tagged `primary_teacher`). Online boards barely list these jobs, which says little about real demand.

## Biases specific to this source

* **Search-index excerpts are not full listings.** An excerpt holds the first few (3-20) cards of a page, is often
  cut mid-card, and can be days to months old (the index's copy, not the live page). Per-role numbers are small
  **samples** of what the index happened to surface, not counts of open jobs.
* **One aggregator dominates:** myworkapp.in supplies 45% of the cards, and its category and locality pages repeat
  the same small shops (e.g. "Royal Discount Master" appears on the eye-wear, clothes and retail pages). Identical cards
  collapse to one posting, but the shop mix reflects MyWork's catalogue.
* **Cards come from pages about other roles too:** a "tailor" search returns MyWork "eye wear jobs" pages with
  shop-assistant cards. They are kept and tagged by title, so a search for role X also adds postings for roles Y and Z.
* **Hand extraction:** a person or model copied the cards. Errors in splitting title, company and locality are
  possible when the excerpt runs cards together (apna "Tailor House of Ginija Chandralok" was kept only as a snippet).
  Salaries are copied verbatim. Gig-delivery "₹35k-1L" figures are earning claims, not wages.
* **Spam filtering is judgement:** "ground staff 35k-65k", "WFH packing", clickbait delivery ads, bulk "5000+ guards" ads
  and the myworkapp *company* pages that list implausible roles (for example "Cab Driver" at a bank for over ₹1 lakh a
  month) were skipped. Borderline ads were kept.
* **ToS:** the excerpts come from job boards whose terms restrict automated collection. The same rules as for
  Firecrawl data apply: aggregate use only, and do not republish individual postings.

## PII

Every text value of the stored tool response has e-mails and phone numbers replaced with `[redacted]`. Phone-like
numbers inside URLs become `phone-redacted`, and "Contact person - <name>" is redacted. The importer scrubs again
(`redact_pii_json`), and so does the parser (`scrub_pii`). A scan of `seed/` and `exports/` for e-mail addresses and
10-digit Indian mobile numbers finds nothing. `tests/test_parallel_jobs.py` asserts that postings, raws and
`portal_counts.csv` stay PII-free.

# Apify job data (sources `indeed`, `naukri`, `ncs` via raw source `apify_jobs`)

Added 2026-09-29/30 for the 10 new cities (owner decision 2026-09-29, see "Legal / ToS" above). Per-run details and
costs are in `seed/apify_jobs/MANIFEST.md`; the format and importer are described in README.md ("Apify job seed").
Agra was added on 2026-10-01 with the same method (Indeed + Naukri, 12 runs, about $0.03; files 0122–0133).
An ad listed in several cities is counted once, so a few multi-city Naukri ads moved from Varanasi / Kolkata to Agra.
A deeper collection for all cities except Jaipur and Lucknow followed on 2026-10-02/03 (Indeed up to 100 per query group,
Naukri 50 for Delhi, Mumbai, Bengaluru, Hyderabad, Patna, Bhopal, Indore and Kanpur, 25 elsewhere; 228 runs, about $1.27;
files 0134–0517). 22 items whose employer was a private person's name were removed after a hand review.

## Method

* **Actors:** `valig/indeed-jobs-scraper` (Indeed India, search results only), `valig/naukri-jobs-scraper` (search
  mode only; the detail / contact modes were never used) and `jobsapi/ncs-jobs-search-scraper` (National Career
  Service search). Every run had a `maxTotalChargeUsd` cap and 256 MB memory.
* **Queries:** the 21 priority roles were batched into 6 keyword groups per city and board (trades-electrical,
  trades-mechanical, office, calling/sales, accounts/cashier/pharmacy, tutor/teacher/social media/hardware/tailor).
  Indeed: `title:(a or "b c" ...)` restricted to job titles, posted in the last 14 days, up to 10 ads per role
  (Pune used a plain OR query that also matched descriptions and returned more off-role ads). Naukri: comma-separated
  keywords, `experience: 0`, posted in the last 30 days, newest first, up to 10-15 ads per role. Naukri's
  tutor/teacher/social-media group was dropped after Chennai/Nagpur because it returned mostly internships and SEO
  ads. **123 runs, 121 seed files, estimated spend $0.75** of the $3.50 budget (listed per-item price x items + one
  start event per run; the MCP run record does not expose the billed amount).
* **NCS:** tested first (Pune, 10 items, worked). In practice most NCS "fresher" results are multi-city "DSA bank"
  ads whose title carries a recruiter's name and phone number; Kolkata ("technician": 0, "ITI": 1 irrelevant) and
  Varanasi (15 items, 14 of them such ads) gave almost nothing, so NCS was not run for the other 5 cities.
  NCS contributes only a handful of Pune / Ahmedabad postings (mostly Monster reposts).
* **Kept fields:** job id, title, employer, city/area, salary text, experience text, employment type, posted date,
  job URL. No descriptions, recruiter names, contact details, addresses or applicant data.
* **Location:** Indeed ads count for a city when their coordinates are within 45 km of the city centre; Naukri ads
  when the job URL names the city (Naukri's location search also returns ads from other cities, e.g. almost the whole
  Guwahati trades search); NCS ads when one of their locations names the city. Others are written as
  "(outside the city)" and dropped by the normal city filter.
* **Window:** items posted more than 30 days before the run are dropped at parse time
  (`sources.apify_jobs.max_age_days`).

## Result

* 1,732 items stored in 121 files. After the city / seniority / experience filters there are 1,460 board postings
  (the same ad returned by two keyword groups is one posting). After `dedupe`, 1,352 are canonical. 947 of those get a
  roles.yaml role and are counted in `role_demand.csv`, and 938 are in `job_listings.csv` (at most 25 per city and
  role; 2 Indeed links whose job key looks like a phone number are dropped by the URL rule).
* Per city (canonical postings with a role; Indeed / Naukri / NCS): Pune 98 / 106 / 4, Ahmedabad 82 / 73 / 1,
  Chennai 140 / 68 / 0, Kolkata 66 / 41 / 0, Nagpur 27 / 42 / 0, Surat 43 / 29 / 0, Bhubaneswar 28 / 29 / 0,
  Varanasi 7 / 15 / 0, Ranchi 4 / 17 / 0, Guwahati 15 / 12 / 0.
* The demand window is now 2026-07-02..2026-09-30 (it follows the newest posting). For the original 10 cities this
  drops the two postings dated 2026-06-27 / 06-30 (Bengaluru telecaller 13 -> 12, Lucknow primary_teacher 10 -> 9);
  every other existing-city row is unchanged.

## Biases and caveats

* **Board mix, not the market.** Naukri is dominated by white-collar / BPO / sales ads and by a few consultancies
  that post the same set of generic ads in every city (e.g. one recruiter's "Any Fresher", "Telecaller - Malayalam",
  "D. Pharm Fresher" series). Indeed carries many more small-employer trade ads (electrician, fitter, cashier).
  Counts compare roles within one city and one collection plan only.
* **Small cities are thin.** Varanasi, Ranchi and Guwahati returned very few Indeed ads (0-6 per group); many
  roles there are `sampled=1` with 0 postings, which means "searched, found nothing on these boards", not "no jobs".
* **Duplicates.** The same Naukri ad often appears in several keyword groups (one posting, same id); cross-board
  copies with identical title + employer + city are linked by `dedupe`. Consultancies re-posting one vacancy under
  slightly different titles are not merged.
* **Salaries** are the boards' text: Indeed's structured ranges (some are Indeed's own estimates with odd decimals,
  rounded to whole rupees), Naukri's annual "Lacs" bands.
* **ToS:** Indeed's and Naukri's terms restrict automated collection; using a third-party actor does not change that.
  This is the owner's documented choice (2026-09-29).

## PII

Every stored text value was run through an e-mail / Indian phone (mobile, +91, landline, 1800) redaction. Items whose
title or employer contained a phone or e-mail, whose title solicits direct contact ("CALL HR <name>", numbers written
with the letter O), or whose "employer" is a private person's name were dropped entirely (not just redacted). The
importer (`redact_pii_json`) and the parser (`scrub_pii`) scrub again. A boundary-aware scan of all 1,732 stored items
finds no e-mail address or phone number (the only pattern hits are 16-character hex Indeed job keys inside URLs;
`job_listings.csv` drops those two links by rule).

