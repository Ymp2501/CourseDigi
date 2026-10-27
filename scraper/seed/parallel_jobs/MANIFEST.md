# Parallel Search job-postings sample (MANIFEST)

Collected 2026-09-24 for CourseDigi (Jaipur, Lucknow; entry level / fresher) with the **Parallel Search MCP**
(`web_search`, free tier, one session id). Firecrawl credits had run out (HTTP 402), so this fills the roles that
`exports/role_coverage.csv` listed as `sampled=0`. Format of every `*.json`: `coursedigi.firecrawl_jobs.v1`,
`tool: "parallel_web_search"`, one file per successful call, plus an `extracted` block (see below).

## Summary

- **Calls: 52** (this collection run). **39 succeeded**, **13 were rate-limited** (`-32000 free-tier rate limit`).
  One success was an accidental duplicate of the 0003 query (identical request sent twice in parallel); only
  the later response is stored. So there are **38 files**, one per role x city.
- **Stopped after 3 consecutive rate-limit errors** (60 s, then 120 s back-off), at the Jaipur
  `production_operator` query. Roles never searched in this run: Jaipur 12, Lucknow 19 (the list is in
  DATA_NOTES.md and `role_coverage.csv`).
- **Cards copied from the excerpts: 450** (Jaipur 279, Lucknow 171). After the importer's city/seniority filters
  and id-level de-duplication they give 412 postings (Jaipur 253, Lucknow 159), of which 405 are canonical after
  `dedupe` and 248 get a roles.yaml role.
- **Portal counts: 48** ("39 live tailor jobs in Lucknow", "Billing Cashier Jobs In Jaipur - 209 Verified
  Vacancies", ...), exported to `exports/portal_counts.csv`. They are not used in `role_demand.csv`.
- Card sources (by `source_domain`): myworkapp.in 201, apna.co 98, in.indeed.com 38, simplyhired.co.in 25,
  quikr.com 15, glassdoor.co.in 9, workindia.in 7, jobhai.com 6, naukri.com 6, foundit.in 5, others 40.

## How the files were made

1. One `web_search` call per role x city, with an objective like "Find current entry-level <role> job postings in
   <city>, India (title, employer, salary, experience)" and 3 queries (English keyword, Hindi/Hinglish or portal
   variant, "vacancy <city> salary").
2. `request` = the exact tool input. `response` = the full tool JSON (`search_id`, `results[]` with `url`, `title`,
   `excerpts`). E-mails and phone numbers are replaced with `[redacted]` in every text value, a phone-like 10-digit
   number inside a URL is replaced with `phone-redacted`, and "Contact person - <name>" becomes `[redacted]`.
   `fetched_at` = the time the tool result arrived.
3. `extracted.postings` was written **by hand from the excerpts** (a person or model reading them), following
   these rules:
   * copy only what the excerpt literally says, one posting per job card, and no guessed fields;
   * skip cards outside the target city (Noida, Delhi, Bengaluru, US pages ...);
   * copy apna.co cards (repeated in its FAQ blocks) and the MyWork salary-page duplicates only once;
   * skip obvious spam: "ground staff / ticketing 35k-65k", "work from home packing", dating/camming, "5000+ guards",
     "delivery paisa kamao 60k+", implausible myworkapp *company* pages (e.g. "Cab Driver at ICICI Bank ₹92k-1.41L"),
     and salaries that are clearly typos (₹1,60,000/month for a preschool teacher);
   * no personal names, phones or e-mails. A company field that is a private person's name is written as `[individual]`
     (e.g. "[individual] (Believers Consultancy)");
   * `job_url` = result URL + `#<n>`, because excerpts carry no per-job links. `source_domain` = that URL's host;
   * cards from listing pages of other roles (for example the MyWork "Jobs in Sitapura" page) are kept. The
     tagger decides their role, and `role_hint` only says what was searched.
4. `extracted.portal_counts` = the portal's own headline number for **that role and city**. Generic city totals
   ("2,000+ jobs in Lucknow"), India-wide totals and counts for another role (driver jobs on a forklift search) were
   not recorded, and neither was the templated "1,000+ nursery teacher jobs" claim from schooljobsinindia.com.
5. `checks` = one line with what was skipped and why.

## Caveats (read with DATA_NOTES.md)

- These are **search-index excerpts, not full listing pages**. An excerpt shows the first 3-20 cards of a page,
  often truncated, sometimes weeks old (quikr cards back to March 2026, which moves the demand window start
  to 2026-03-01). Counts are samples of what the index surfaced.
- myworkapp.in dominates (45% of cards). Its locality/category pages ("Jobs in Sitapura", "Eye wear jobs") list the
  same shop cards under several headings; identical cards collapse to one posting id.
- Several searches found **no card for the target role** (forklift, sewing-machine operator, home-health aide, BC/CSP
  agent, appliance repair in Jaipur). The file still counts as "searched" (`sampled=1, postings_found=0`).
- Card salaries are copied as shown. WorkIndia/apna delivery "₹35k-1L" figures are gig-earning claims.
  `*` on apna salaries means "incl. incentives".

## Files

| file | city | role_hint | results | cards copied | portal counts |
|---|---|---|---|---|---|
| 0001_lucknow_tailor.json | lucknow | tailor | 10 | 14 | 4 |
| 0002_jaipur_tailor.json | jaipur | tailor | 10 | 29 | 1 |
| 0003_lucknow_sewing_machine_operator.json | lucknow | sewing_machine_operator | 10 | 7 | 1 |
| 0004_jaipur_sewing_machine_operator.json | jaipur | sewing_machine_operator | 10 | 26 | 1 |
| 0005_jaipur_hardware_technician.json | jaipur | hardware_technician | 10 | 21 | 1 |
| 0006_lucknow_hardware_technician.json | lucknow | hardware_technician | 10 | 12 | 0 |
| 0007_jaipur_cashier_billing.json | jaipur | cashier_billing | 10 | 6 | 1 |
| 0008_jaipur_ecommerce_executive.json | jaipur | ecommerce_executive | 10 | 16 | 0 |
| 0009_lucknow_ecommerce_executive.json | lucknow | ecommerce_executive | 10 | 4 | 2 |
| 0010_jaipur_bank_bc_agent.json | jaipur | bank_bc_agent | 10 | 5 | 1 |
| 0011_lucknow_bank_bc_agent.json | lucknow | bank_bc_agent | 10 | 9 | 1 |
| 0012_jaipur_loan_sales_officer.json | jaipur | loan_sales_officer | 10 | 8 | 1 |
| 0013_lucknow_insurance_advisor.json | lucknow | insurance_advisor | 10 | 9 | 1 |
| 0014_lucknow_general_duty_assistant.json | lucknow | general_duty_assistant | 10 | 11 | 1 |
| 0015_jaipur_general_duty_assistant.json | jaipur | general_duty_assistant | 10 | 17 | 1 |
| 0016_jaipur_home_health_aide.json | jaipur | home_health_aide | 10 | 8 | 1 |
| 0017_lucknow_home_health_aide.json | lucknow | home_health_aide | 10 | 7 | 1 |
| 0018_jaipur_phlebotomist.json | jaipur | phlebotomist | 10 | 19 | 2 |
| 0019_jaipur_pharmacy_assistant.json | jaipur | pharmacy_assistant | 10 | 19 | 3 |
| 0020_lucknow_pharmacy_assistant.json | lucknow | pharmacy_assistant | 10 | 15 | 1 |
| 0021_jaipur_medical_records_assistant.json | jaipur | medical_records_assistant | 10 | 8 | 1 |
| 0022_lucknow_medical_records_assistant.json | lucknow | medical_records_assistant | 10 | 8 | 0 |
| 0023_jaipur_preschool_teacher.json | jaipur | preschool_teacher | 10 | 14 | 2 |
| 0024_lucknow_preschool_teacher.json | lucknow | preschool_teacher | 10 | 12 | 2 |
| 0025_jaipur_tour_guide_facilitator.json | jaipur | tour_guide_facilitator | 10 | 11 | 1 |
| 0026_lucknow_tour_guide_facilitator.json | lucknow | tour_guide_facilitator | 10 | 12 | 2 |
| 0027_jaipur_inventory_executive.json | jaipur | inventory_executive | 10 | 19 | 3 |
| 0028_jaipur_forklift_operator.json | jaipur | forklift_operator | 10 | 5 | 0 |
| 0029_lucknow_forklift_operator.json | lucknow | forklift_operator | 10 | 9 | 0 |
| 0030_jaipur_solar_technician.json | jaipur | solar_technician | 10 | 13 | 2 |
| 0031_lucknow_solar_technician.json | lucknow | solar_technician | 10 | 17 | 2 |
| 0032_jaipur_electronics_repair_technician.json | jaipur | electronics_repair_technician | 10 | 3 | 0 |
| 0033_lucknow_electronics_repair_technician.json | lucknow | electronics_repair_technician | 10 | 14 | 0 |
| 0034_jaipur_ac_technician.json | jaipur | ac_technician | 10 | 2 | 1 |
| 0035_jaipur_cnc_operator.json | jaipur | cnc_operator | 10 | 17 | 4 |
| 0036_lucknow_cnc_operator.json | lucknow | cnc_operator | 10 | 4 | 1 |
| 0037_jaipur_quality_inspector.json | jaipur | quality_inspector | 10 | 13 | 1 |
| 0038_lucknow_quality_inspector.json | lucknow | quality_inspector | 10 | 7 | 1 |


## Run 2 - eight new cities (2026-09-25)

Collected 2026-09-25 for Indore, Bhopal, Patna, Kanpur, Delhi, Mumbai, Bengaluru and Hyderabad with the same tool,
format and rules as run 1 (files `0039`-`0064`). The tool's top-level `session_id` is dropped from every saved
`response`; `request` holds only `objective` and `search_queries`.

- **Order:** breadth-first by role in the priority order electrician, tailor, data_entry_operator, home_tutor,
  field_sales_executive, ... (telecaller was done first for all 8 cities). One call per role x city.
- **Calls: 38.** **26 succeeded** (26 files), **12 were rate-limited** (`-32000 free-tier rate limit`), each followed by a
  5-minute back-off. Collection **stopped after 4 consecutive rate-limit errors** at `hyderabad / tailor`.
- **Covered:** telecaller (8 cities), electrician (8), tailor (7 - not Hyderabad), data_entry_operator (Indore, Bhopal,
  Patna). Not reached: data_entry_operator for the other 5 cities and home_tutor, field_sales_executive,
  social_media_executive, back_office_executive, cnc_operator, plumber, inventory_executive for all 8.
- **Cards copied: 357** (Delhi 62, Bengaluru 60, Bhopal 44, Mumbai 44, Hyderabad 44, Patna 43, Indore 34, Kanpur 26).
  Sources: myworkapp.in 105, apna.co 99, in.indeed.com 65, quikr.com 17, foundit.in 16, workindia.in 15,
  simplyhired.co.in 10, jobhai.com 9, glassdoor.co.in 6, placementindia.com 5, others 10.
- **Portal counts: 46.** One Kanpur count found on an electrician search (Tally jobs) carries its own
  `role_hint: accounts_assistant`.
- **Extra rules used in this run** (on top of run 1):
  * expired or closed postings are skipped and named in `checks`: Glassdoor "Job expired", apna walk-ins whose date
    range has passed, apna "last date to apply" in the past, internshala "Apply By" in the past / "Applications are
    closed", scikey "Job is expired", CEDMAP closing date passed; WorkIndia cards from 2023/2024 are skipped as stale;
  * Delhi means Delhi proper: Noida, Gurgaon, Greater Noida and Ghaziabad cards are skipped; Mumbai keeps MMR
    localities that the portal itself labels Mumbai (Thane, Navi Mumbai, Bhiwandi, Uran ...); Mandideep (Bhopal) and
    Nizamabad (Hyderabad) are skipped;
  * cards whose title is not visible in the excerpt are skipped; so are job-seeker profile lists (kaam24; the
    seekers' names in that excerpt are replaced with `[redacted]`), shop directories (rawdress) and salary-estimate pages;
  * HR first names and "Contact HR <name>-<phone>" in excerpts are replaced with `[redacted]`.
- **Thin results:** tailor searches for Indore, Bhopal, Patna and Kanpur returned only 1-3 tailor cards each; the
  Patna tailor search returned none (its file holds other-role cards from the same pages). Several electrician
  searches drifted to generic ITI pages.
- The literal `+91` left in `0043_delhi_telecaller.json` is WorkIndia's form label ("Enter your mobile number +91"),
  not a number; 10-digit strings starting 6-9 in `0044` / `0048` are parts of Glassdoor / Zoho job ids in URLs.

| file | city | role_hint | results | cards copied | portal counts |
|---|---|---|---|---|---|
| 0039_indore_telecaller.json | indore | telecaller | 10 | 14 | 2 |
| 0040_bhopal_telecaller.json | bhopal | telecaller | 10 | 14 | 2 |
| 0041_patna_telecaller.json | patna | telecaller | 10 | 19 | 5 |
| 0042_kanpur_telecaller.json | kanpur | telecaller | 10 | 16 | 2 |
| 0043_delhi_telecaller.json | delhi | telecaller | 10 | 14 | 3 |
| 0044_mumbai_telecaller.json | mumbai | telecaller | 10 | 13 | 1 |
| 0045_bengaluru_telecaller.json | bengaluru | telecaller | 10 | 23 | 1 |
| 0046_hyderabad_telecaller.json | hyderabad | telecaller | 10 | 19 | 0 |
| 0047_indore_data_entry_operator.json | indore | data_entry_operator | 10 | 8 | 1 |
| 0048_bhopal_data_entry_operator.json | bhopal | data_entry_operator | 10 | 18 | 3 |
| 0049_patna_data_entry_operator.json | patna | data_entry_operator | 10 | 15 | 1 |
| 0050_indore_electrician.json | indore | electrician | 10 | 9 | 2 |
| 0051_bhopal_electrician.json | bhopal | electrician | 10 | 5 | 0 |
| 0052_patna_electrician.json | patna | electrician | 10 | 6 | 0 |
| 0053_kanpur_electrician.json | kanpur | electrician | 10 | 7 | 1 |
| 0054_delhi_electrician.json | delhi | electrician | 10 | 24 | 4 |
| 0055_mumbai_electrician.json | mumbai | electrician | 10 | 16 | 3 |
| 0056_bengaluru_electrician.json | bengaluru | electrician | 10 | 15 | 3 |
| 0057_hyderabad_electrician.json | hyderabad | electrician | 10 | 25 | 3 |
| 0058_indore_tailor.json | indore | tailor | 10 | 3 | 0 |
| 0059_bhopal_tailor.json | bhopal | tailor | 10 | 7 | 0 |
| 0060_patna_tailor.json | patna | tailor | 10 | 3 | 0 |
| 0061_kanpur_tailor.json | kanpur | tailor | 10 | 3 | 0 |
| 0062_delhi_tailor.json | delhi | tailor | 10 | 24 | 3 |
| 0063_mumbai_tailor.json | mumbai | tailor | 10 | 15 | 2 |
| 0064_bengaluru_tailor.json | bengaluru | tailor | 10 | 22 | 4 |

## Agra (added 2026-10-27, `web-job-collector` subagent + tools/parallel_to_seed.py)

Agra had no Apify runs in the 2026-10-26 refresh, so it was searched with the Parallel Search MCP instead:
10 searches (the 6 role groups of the refresh plan, plus one job-app search for the 4 thin groups), files
0065-0074, **37 cards**, newest 2026-10-26. Same copying rules as above; in addition, pages or cards dated before
2026-08-28 were skipped. `response` keeps only the result URL / title / date (no excerpts). Skipped on purpose:
other towns (Mathura, Bharatpur, Firozabad, Noida ...), Quikr cards "posted by Individual", UrbanPro tutor leads,
government notices and gig-earning claims. No fitter, CNC, plumber, mechanic, solar/EV/telecom technician,
pharmacy assistant, tailor or hardware-technician card was found for Agra.
