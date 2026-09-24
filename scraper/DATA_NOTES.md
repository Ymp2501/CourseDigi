# Data notes

What this dataset contains, what it leaves out, and how far to trust each field.
Last updated 2026-09-24.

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
