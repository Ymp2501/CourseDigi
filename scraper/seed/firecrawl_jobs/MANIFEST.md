# Firecrawl job-postings sample — MANIFEST

Collected 2026-09-24 for CourseDigi (Jaipur, Lucknow; entry level 0–2 yrs / fresher). Format of every `*.json` here: `coursedigi.firecrawl_jobs.v1` (one file per tool call).

## Summary

- Tool calls: **66** (61 `firecrawl_scrape`, 3 `firecrawl_search`, 2 `parallel_web_search`). Firecrawl credits used (from responses): **494**. Collection **stopped at call 0064: Firecrawl returned 'Insufficient credits'**. 0064–0066 were not executed.
- Postings extracted: 747 raw rows → **713 unique** (by `job_url`) → **668 unique postings whose location contains the target city** (Jaipur 358, Lucknow 310). The target of 1,500–3,000 postings was **not reached** because the credits ran out.
- By source (unique, in-city): shine 381, workindia 119, naukri 116, apna 52. By city × source: jaipur/apna 33, jaipur/naukri 71, jaipur/shine 185, jaipur/workindia 69, lucknow/apna 19, lucknow/naukri 45, lucknow/shine 196, lucknow/workindia 50
- Search/discovery files (0002, 0016, 0049 Firecrawl search; 0007 Parallel search) contain listing-page URLs and short snippets, not structured postings. 0007 includes about 20 Jaipur posting fragments (electrician etc.) as free text inside `excerpts`.

## Importer notes (important)

- Postings are at `response.json.postings[]` for scrapes. Keys: title, company, location, experience_text, salary_text, education_text, skills_listed[], employment_type, posted_text, job_url, snippet. The top-level keys `page_ok` and `total_results_text` are also present.
- `response.metadata` has been trimmed to these keys: title, sourceURL, url, statusCode, proxyUsed, cacheState, creditsUsed, scrapeId, error. The SEO meta tags were dropped. `request` for scrapes is the exact parameter set sent (same JSON schema/prompt for every scrape).
- `role_hint` is the listing page that was queried. It is **not** a label: listing pages mix many roles. Classify each posting by title/skills.
- **Filter by location.** apna.co pads thin city pages with jobs from other cities (Noida, Delhi-NCR, Gurugram, Prayagraj, Bikaner...). Shine/Naukri multi-city ads list many cities.
- **Filter by experience.** Shine's '0 to 4 Yrs' is its default bucket. Many Shine rows are 2–25 yrs (manager/HR/BFSI roles). Some obvious spam rows show '16 to >25 Yrs' or 18 countries (BEMCON, Rajput Protection).
- **Dedupe on job_url.** WorkIndia 12th-pass/below-10th pages overlap (0051/0052). The Shine Lucknow data-entry/back-office/customer-care pages share ads.
- **Ignore `snippet` on WorkIndia and 0058 Naukri social-media.** Those snippets read like LLM paraphrase, not page text. On some WorkIndia pages `snippet` is actually the category tag (e.g. 'Field Sales', 'No English Required').
- WorkIndia delivery salaries (Rs 35k–75k) are gig-earning claims shown on the page, not fixed wages.
- redactPII artifacts: `<PRIVATE_PERSON>`, `<US_BANK_NUMBER>`, `<US_SSN>` tokens sometimes replace job-id digits or locality names in URLs/locations. They are harmless; treat them as unknown. I also redacted a few proprietor personal names by hand to `[redacted]`. A regex pass replaced any 10-digit Indian mobile numbers with `[phone]` and emails with `[email]`. A final scan found no residual phones or emails.
- **0055 is a hallucination and must not be imported.** Its postings were moved to `_discarded_hallucinated_postings`, and `postings` is empty.

## Blocked / failed / discarded

- **in.indeed.com: blocked** (0005, 'all scraping engines failed'). I abandoned the domain after the first attempt.
- **myworkapp.in: blocked/unreachable** (0039, 0040). Both requests went out in the same parallel batch, before the first failure was known. I abandoned the domain.
- **shine.com 0043**: 'all engines failed' on one URL, while concurrent Shine requests returned 200. I treated this as a transient failure, not a block, and continued Shine carefully. Shine had no further failures.
- **naukri.com 0055/0056**: medical-coding Lucknow page rendered blank (empty shell, no challenge text). The JSON extractor hallucinated 2 US jobs. The markdown re-check confirmed the blank page, so I discarded both. No other Naukri failures.
- apna.co 0012: HTTP 404 (wrong slug guess), discarded. apna.co 0064–0066 and all later calls: not executed (insufficient credits).
- Parallel Search: 0007 worked; 0033 hit the free-tier rate limit. I backed off and made no further Parallel calls.
- Domain page-scrape counts (limit 35): naukri 16, shine 23, workindia 11, apna 14 (3 not executed), indeed 1, myworkapp 2.

## Rough role mix (unique in-city postings, title keyword match against roles.yaml `job_keywords.en`; 240 unmatched)

| role_id | postings |
|---|---|
| (unmatched: managers, BFSI RMs, generic helpers, interns etc.) | 240 |
| field_sales_executive | 51 |
| telecaller | 36 |
| back_office_executive | 36 |
| bpo_voice_domestic | 34 |
| graphic_designer | 33 |
| delivery_executive | 19 |
| hr_recruiter | 19 |
| security_guard | 18 |
| data_entry_operator | 16 |
| front_desk_receptionist | 16 |
| commis_cook | 14 |
| retail_sales_associate | 13 |
| hair_stylist | 12 |
| housekeeping_attendant | 12 |
| office_assistant | 11 |
| accounts_assistant | 11 |
| digital_marketing_executive | 11 |
| electrician | 7 |
| it_helpdesk | 6 |
| social_media_executive | 6 |
| beauty_therapist | 6 |
| junior_software_developer | 5 |
| mis_executive | 5 |
| computer_operator_hindi | 3 |
| loan_sales_officer | 3 |
| fnb_steward | 3 |
| hotel_front_office | 2 |
| cashier_billing | 2 |
| video_editor | 2 |
| junior_web_developer | 2 |
| welder | 2 |
| network_support | 2 |
| home_tutor | 2 |
| chat_email_support | 1 |
| insurance_advisor | 1 |
| plumber | 1 |
| fitter | 1 |
| inventory_executive | 1 |
| warehouse_associate | 1 |
| teaching_assistant | 1 |
| primary_teacher | 1 |

Roles with zero matched postings: hardware_technician, automation_tester, manual_tester (only about 3 QA titles, some unmatched), ecommerce_executive, bank_bc_agent, general_duty_assistant, home_health_aide, phlebotomist, pharmacy_assistant, medical_records_assistant, preschool_teacher, teaching_assistant, tour_guide_facilitator, forklift_operator, solar_technician, electronics_repair_technician, ac_technician, cnc_operator, quality_inspector, production_operator, two/four-wheeler & EV technician, construction_worker_skilled, site_supervisor, autocad_draughtsman, mobile_repair_technician, fibre_technician, telecom_tower_technician, tailor, sewing_machine_operator, junior_data_analyst, agri_input_sales, dairy_farm_supervisor, cctv_technician (1 CCTV operator). **Most of these were never queried because credits ran out.** Absence here is not evidence of zero demand.

## Known biases

- Portal bias: white-collar/office roles (sales, BPO, back office, HR, design, accounts) dominate Shine/Naukri. Trades and manufacturing (ITI roles), healthcare support, tailoring, agri and telecom field roles barely appear online in these cities. The apna trade pages were thin: AC technician Lucknow had 0 local postings, welder Jaipur 2, plumber Jaipur 1, beautician Lucknow 1. Lab technician Lucknow on Naukri had 1 posting.
- Lucknow looks thinner than Jaipur for trades, teaching, and retail store jobs on every portal. Shine's Lucknow 'retail sales' page is mostly BFSI loan-sales RMs.
- Shine keyword search is loose (e.g. 'mis executive' returns HR/managers), so role pages over-count adjacent roles.
- Recency: WorkIndia pages show postings dated 13–24 Sep 2026. Shine/Naukri include ads up to about 2–3 months old ('3+ weeks ago', '2 months ago'). Apna shows no dates.
- Coverage is uneven: 1 listing page per role×city where queried, and most pages show the first 10–20 results only. Treat the counts as a sample of what is advertised, not market size. `total_results_text` in each file gives the portal's own count, which is a better relative-demand signal.

## Calls

| file | tool | domain | city | role_hint | postings | status | credits | checks |
|---|---|---|---|---|---|---|---|---|
| 0001_naukri_jaipur_data-entry-operator.json | firecrawl_scrape | naukri | jaipur | data_entry_operator | 10 | ok | 9 | 10 postings; all Jaipur, 0-3 yrs; companies plausible (local firms); page title says 184 results; mix of data entry/office asst/accounts titles |
| 0002_multi_lucknow_telecaller-url-discovery.json | firecrawl_search | multi | lucknow | telecaller | 15 results | ok | 4 | URL discovery; 15 results are listing pages (few inline posting snippets); used to learn workindia/apna/indeed URL patterns |
| 0003_workindia_lucknow_telecalling.json | firecrawl_scrape | workindia | lucknow | telecaller | 14 | ok | 9 | 14 postings, all Lucknow localities, posted 23-24/9/2026; category page mixes telecalling with delivery/salesman/CCE; companies plausible; personal-name employers redacted |
| 0004_apna_lucknow_telecaller.json | firecrawl_scrape | apna | lucknow | telecaller | 22 | ok | 9 | 22 postings; 15 Lucknow + 7 Prayagraj (page pads with nearby-city jobs; importer must filter by location); companies plausible; no posted dates on page |
| 0005_indeed_lucknow_telecaller.json | firecrawl_scrape | indeed | lucknow | telecaller | 0 | blocked | - | All scraping engines failed (Indeed blocks automated access) -> domain abandoned per rule; no retry |
| 0006_shine_lucknow_telecaller.json | firecrawl_scrape | shine | lucknow | telecaller | 20 | ok | 9 | 20 postings all Lucknow, 0-4/1-5 yrs; matches page title '39 Telecaller openings'; companies plausible; 1 employer name redacted |
| 0007_multi_jaipur_electrician-ac-cnc.json | parallel_web_search | multi | jaipur | electrician | 10 results | ok | - | Parallel worked (no rate limit). 10 results; useful posting text in myworkapp (9 electrician postings Jaipur), upnextevent (4), indeed excerpt (5), shramin (1 EXPIRED, Apr 2026), apna excerpt (3). Excerpts lightly trimmed of nav boilerplate; foundit excerpt is non-entry-level bank roles; indgovtjobs is national govt notices (not Jaipur) |
| 0008_naukri_jaipur_desktop-support.json | firecrawl_scrape | naukri | jaipur | it_helpdesk | 10 | ok | 9 | 10 postings (page says 10 vacancies); Jaipur present in all locations (some multi-city); mix of IT support + BPO/tele; phone in snippet scrubbed |
| 0009_naukri_lucknow_desktop-support.json | firecrawl_scrape | naukri | lucknow | it_helpdesk | 15 | ok | 9 | 15 postings (page says 15); all include Lucknow; mostly BPO/voice rather than IT support -> weak IT-support demand in Lucknow; companies plausible |
| 0010_naukri_jaipur_accountant.json | firecrawl_scrape | naukri | jaipur | accounts_assistant | 6 | ok | 9 | 6 postings extracted of '1-20 of 279' shown (extraction under-counts); all Jaipur; titles/companies plausible (DMart, Genpact, Cyntexa) |
| 0011_naukri_lucknow_accountant.json | firecrawl_scrape | naukri | lucknow | accounts_assistant | 10 | ok | 9 | 10 postings of 105; all Lucknow; plausible (Genpact, AU SFB); includes an asst professor + CA role (non-target) |
| 0012_apna_jaipur_delivery-boy.json | firecrawl_scrape | apna | jaipur | delivery_executive | 0 | discarded | 9 | HTTP 404 (bad slug guess), 0 postings; not a block |
| 0013_apna_lucknow_security-guard.json | firecrawl_scrape | apna | lucknow | security_guard | 13 | ok | 9 | 13 postings but only 3 in Lucknow; rest padded from Noida/Delhi/Ghaziabad/Prayagraj/Varanasi etc. -> importer must filter by location; job-id digits were mis-redacted as <US_SSN> by redactPII |
| 0014_shine_lucknow_data-entry-operator.json | firecrawl_scrape | shine | lucknow | data_entry_operator | 20 | ok | 9 | 20 postings, all Lucknow; page says 59; one obvious spam listing (BEMCON 'Data Engineer' 16-25 yrs, 18 global locations) - importer should drop exp>2 anyway |
| 0015_workindia_jaipur_delivery.json | firecrawl_scrape | workindia | jaipur | delivery_executive | 11 | ok | 9 | 11 postings all Jaipur localities posted 24/9/2026; SUSPICIOUS: 'snippet' strings look LLM-generated (not page text) and salaries Rs 50-58k/month are gig-earning claims shown on page; one experience field mis-redacted |
| 0016_workindia_jaipur_url-discovery.json | firecrawl_search | workindia | jaipur | - | 30 results | ok | 6 | URL-slug discovery for workindia category pages; 30 results, several descriptions contain inline posting titles/salaries (Jaipur) |
| 0017_shine_jaipur_data-entry-operator.json | firecrawl_scrape | shine | jaipur | data_entry_operator | 20 | ok | 9 | 20 postings of 134, all Jaipur; plausible; same BEMCON spam listing (16-25 yrs) and a few WFH/part-time data-entry ads of doubtful legitimacy |
| 0018_shine_jaipur_telecaller.json | firecrawl_scrape | shine | jaipur | telecaller | 20 | ok | 9 | 20 postings of 45, all Jaipur; plausible (SK Finance, Chirayu Hospital etc.) |
| 0019_shine_jaipur_field-sales-executive.json | firecrawl_scrape | shine | jaipur | field_sales_executive | 20 | ok | 9 | 20 postings of 329, all include Jaipur; plausible (Paytm, Rentokil, Dainik Bhaskar); several need 1-6 yrs |
| 0020_shine_lucknow_field-sales-executive.json | firecrawl_scrape | shine | lucknow | field_sales_executive | 20 | ok | 9 | 20 postings of 193, all include Lucknow; first 9 are 'Actively Hiring' multi-city insurance-agency manager ads with 2-10 yrs (not entry-level); one exp '24 to >25 Yrs' looks like page data error |
| 0021_shine_jaipur_back-office-executive.json | firecrawl_scrape | shine | jaipur | back_office_executive | 20 | ok | 9 | 20 postings of 88, all Jaipur; plausible (TP, Kedia Group); some part-time/online ads of doubtful legitimacy |
| 0022_shine_lucknow_back-office-executive.json | firecrawl_scrape | shine | lucknow | back_office_executive | 20 | ok | 9 | 20 postings of 31, all include Lucknow; overlaps with 0014 (same Confidential data-entry ads); 2 senior ops-manager ads (5-11 yrs); admin '20-24 yrs' elsewhere is page data |
| 0023_shine_jaipur_receptionist.json | firecrawl_scrape | shine | jaipur | front_desk_receptionist | 12 | ok | 9 | 12 postings = all 12 on page; all Jaipur; plausible (hotels, school, lab) |
| 0024_shine_lucknow_receptionist.json | firecrawl_scrape | shine | lucknow | front_desk_receptionist | 16 | ok | 9 | 16 postings = all 16 on page; all Lucknow; plausible; 1 admin officer with '20 to 24 Yrs' (page data) |
| 0025_shine_jaipur_hr-recruiter.json | firecrawl_scrape | shine | jaipur | hr_recruiter | 20 | ok | 9 | 20 postings of 446, all include Jaipur; mostly HR generalist/manager 2-9 yrs -> few true entry-level (5); one spam multi-country listing; a company name partly redacted by redactPII |
| 0026_shine_lucknow_hr-recruiter.json | firecrawl_scrape | shine | lucknow | hr_recruiter | 20 | ok | 9 | 20 postings of 229, all include Lucknow; mix of fresher HR recruiter/coordinator and senior HR (GM 18+ yrs) - importer must filter by experience |
| 0027_shine_jaipur_graphic-designer.json | firecrawl_scrape | shine | jaipur | graphic_designer | 19 | ok | 9 | 19 postings (position 14 skipped by extractor) of 37; all Jaipur; plausible; mixes video editor/UI roles |
| 0028_shine_lucknow_graphic-designer.json | firecrawl_scrape | shine | lucknow | graphic_designer | 20 | ok | 9 | 20 postings of 27, all Lucknow; plausible small agencies; mostly 0-4 yrs |
| 0029_workindia_jaipur_security-guard.json | firecrawl_scrape | workindia | jaipur | security_guard | 10 | ok | 9 | 10 postings (page title says 38 total); all Jaipur localities, posted 14-24/9/2026; salaries Rs 8-17.5k plausible; 'snippet' holds the English-level tag |
| 0030_workindia_lucknow_security-guard.json | firecrawl_scrape | workindia | lucknow | security_guard | 8 | ok | 9 | 8 postings (title says 24); all Lucknow localities posted 18-24/9/2026; includes watchman, CCTV operator, bouncer |
| 0031_workindia_jaipur_beautician-beauty-parlour.json | firecrawl_scrape | workindia | jaipur | beauty_therapist | 20 | ok | 9 | 20 postings (title says 36); all Jaipur localities posted 13-24/9/2026; mostly hairdresser/barber (hair_stylist) + beautician; SUSPICIOUS: 'snippet' strings appear LLM-paraphrased, ignore snippet |
| 0032_workindia_lucknow_delivery.json | firecrawl_scrape | workindia | lucknow | delivery_executive | 10 | ok | 9 | 10 postings (title says 187); all Lucknow localities posted 23-24/9/2026; gig-earning salary claims (35-75k) as shown on page; snippets appear LLM-generated (ignore) |
| 0033_multi_lucknow_trades-rate-limited.json | parallel_web_search | multi | lucknow | electrician | 0 results | rate_limited | - | Parallel Search free-tier rate limit hit (-32000); backed off, no further Parallel calls |
| 0034_naukri_jaipur_manual-testing.json | firecrawl_scrape | naukri | jaipur | manual_tester | 13 | ok | 9 | 13 postings of 83; all Jaipur; only ~3 are QA/testing, rest trainee engineers; SUSPICIOUS: 2 templated listings have mismatched skills/snippet (Nosegay Public School 'Software Engineer' w/ hotel-cleaning snippet; Load Infotech 'QA Engineer' w/ chef skills) - these mismatches appear to be on Naukri's page itself (low-quality templated ads), treat as noise |
| 0035_naukri_jaipur_fresher-software-developer.json | firecrawl_scrape | naukri | jaipur | junior_software_developer | 10 | ok | 9 | 10 postings (page says 10); all Jaipur; 6 near-duplicate Appic Softwares SEO-style listings; plausible otherwise |
| 0036_naukri_lucknow_digital-marketing.json | firecrawl_scrape | naukri | lucknow | digital_marketing_executive | 19 | ok | 9 | 19 postings of 556; all include Lucknow; many internships; plausible small agencies |
| 0037_apna_jaipur_electrician.json | firecrawl_scrape | apna | jaipur | electrician | 14 | ok | 9 | 14 postings; 8 Jaipur, 6 padded from Delhi-NCR/Gurugram/Alwar/Udaipur (filter by location); companies plausible (L&T, Millborn) |
| 0038_apna_jaipur_cook.json | firecrawl_scrape | apna | jaipur | commis_cook | 12 | ok | 9 | 12 postings, all Jaipur (page says 39); plausible (Marriott, Diggi Hotels, local cafes) |
| 0039_myworkapp_jaipur_electrician.json | firecrawl_scrape | myworkapp | jaipur | electrician | 0 | blocked | - | All scraping engines failed (blocked/unreachable for automated access) -> myworkapp.in abandoned (both requests were issued in the same parallel batch before the first failure was known) |
| 0040_myworkapp_lucknow_electrician.json | firecrawl_scrape | myworkapp | lucknow | electrician | 0 | blocked | - | All scraping engines failed (blocked/unreachable for automated access) -> myworkapp.in abandoned (both requests were issued in the same parallel batch before the first failure was known) |
| 0041_shine_jaipur_mis-executive.json | firecrawl_scrape | shine | jaipur | mis_executive | 20 | ok | 9 | 20 postings of 340, all Jaipur; only ~6 are MIS/ops entry roles, rest HR/mgmt 2-10 yrs (Shine keyword match is loose) |
| 0042_shine_lucknow_mis-executive.json | firecrawl_scrape | shine | lucknow | mis_executive | 20 | ok | 9 | 20 postings of 159, all include Lucknow; few entry-level MIS (most 2-20 yrs); FW Futureswings 9-20 LPA MIS analyst looks spammy |
| 0043_shine_jaipur_customer-care-executive.json | firecrawl_scrape | shine | jaipur | bpo_voice_domestic | 0 | failed | - | All scraping engines failed. AMBIGUOUS: concurrent Shine requests in same batch returned 200, so treated as a transient engine failure, not a block signal; no retry of this URL |
| 0044_shine_lucknow_customer-care-executive.json | firecrawl_scrape | shine | lucknow | bpo_voice_domestic | 20 | ok | 9 | 20 postings of 263, all Lucknow; plausible (Reliance Jio, Startek, TP, Titan); job-code digits in Jio titles are requisition ids, not phones |
| 0045_apna_lucknow_ac-technician.json | firecrawl_scrape | apna | lucknow | ac_technician | 1 | ok | 9 | page says 1 vacancy; the single posting is in Ghaziabad (not Lucknow) -> 0 Lucknow AC-technician postings on apna (scarcity signal) |
| 0046_apna_jaipur_plumber.json | firecrawl_scrape | apna | jaipur | plumber | 13 | ok | 9 | 13 postings but only 1 Jaipur plumber (Marriott); 5 Jaipur electricians duplicate 0037; rest padded from Delhi-NCR/Gurugram/Alwar -> plumber demand barely visible online |
| 0047_apna_jaipur_welder.json | firecrawl_scrape | apna | jaipur | welder | 4 | ok | 9 | 4 postings (page says 4); 2 Jaipur, 1 Gurugram, 1 Bikaner; plausible; scarcity signal |
| 0048_apna_lucknow_beautician.json | firecrawl_scrape | apna | lucknow | beauty_therapist | 3 | ok | 9 | 3 postings (page says 3); only 1 Lucknow (salon name partly redacted by redactPII), 2 Ghaziabad/Noida -> scarcity signal |
| 0049_workindia_lucknow_url-discovery.json | firecrawl_search | workindia | lucknow | - | 10 results | ok | 2 | URL-slug discovery for workindia Lucknow pages; 10 results; some descriptions carry inline posting titles/salaries |
| 0050_workindia_lucknow_10th-pass-fresher.json | firecrawl_scrape | workindia | lucknow | - | 10 | ok | 9 | 10 postings, mixed roles (field sales, retail, office boy, electrician, telecaller, guard), all Lucknow, posted 24/9/2026; 'snippet' = WorkIndia category tag; one proprietor personal name redacted manually |
| 0051_workindia_jaipur_12th-pass.json | firecrawl_scrape | workindia | jaipur | - | 20 | ok | 9 | 20 postings, mixed roles (sales, cook/chef, housekeeping, carpenter, mechanic, helpers), all Jaipur, posted 24/9/2026; SUSPICIOUS: snippets look LLM-paraphrased (ignore snippet); overlaps with 0052 |
| 0052_workindia_jaipur_below-10th-pass.json | firecrawl_scrape | workindia | jaipur | - | 20 | ok | 9 | 20 postings, mixed low-education roles, all Jaipur, posted 24/9/2026; ~11 overlap with 0051 (same job_url) - importer should dedupe on job_url; proprietor personal name redacted manually |
| 0053_workindia_lucknow_back-office.json | firecrawl_scrape | workindia | lucknow | back_office_executive | 10 | ok | 9 | 10 postings (title says 68); all Lucknow; mix of warehouse/inventory/data entry/admin; 2 locality fields mis-redacted as <PRIVATE_PERSON>; snippets look LLM-paraphrased (ignore) |
| 0054_naukri_jaipur_network-engineer.json | firecrawl_scrape | naukri | jaipur | network_support | 13 | ok | 9 | 13 postings (page says 13), all Jaipur; ~6 genuine IT/network support; Nosegay Public School templated listing w/ mismatched HVAC/hotel skills again (noise); one education field contains an HTML fragment (page data) |
| 0055_naukri_lucknow_medical-coding.json | firecrawl_scrape | naukri | lucknow | medical_records_assistant | 0 | discarded | 9 | HALLUCINATED: page did not render (no title metadata); JSON extractor invented 2 US postings (San Francisco/New York, example.com URLs). Postings must NOT be imported. Re-checked once in 0056 (markdown) -> blank page shell |
| 0056_naukri_lucknow_medical-coding-recheck.json | firecrawl_scrape | naukri | lucknow | medical_records_assistant | 0 | discarded | 5 | Markdown re-check of 0055: page body is an empty shell (only a transparent image); JS did not render. No challenge/captcha text visible; treated as render failure; 0 postings |
| 0057_naukri_lucknow_lab-technician.json | firecrawl_scrape | naukri | lucknow | phlebotomist | 1 | ok | 9 | 1 posting (page says 1 of 1; soil-testing lab, not medical) -> near-zero online demand for lab/phlebotomy freshers in Lucknow on Naukri |
| 0058_naukri_jaipur_social-media-marketing.json | firecrawl_scrape | naukri | jaipur | social_media_executive | 10 | ok | 9 | 10 postings of 90, all Jaipur; mostly internships; SUSPICIOUS: snippets look LLM-paraphrased and experience format differs from other Naukri pages ('0 to 5 Years') - titles/companies/urls plausible, ignore snippets |
| 0059_shine_jaipur_retail-sales.json | firecrawl_scrape | shine | jaipur | retail_sales_associate | 20 | ok | 9 | 20 postings of 159, all Jaipur; ~10 genuine store/retail sales (DMart, Berger, boutiques), rest housing-loan 'retail sales' RMs; 2 company names mis-redacted as <PRIVATE_PERSON> by redactPII |
| 0060_shine_lucknow_retail-sales.json | firecrawl_scrape | shine | lucknow | retail_sales_associate | 20 | ok | 9 | 20 postings of 72, all include Lucknow; mostly BFSI 'retail sales'/manager roles, only ~3 store-level (shop sales officer, retail executive, cashier) -> store retail barely on Shine in Lucknow |
| 0061_shine_jaipur_teacher.json | firecrawl_scrape | shine | jaipur | primary_teacher | 15 | ok | 9 | 15 postings = all 15 on page; all Jaipur; school/online-tutor/pre-primary mix; UrbanPro items are tuition requests (not employer jobs) |
| 0062_shine_lucknow_teacher.json | firecrawl_scrape | shine | lucknow | primary_teacher | 9 | ok | 9 | 9 postings = all 9 on page; all include Lucknow; only 2-3 actual teaching roles -> school teacher hiring barely on Shine in Lucknow (schools hire offline) |
| 0063_apna_jaipur_housekeeping.json | firecrawl_scrape | apna | jaipur | housekeeping_attendant | 24 | ok | 9 | 24 postings; 11 Jaipur, 1 Pushkar, rest padded (Delhi-NCR, Gurugram, Bikaner, Mount Abu, Balotra...) -> filter by location; plausible (Marriott, local hotels) |
| 0064_apna_jaipur_waiter.json | firecrawl_scrape | apna | jaipur | fnb_steward | 0 | insufficient_credits | - | Firecrawl returned 'Insufficient credits' (402-equivalent); request not executed; ALL scraping stopped per rule |
| 0065_apna_jaipur_cashier.json | firecrawl_scrape | apna | jaipur | cashier_billing | 0 | insufficient_credits | - | Firecrawl returned 'Insufficient credits' (402-equivalent); request not executed; ALL scraping stopped per rule |
| 0066_apna_jaipur_ward-boy.json | firecrawl_scrape | apna | jaipur | general_duty_assistant | 0 | insufficient_credits | - | Firecrawl returned 'Insufficient credits' (402-equivalent); request not executed; ALL scraping stopped per rule |

## 2026-10-26 top-city collection (files 0067-0188)

Collected through the Firecrawl connector of a Claude Code session (no Apify token on the machine) to add listings for
the ten main cities, Jaipur first: Jaipur, Mumbai, Bengaluru, Hyderabad, Chennai, Pune, Delhi, Kolkata, Ahmedabad, Lucknow.

- **122 files, 1,060 cards, about 680 Firecrawl credits** (`creditsUsed` in each file; a few failed or unsaved calls not counted).
  Files per city: Jaipur 40, Mumbai 17, Bengaluru 14, Hyderabad 11, Chennai 11, Pune 8, Delhi 6, Kolkata 5, Ahmedabad 5, Lucknow 5.
- **Source: Naukri search pages** (`<keyword>-jobs-in-<city>?experience=0&jobAge=30`, a few `jobAge=15` or `experience=1`, and
  paginated `jobs-in-<city>-N` pages), plus one Shine page (0067). Every card links to one Naukri job page (`/job-listings-...`).
  Blocked or failing today: Indeed, Apna (proxy errors; a non-basic proxy was not used), WorkIndia, SimplyHired, PlacementIndia;
  Shine returned empty pages for Delhi.
- Same JSON prompt as above with a smaller schema (title, company, location, experience_text, salary_text, posted_text,
  job_url). Files 0067-0083 used `redactPII: true` (it mangled some job ids, those cards were dropped); later files used
  `redactPII: false` (5 instead of 9 credits) and rely on the importer's phone/e-mail scrub.
- **Copied by hand, filtered:** cards located only in a non-CourseDigi city (Noida, Gurugram...), "Remote"-only cards,
  employers that were a private person's name or a phone number, and chartered-accountant/senior roles were left out (each
  file's `checks` says so). On pages without an age filter, "3+ weeks ago" cards whose Naukri id is dated before
  2026-09-11 were removed (they were months-old reposts).
- Result after `import-firecrawl-seed -> parse -> dedupe -> tag -> export`: 877 new rows in `exports/job_listings.csv`
  (852 in the ten cities; 776 collected today, 101 older postings that gained a role from the new `roles.yaml` keywords); 213 older
  rows left the file (July dates outside the 90-day window, or pushed out of a full 25-per-(city, role) group).

## 2026-10-26 second round (files 0189-0208)

Same session, same method and filters as files 0067-0188, aimed at the cities with the fewest pages so far
(Kolkata, Lucknow, Delhi, Ahmedabad) and at Jaipur keywords not tried before (chat process, customer support,
computer operator, MIS executive, digital marketing).

- **20 files, 184 cards, 100 Firecrawl credits.** Files per city: Jaipur 5, Kolkata 4, Delhi 5, Lucknow 3, Ahmedabad 3.
- Delhi pages: only cards that list New Delhi, Delhi NCR or Delhi / NCR were kept (Noida-, Gurugram-, Ghaziabad- and
  Faridabad-only cards were left out).
- 0193 (Ahmedabad office assistant, page 2): Naukri redirected to the unfiltered page, so 17 old reposts were left out.
- 0207 (Jaipur MIS executive): the page showed no posted dates; those rows are dated by `seen_at`.
- Collection stopped when the Firecrawl account ran out of credits (the next five calls returned "Insufficient credits").
- Result after the same pipeline: 101 new rows in `exports/job_listings.csv` (99 in the ten cities: Kolkata 28,
  Delhi 21, Lucknow 20, Jaipur 16, Ahmedabad 11); 18 older rows left the file (all pushed out of a full 25-per-(city, role)
  group by newer rows). `job_listings.csv` now has 3,859 rows.
