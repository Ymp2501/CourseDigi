# courses_web.yaml — collection log (Firecrawl)

Date of all calls: **2026-09-24**. Writer: web-course collection agent. Output: `shared/curated/courses_web.yaml` (199 records).

## Summary

- Firecrawl calls: **290** (82 `firecrawl_search`, 208 `firecrawl_scrape`). Plus 1 Parallel `web_fetch` call that failed (free-tier rate limit) — Parallel was not used after that.
- Only default/basic proxy was used. No `stealth`/`enhanced`/`auto` proxy, no browser `actions`, no `profile`, no logins, no crawl/map. `maxAge` left at default (many hits were served from Firecrawl's cache).
- Per-domain page reads stayed within 40 (max: alison.com 40, skillindiadigital.gov.in 38 incl. 1 failed call, udemy.com 36, coursera.org 28).
- **No domain returned 403 / captcha / bot challenge.** Nothing was blocked.
- Only factual metadata stored (title, provider, price, hours, language, level, credential, URL) plus a one-line paraphrased summary in `notes`. No reviews, images, personal data (SIDH pages list training-centre phone numbers/emails and job ads — none were stored).

### Result stats
```
total 199
by provider: [('Alison', 40), ('Skill India Digital Hub', 37), ('Udemy', 36), ('Coursera', 29), ('Great Learning Academy', 19), ('Simplilearn SkillUp', 10), ('SWAYAM', 6), ('Cisco Networking Academy', 4), ('IGNOU', 4), ('HubSpot Academy', 3), ('Microsoft Learn', 3), ('FutureLearn', 3), ('edX', 2), ('IBM SkillsBuild', 2), ('Wadhwani Foundation', 1)]
by field: [('office_admin_hr', 36), ('data_entry_backoffice', 28), ('customer_service_bpo', 27), ('sales_retail_ecommerce', 25), ('bfsi_accounts', 17), ('it_support', 17), ('digital_marketing', 17), ('hospitality_food', 15), ('electrical_electronics', 15), ('healthcare_support', 15), ('software_testing', 9), ('education_teaching', 9), ('logistics_warehouse', 8), ('web_app_dev', 8), ('automotive', 7), ('design_video', 7), ('data_analytics', 7), ('construction_plumbing', 6), ('mobile_telecom', 6), ('beauty_wellness', 6), ('mechanical_manufacturing', 6), ('agriculture_allied', 6), ('apparel_tailoring', 5), ('security_services', 5)]
verified 190 snippet 9
free(cost0) 144 paid>0 4 cost null 51
hindi 53 hindi+free 18
recommendable 111
recognition Counter({'completion': 120, 'government': 47, 'industry': 21, 'university': 11})
field hindi {'agriculture_allied': 0, 'apparel_tailoring': 0, 'automotive': 1, 'beauty_wellness': 2, 'bfsi_accounts': 6, 'construction_plumbing': 2, 'customer_service_bpo': 5, 'data_analytics': 4, 'data_entry_backoffice': 12, 'design_video': 4, 'digital_marketing': 6, 'education_teaching': 0, 'electrical_electronics': 6, 'healthcare_support': 2, 'hospitality_food': 1, 'it_support': 7, 'logistics_warehouse': 1, 'mechanical_manufacturing': 2, 'mobile_telecom': 3, 'office_admin_hr': 12, 'sales_retail_ecommerce': 6, 'security_services': 1, 'software_testing': 4, 'web_app_dev': 3}
```

## Method notes and caveats (read before trusting the data)

1. **Firecrawl JSON extraction can hallucinate on JavaScript-rendered pages.** On pages that had not rendered (SWAYAM preview with no wait; two netacad.com pages without `waitFor`), `formats:["json"]` returned plausible but invented values (e.g. SWAYAM 'Computer Fundamentals' came back as a Coursera data-science course; Cisco 'Digital Awareness' came back as '$199, 10 weeks, Intermediate'; real page: Free, 6 hours, Beginner). These outputs were **discarded**. Mitigations used afterwards: `waitFor` 3–4 s on SPA sites (SIDH, NPTEL, netacad), checking that the extracted title matched the page, asking for verbatim evidence quotes on early calls, and re-checking suspicious pages with `formats:["markdown"]` (IT Essentials and Wadhwani were re-checked this way and confirmed). Values kept in the YAML are page-specific strings (e.g. '5h 38m total length', '1.5-3 Hours (Contains Video)', '2 weeks at 10 hours a week').
2. **SWAYAM (onlinecourses.swayam2.ac.in)** preview pages are JS apps; the Summary tab (duration/language/fees) only appears after a click, which we do not do. SWAYAM/NIOS records are therefore snippet-only (`verified: false`) with null cost/hours/language.
3. **IGNOU programme pages** render course codes/credits/medium but not the 'Duration & Fee' tab → IGNOU records have `cost_inr: null`, `total_hours: null` (verified for title/credits/medium only).
4. **Udemy prices are rendered client-side** and never appeared in scrapes → every paid Udemy course has `cost_inr: null` + a bilingual note ('price changes often… check before buying'). They are stored but not recommendable until a price is filled in. The only Udemy course with cost 0 is one explicitly titled free ('Free Basic GST Courses in Hindi Without Certificate').
5. **Alison** shows duration as a range ('1.5-3 Hours'); the midpoint is stored and the range is written in `notes`. Alison is free to learn; certificates are paid downloads (cost_note says so). Alison's own 'Beginner/Intermediate/Advanced' labels are often odd for introductory content; our `level` reflects content and the page label is quoted in notes.
6. **Coursera**: `total_hours` = weeks × hours/week only when both are on the page ('N weeks at M hours a week'); 'N weeks to complete' without hours/week → null; 'X months' → null. `cost_inr: 0` means free to enrol/audit; certificate price varies by region and was not converted (cost_note).
7. **Device**: `phone` only where the provider has an app/mobile statement (SIDH app seen on skillindiadigital.gov.in + Google Play; Alison/Udemy/Coursera/Simplilearn app IDs in page metadata; Great Learning app confirmed via search; Wadhwani '700+ hours of mobile video content'); `computer` where hands-on software/keyboard work is needed; otherwise null.
8. Parallel Search MCP (added mid-task by the coordinator) hit its free-tier rate limit on the first call; all data came from Firecrawl. No record uses `source: parallel:*`.

## Snippet-only records (verified: false)

- `web_coursera_ibm_excel_basics_data_analysis`, `web_coursera_ibm_intro_data_analytics`, `web_coursera_suny_solar_energy_basics` — search result carried the course-page text (hours, level, languages) but the page was not separately scraped.
- `web_swayam_nios_*` (6 records) — from search snippets; SWAYAM Summary tab not readable without clicks.

## Already curated — dropped from courses_web.yaml (same normalised URL as shared/curated/courses.yaml)

| web record (dropped) | curated id | scraped facts vs curated |
|---|---|---|
| web_ciscoacad_computer_hardware_basics | cisco_computer_hardware_basics | **confirmed**: free, 6 hours, beginner, self-paced (+3 labs). Page lists Arabic/Chinese/English/Spanish/French/Portuguese — no Hindi. |
| web_ciscoacad_networking_basics | cisco_networking_basics | confirmed free, 22 hours. **Contradicted: page says Beginner** (curated level 2). |
| web_tcsion_career_edge_young_professional | tcs_ion_career_edge | confirmed free, English, 15-day / '2 weeks', certificate of achievement, no prerequisites. Page gives '7-10 hours per week' (≈14–20 h), consistent with curated 20 h (upper end). |
| web_greatlearning_excel_for_beginners | gl_excel_beginners | confirmed free content + paid certificate. **Contradicted: page now says 6.75 learning hrs** (curated 8 h / notes '7.5'). |
| web_hubspot_social_media_marketing | hubspot_social_media | confirmed 100% free incl. certification; page duration **5 hr 18 min** (curated 5 h — fine). |
| web_nptel_soft_skills_iitr | nptel_soft_skills | confirmed IIT Roorkee, SWAYAM certification; current run **Jul–Oct 2026, exam 16 Oct 2026**. Hours/fee not on page (curated estimates not contradicted). |
| web_tallyedu_tallyessential_level1 | tally_essential_level1 | **Contradicted**: page lists TallyEssential Level 1 = **35 hrs** (Level 2 = 35 h, Level 3 = 36 h), under **offline-courses** (in-person at centres) — curated has 60 h and mode online. Certificate of Merit. Fee and language not shown. |

Other curated records checked by scraping (no web record added):

- `coursera_customer_service_fundamentals` (https://www.coursera.org/learn/customer-service-fundamentals): page says **'1 week at 10 hours a week' (=10 h)**, Beginner, 24 subtitle languages, 'Included with Coursera Plus' and meta 'Enroll for free'. **Contradicts** curated 15 h and cost ₹3,000 (audit appears free; certificate price region-dependent).
- `coursera_supply_chain_logistics` (curated URL is a Coursera catalogue placeholder): exact page is **https://www.coursera.org/learn/supply-chain-logistics** (Rutgers). Page: 'Enroll for free', **1 week at 10 hours a week (=10 h), Beginner**, 24 subtitle languages. **Contradicts** curated 12 h and level 2; URL can be corrected.
- `ai_for_all` (curated, https://ai-for-all.in/): Skill India Digital Hub hosts 'AI for All' by Intel (4 hours, English, free, certificate of completion) at https://www.skillindiadigital.gov.in/courses/detail/6606b92d-c73a-458d-94f4-ad5ff5fff177 → kept as `web_sidh_ai_for_all_intel`; may be the same programme (curated says hi+en; SIDH page lists English only).
- `coursera_calarts_graphic_design` (curated, specialization, URL placeholder): first course 'Fundamentals of Graphic Design' is https://www.coursera.org/learn/fundamentals-of-graphic-design (8 hours, beginner) → kept as `web_coursera_calarts_fundamentals_graphic_design`.

## Taxonomy gaps (skills taught by courses but missing from skills.yaml)

- **email_marketing** — HubSpot Email Marketing / Digital Marketing, Great Learning DM courses (tagged `digital_marketing_basics` instead).
- **os_basics / operating systems** (Windows/Linux/mobile OS use & config) — Cisco IT Essentials, Operating Systems Basics (tagged `it_troubleshooting`/`linux_basics`).
- **office collaboration tools (Microsoft Teams / Microsoft 365 / Outlook)** — Microsoft Learn modules (tagged `google_workspace`, the closest).
- **ms_access / basic databases for office staff** — Udemy MS Office Hindi (Access part untagged).
- **livestock / animal husbandry (non-dairy)** — SIDH Livestock Green Management Promoter (tagged `dairy_management`).
- **horticulture / organic farming / mushroom cultivation** — Alison horticulture & organic food, NIOS Mushroom Production (tagged `crop_advisory`).
- **visual merchandising** — Great Learning Visual Merchandising (tagged `retail_store_ops`).
- **personal / VIP security** — SIDH Personal Security Officer (tagged `security_guarding`).
- **fashion design / styling** — Alison Fashion Design & Styling (tagged `pattern_making`/`tailoring`).
- **water supply / pipeline operation** — SIDH Jal Vitaran Sanchaalak (tagged `plumbing`).
- **cold-chain / medicine storage** — Udemy pharmacy technician (tagged `pharmacy_dispensing`).

## Other observations

- SIDH search snippets are unreliable for per-course facts: they mix in cards of *other* courses. Three snippet claims were contradicted by the course pages (Assistant Electrician: snippet 'Hindi' → page English; Field Technician AC: snippet 'Hindi' → page English; Auto Service Technician: snippet 'Hindi, 60 Hours' → page English, 2.47 h; Fundamentals of Banking: snippet '55 Minutes' → page 90 minutes).
- HubSpot `courses/seo-training` now redirects to 'AEO Fundamentals' (2 hr 20 min); `courses/email-marketing` redirects to `email-marketing-certification-en`.
- Infosys Springboard course pages sit behind a login SPA (only login/landing pages are public); no records. Meta Blueprint pages live on facebook.com; not scraped (no record).
- Several low-cost SIDH courses show a price: ₹199 (Livestock Green Management Promoter), ₹350 (Counter Sales Executive), ₹399 (Personal Security Officer), ₹5,999 (Mastering Data Entry). 'Telecom Electrician: Basics (Hindi)' is marked Paid (₹199 extracted without a verbatim quote → cost left null).

## Call log

| # | tool | query / url | date | result |
|---|---|---|---|---|
| 1 | firecrawl_search | site:onlinecourses.swayam2.ac.in computer basics OR "office automation" OR "tally" certificate course | 2026-09-24 | ok |
| 2 | firecrawl_search | site:skillindiadigital.gov.in course customer care executive free certificate | 2026-09-24 | ok |
| 3 | firecrawl_search | Google IT Support Professional Certificate Coursera Hindi | 2026-09-24 | ok |
| 4 | firecrawl_scrape | https://onlinecourses.swayam2.ac.in/cec20_cs11/preview (json) | 2026-09-24 | ok-but-empty-page; LLM json hallucinated -> discarded |
| 5 | firecrawl_scrape | https://onlinecourses.swayam2.ac.in/cec20_cs11/preview (markdown) | 2026-09-24 | ok (page body "Loading..." — JS-rendered) |
| 6 | firecrawl_scrape | https://onlinecourses.swayam2.ac.in/e-learning/preview/cec20_cs11 (markdown, waitFor) | 2026-09-24 | ok (summary tab not rendered) |
| 7 | firecrawl_scrape | https://onlinecourses.swayam2.ac.in/e-learning/preview/cec20_cs11 (markdown, full page) | 2026-09-24 | ok (summary tab not rendered) |
| 8 | parallel_web_fetch | https://onlinecourses.swayam2.ac.in/cec20_cs11/preview | 2026-09-24 | error: Parallel free-tier rate limit |
| 9 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/97abc865-14d4-4387-8471-ec506d4fc41c (markdown) | 2026-09-24 | ok |
| 10 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/3edfdfdc-0bef-4077-a1a6-1cc65bcc8649 (json) | 2026-09-24 | ok |
| 11 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail data entry operator free online course | 2026-09-24 | ok |
| 12 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail Hindi course free electrician OR solar | 2026-09-24 | ok |
| 13 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail general duty assistant OR pharmacy assistant OR healthcare | 2026-09-24 | ok |
| 14 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail retail sales associate OR warehouse OR logistics | 2026-09-24 | ok |
| 15 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/ec9faee6-9b70-4622-88ef-a7c9f2e70cf1 (json) | 2026-09-24 | ok |
| 16 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/45623c0c-f741-4099-926c-8be044dcd16c (json) | 2026-09-24 | ok |
| 17 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/0582d12e-d615-4019-9583-aa8dbac3ffe5 (json) | 2026-09-24 | ok |
| 18 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/fa75d290-1063-4af3-8100-e4010915afbf (json) | 2026-09-24 | ok |
| 19 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/83f8141d-b4a0-49c5-b74e-9055fdb7d1b1 (json) | 2026-09-24 | ok |
| 20 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/4468717e-c40f-4180-bd2c-4f62587500cf (json) | 2026-09-24 | ok |
| 21 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/59f81c85-efb5-41db-aaeb-f086a6ce9348 (json) | 2026-09-24 | ok |
| 22 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/32416d4c-f4c9-4499-8ed6-2f3439dd62c3 (json) | 2026-09-24 | ok |
| 23 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/3dc766b6-c770-4869-b7ab-b1dbf6727152 (json) | 2026-09-24 | ok |
| 24 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/1f5bf8db-924f-43cb-bb80-9f652d812627 (json) | 2026-09-24 | ok |
| 25 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/b4371751-f8dd-4590-a06b-9c9a18a69d32 (json) | 2026-09-24 | ok |
| 26 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/5aff4860-78a0-488b-9f06-e8b6fe4e3f33 (json) | 2026-09-24 | ok |
| 27 | firecrawl_search | site:netacad.com courses computer hardware basics OR networking basics OR "introduction to cybersecurity" free | 2026-09-24 | ok |
| 28 | firecrawl_search | site:tcsion.com Career Edge Young Professional free course | 2026-09-24 | ok |
| 29 | firecrawl_search | site:mygreatlearning.com/academy free course Hindi Excel OR Tally OR "spoken English" | 2026-09-24 | ok |
| 30 | firecrawl_search | site:nielit.gov.in CCC course on computer concepts fee duration 80 hours | 2026-09-24 | ok |
| 31 | firecrawl_search | site:learn.microsoft.com training Excel OR "Microsoft 365" beginner module | 2026-09-24 | ok |
| 32 | firecrawl_scrape | https://www.netacad.com/courses/computer-hardware-basics?courseLang=en-US (json) | 2026-09-24 | ok |
| 33 | firecrawl_scrape | https://www.netacad.com/courses/it-essentials?courseLang=en-US (json) | 2026-09-24 | ok |
| 34 | firecrawl_scrape | https://www.netacad.com/courses/networking-basics?courseLang=en-US (json) | 2026-09-24 | ok |
| 35 | firecrawl_scrape | https://www.tcsion.com/courses/career-edge-young-professional/ (json) | 2026-09-24 | ok |
| 36 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/excel-for-beginners (json) | 2026-09-24 | ok |
| 37 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/tallyprime-tutorial (json) | 2026-09-24 | ok |
| 38 | firecrawl_search | site:alison.com free course general duty assistant OR caregiver OR "patient care" certificate | 2026-09-24 | ok |
| 39 | firecrawl_search | site:udemy.com Tally Prime GST course Hindi beginners | 2026-09-24 | ok |
| 40 | firecrawl_search | site:skillsbuild.org IT support OR customer service OR "digital literacy" free course | 2026-09-24 | ok |
| 41 | firecrawl_search | site:academy.hubspot.com courses social media marketing OR digital marketing OR "inbound sales" free certification | 2026-09-24 | ok |
| 42 | firecrawl_search | site:infyspringboard.onwingspan.com OR site:springboard.infosys.com free course communication OR "office" OR "customer service" | 2026-09-24 | ok (0 results) |
| 43 | firecrawl_scrape | https://www.udemy.com/course/tally-prime-basic-to-advance-course-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 44 | firecrawl_scrape | https://alison.com/course/introduction-to-healthcare-assistance (json) | 2026-09-24 | ok |
| 45 | firecrawl_scrape | https://academy.hubspot.com/courses/social-media (json) | 2026-09-24 | ok |
| 46 | firecrawl_scrape | https://academy.hubspot.com/courses/digital-marketing (json) | 2026-09-24 | ok |
| 47 | firecrawl_search | "Skill India Digital" app Google Play learn courses mobile | 2026-09-24 | ok |
| 48 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail Hindi beauty therapist OR tailor OR sewing machine operator | 2026-09-24 | ok |
| 49 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail welding OR CNC OR fitter OR plumber Hindi | 2026-09-24 | ok |
| 50 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail mobile phone repair OR hardware technician OR optical fibre | 2026-09-24 | ok |
| 51 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/0b9620a3-7542-4f8c-9789-376e13d9aa3d (json) | 2026-09-24 | ok |
| 52 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/0c18a3c8-8ae6-42e4-a72c-09584dd6f2ec (json) | 2026-09-24 | ok |
| 53 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/56075317-4ee7-47e9-92d6-f20467f5557d (json) | 2026-09-24 | ok |
| 54 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/50225429-7095-4388-be7e-935c60a4c7c4 (json) | 2026-09-24 | ok |
| 55 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/abe6834b-9779-473a-ac24-ee83f8111550 (json) | 2026-09-24 | ok |
| 56 | firecrawl_search | site:coursera.org/learn beginner "Excel" essentials OR "bookkeeping basics" OR "technical support fundamentals" | 2026-09-24 | ok |
| 57 | firecrawl_search | site:coursera.org/learn "software testing" OR "medical terminology" OR "HTML" beginner course | 2026-09-24 | ok |
| 58 | firecrawl_scrape | https://www.coursera.org/learn/excel-essentials (json) | 2026-09-24 | ok |
| 59 | firecrawl_scrape | https://www.coursera.org/learn/introduction-software-testing (json) | 2026-09-24 | ok |
| 60 | firecrawl_scrape | https://www.coursera.org/learn/medical-terminology-1 (json) | 2026-09-24 | ok |
| 61 | firecrawl_search | site:alison.com/course electrician OR "electrical wiring" OR plumbing OR welding free online course | 2026-09-24 | ok |
| 62 | firecrawl_search | site:alison.com/course tailoring OR sewing OR "beauty" OR makeup OR "hair" free online course | 2026-09-24 | ok |
| 63 | firecrawl_search | site:alison.com/course "security guard" OR "warehouse" OR "forklift" OR "food safety" OR "housekeeping" free course | 2026-09-24 | ok |
| 64 | firecrawl_search | site:simplilearn.com skillup free course "Excel" OR "digital marketing" OR "customer service" OR "SEO" beginners | 2026-09-24 | ok |
| 65 | firecrawl_scrape | https://alison.com/course/introduction-to-the-electrical-trade-revised (json) | 2026-09-24 | ok |
| 66 | firecrawl_scrape | https://alison.com/course/introduction-to-plumbing-revised (json) | 2026-09-24 | ok |
| 67 | firecrawl_scrape | https://alison.com/course/welding-basics-and-safety-precautions (json) | 2026-09-24 | ok |
| 68 | firecrawl_scrape | https://alison.com/course/basics-of-sewing (json) | 2026-09-24 | ok |
| 69 | firecrawl_scrape | https://alison.com/course/introduction-to-beauty-therapy (json) | 2026-09-24 | ok |
| 70 | firecrawl_scrape | https://alison.com/course/introduction-to-warehouse-safety (json) | 2026-09-24 | ok |
| 71 | firecrawl_scrape | https://www.simplilearn.com/learn-ms-excel-free-training-course-skillup (json) | 2026-09-24 | ok |
| 72 | firecrawl_scrape | https://www.simplilearn.com/free-digital-marketing-basics-course-skillup (json) | 2026-09-24 | ok |
| 73 | firecrawl_scrape | https://alison.com/course/the-basics-of-housekeeping (json) | 2026-09-24 | ok |
| 74 | firecrawl_scrape | https://alison.com/course/food-safety-and-hygiene (json) | 2026-09-24 | ok |
| 75 | firecrawl_scrape | https://alison.com/course/introduction-to-hair-dressing (json) | 2026-09-24 | ok |
| 76 | firecrawl_scrape | https://alison.com/course/theory-of-tailoring-and-alterations (json) | 2026-09-24 | ok |
| 77 | firecrawl_search | site:learn.microsoft.com/en-us/training/paths beginner "Microsoft 365" OR "Windows" OR "digital literacy" OR "Word" | 2026-09-24 | ok |
| 78 | firecrawl_search | site:edx.org learn beginner course "customer service" OR "computer basics" OR "English" OR "bookkeeping" free audit | 2026-09-24 | ok |
| 79 | firecrawl_search | site:futurelearn.com courses beginner "teaching" OR "English" OR "caring" OR "hospitality" free | 2026-09-24 | ok |
| 80 | firecrawl_search | Google Skillshop OR "Digital Unlocked" free course India Hindi small business digital marketing | 2026-09-24 | ok |
| 81 | firecrawl_scrape | https://learn.microsoft.com/en-us/training/paths/explore-basic-computer-concepts/ (json) | 2026-09-24 | ok |
| 82 | firecrawl_scrape | https://www.edx.org/learn/bookkeeping/acca-introduction-to-bookkeeping (json) | 2026-09-24 | ok |
| 83 | firecrawl_scrape | https://www.futurelearn.com/courses/workplace-english (json) | 2026-09-24 | ok |
| 84 | firecrawl_scrape | https://www.futurelearn.com/courses/online-tutoring (json) | 2026-09-24 | ok |
| 85 | firecrawl_search | site:mygreatlearning.com/academy/learn-for-free/courses "in Hindi" Excel OR "digital marketing" OR "computer" OR "English" | 2026-09-24 | ok |
| 86 | firecrawl_search | site:udemy.com course Hindi mobile repairing OR electrician OR "spoken English" OR "MS Excel" beginners | 2026-09-24 | ok |
| 87 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail Hindi "Hours" free course computer OR English OR communication OR "digital" | 2026-09-24 | ok |
| 88 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/introduction-to-digital-marketing-in-hindi (json) | 2026-09-24 | ok |
| 89 | firecrawl_scrape | https://www.udemy.com/course/microsoft-excel-beginners-to-advance-level-course-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 90 | firecrawl_scrape | https://www.udemy.com/course/english-speaking-course-beginner-advance-hindi-to-english/ (json) | 2026-09-24 | ok (price not rendered) |
| 91 | firecrawl_scrape | https://www.udemy.com/course/mobile-hardware-course/ (json) | 2026-09-24 | ok (price not rendered) |
| 92 | firecrawl_scrape | https://www.udemy.com/course/computerrepairing/ (json) | 2026-09-24 | ok (price not rendered) |
| 93 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/f5ebf053-3561-4ad4-9123-4d130e239173 (json) | 2026-09-24 | ok |
| 94 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail agriculture OR dairy OR organic farming OR "security guard" course Hindi | 2026-09-24 | ok |
| 95 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail electric vehicle OR "two wheeler" OR pharmacy OR "lab technician" OR phlebotomy | 2026-09-24 | ok |
| 96 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail "e-commerce" OR "delivery" OR "warehouse" OR "cashier" OR "insurance" free | 2026-09-24 | ok |
| 97 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/cb91c0e8-9af8-4ae2-b5e0-c1b6d5314e93 (json) | 2026-09-24 | ok |
| 98 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/0d02c838-bdcc-4284-a855-5c463ec3cbc0 (json) | 2026-09-24 | ok |
| 99 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/0b4094f9-08d4-4a6f-b0fe-016543a30d48 (json) | 2026-09-24 | ok |
| 100 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/47b3ba74-aa48-4e9d-8b63-aa4dcfd6e98f (json) | 2026-09-24 | ok |
| 101 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/fe8d8f58-9ba3-465d-9913-81563de4e1ae (json) | 2026-09-24 | ok |
| 102 | firecrawl_search | site:skillsbuild.org adult-learners explore-learning customer service OR "IT support" OR "web developer" OR "cybersecurity" | 2026-09-24 | ok |
| 103 | firecrawl_search | site:nptel.ac.in OR site:onlinecourses.nptel.ac.in course "communication skills" OR "soft skills" OR "English language" noc | 2026-09-24 | ok |
| 104 | firecrawl_search | site:onlinecourses.swayam2.ac.in preview "Hindi" course vocational OR NIOS OR "retail" OR "beauty" OR "food" | 2026-09-24 | ok |
| 105 | firecrawl_scrape | https://nptel.ac.in/courses/109107121 (json) | 2026-09-24 | ok |
| 106 | firecrawl_scrape | https://www.simplilearn.com/free-communication-skills-course-skillup (json) | 2026-09-24 | ok |
| 107 | firecrawl_scrape | https://skillsbuild.org/adult-learners/try-it-before-you-register (json) | 2026-09-24 | ok |
| 108 | firecrawl_search | site:mygreatlearning.com/academy/learn-for-free/courses "software testing" OR "manual testing" OR "selenium" OR "HTML" OR "photoshop" OR "video editing" | 2026-09-24 | ok |
| 109 | firecrawl_search | site:udemy.com course in Hindi "video editing" OR "graphic design" OR "Canva" OR "typing" OR "AutoCAD" beginners | 2026-09-24 | ok |
| 110 | firecrawl_search | site:simplilearn.com skillup free "video editing" OR "graphic design" OR "HTML" OR "photoshop" OR "customer service" course | 2026-09-24 | ok |
| 111 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/introduction-to-manual-testing (json) | 2026-09-24 | ok |
| 112 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/video-editing-basics (json) | 2026-09-24 | ok |
| 113 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/intro-to-graphic-design-with-photoshop (json) | 2026-09-24 | ok |
| 114 | firecrawl_scrape | https://www.udemy.com/course/learn-video-editing-beginner-to-advanced-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 115 | firecrawl_scrape | https://www.udemy.com/course/canva-basic-to-advanced-graphic-designing-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 116 | firecrawl_scrape | https://www.udemy.com/course/complete-autocad-course/ (json) | 2026-09-24 | ok (price not rendered) |
| 117 | firecrawl_search | site:alison.com/course "medical coding" OR "pharmacy technician" OR "phlebotomy" OR "first aid" free online course | 2026-09-24 | ok |
| 118 | firecrawl_search | site:alison.com/course "customer service" OR receptionist OR "office administration" OR "retail sales" OR "call centre" free course | 2026-09-24 | ok |
| 119 | firecrawl_search | site:alison.com/course "organic farming" OR poultry OR "dairy" OR "early childhood" OR "teaching assistant" free course | 2026-09-24 | ok |
| 120 | firecrawl_scrape | https://alison.com/course/pharmacy-technician-training (json) | 2026-09-24 | ok |
| 121 | firecrawl_scrape | https://alison.com/course/basics-of-medical-billing-and-coding (json) | 2026-09-24 | ok |
| 122 | firecrawl_scrape | https://alison.com/course/cpr-aed-and-first-aid (json) | 2026-09-24 | ok |
| 123 | firecrawl_scrape | https://alison.com/course/customer-service-skills (json) | 2026-09-24 | ok |
| 124 | firecrawl_scrape | https://alison.com/course/professional-receptionist-essentials (json) | 2026-09-24 | ok |
| 125 | firecrawl_scrape | https://alison.com/course/how-to-manage-a-poultry-farming-business (json) | 2026-09-24 | ok |
| 126 | firecrawl_scrape | https://alison.com/course/teaching-assistant-fundamentals (json) | 2026-09-24 | ok |
| 127 | firecrawl_scrape | https://alison.com/course/early-childhood-development-course (json) | 2026-09-24 | ok |
| 128 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail "security guard" OR "food and beverage" OR "commis chef" OR "warehouse associate" OR "delivery associate" | 2026-09-24 | ok |
| 129 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail "(Hindi)" free course hours | 2026-09-24 | ok |
| 130 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail "self employed tailor" OR "sewing machine operator" OR "hair stylist" OR "plumber general" OR "mason" | 2026-09-24 | ok |
| 131 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/9ba1b184-eaae-4a5d-b007-4bad84273a22 (json) | 2026-09-24 | ok |
| 132 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/52af9f24-2d03-48f8-b98a-c48c89bf1e70 (json) | 2026-09-24 | ok |
| 133 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/af5527c4-1a5a-4dee-a8bf-d384b5a09a97 (json) | 2026-09-24 | ok |
| 134 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/03301d0e-fe9e-4294-abcb-2744c1ce4ba7 (json) | 2026-09-24 | ok |
| 135 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/f47cb2bb-4638-42f0-aa4e-aae4f8698a6e (json) | 2026-09-24 | ok |
| 136 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/61d8a4c9-77e7-4021-a810-2f6e4705f5a0 (json) | 2026-09-24 | ok |
| 137 | firecrawl_search | Infosys Springboard free course certificate "communication" OR "Excel" OR "customer service" infyspringboard | 2026-09-24 | ok (only login/landing pages; SPA) |
| 138 | firecrawl_search | Tally Education TallyPrime certification course fee duration TEPL "Tally Essential" level 1 | 2026-09-24 | ok |
| 139 | firecrawl_search | Wadhwani Foundation employability course free online India entry-level jobs certificate | 2026-09-24 | ok |
| 140 | firecrawl_search | Meta Blueprint free course "Facebook" "Instagram" small business ads beginner | 2026-09-24 | ok |
| 141 | firecrawl_scrape | https://tallyeducation.com/tepl/offline-courses/tally-essential/ (json) | 2026-09-24 | ok |
| 142 | firecrawl_scrape | https://www.coursera.org/professional-certificates/facebook-social-media-marketing (json) | 2026-09-24 | ok |
| 143 | firecrawl_scrape | https://skilling.wadhwanifoundation.org/ (json) | 2026-09-24 | ok (guest landing page, little detail) |
| 144 | firecrawl_search | site:alison.com/course "touch typing" OR "computer literacy" OR "mobile phone repair" OR "solar" OR "air conditioning" free course | 2026-09-24 | ok |
| 145 | firecrawl_search | site:alison.com/course "motorcycle" OR "car mechanic" OR "electric vehicle" OR "CNC" OR "quality control" OR "supply chain" free course | 2026-09-24 | ok |
| 146 | firecrawl_search | site:alison.com/course "cooking" OR "chef" OR "cashier" OR "bookkeeping" OR "caregiving" OR "security officer" free course beginner | 2026-09-24 | ok |
| 147 | firecrawl_scrape | https://alison.com/course/basics-of-touch-typing (json) | 2026-09-24 | ok |
| 148 | firecrawl_scrape | https://alison.com/course/basics-of-air-conditioning-and-refrigeration-systems (json) | 2026-09-24 | ok |
| 149 | firecrawl_scrape | https://alison.com/course/solar-energy-and-photovoltaic-system-technologies (json) | 2026-09-24 | ok |
| 150 | firecrawl_scrape | https://alison.com/course/motorbike-maintenance-for-beginners (json) | 2026-09-24 | ok |
| 151 | firecrawl_scrape | https://alison.com/course/introduction-to-electric-vehicle-technology (json) | 2026-09-24 | ok |
| 152 | firecrawl_scrape | https://alison.com/course/introduction-to-quality-control (json) | 2026-09-24 | ok |
| 153 | firecrawl_scrape | https://alison.com/course/cooking-basics-food-hygiene-kitchen-utensils-and-seasonings (json) | 2026-09-24 | ok |
| 154 | firecrawl_scrape | https://alison.com/course/introduction-to-caregiving-revised (json) | 2026-09-24 | ok |
| 155 | firecrawl_scrape | https://alison.com/course/essential-bookkeeping-skills (json) | 2026-09-24 | ok |
| 156 | firecrawl_search | site:udemy.com/course Hindi electrician OR "house wiring" OR "solar" OR "CCTV" OR "AC repair" course | 2026-09-24 | ok |
| 157 | firecrawl_search | site:udemy.com/course Hindi "GST" OR "stitching" OR "makeup" OR "computer basics" OR "typing" OR "data entry" course | 2026-09-24 | ok |
| 158 | firecrawl_scrape | https://www.udemy.com/course/cctv-installation-course-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 159 | firecrawl_scrape | https://www.udemy.com/course/10kw-ongrid/ (json) | 2026-09-24 | ok (price not rendered) |
| 160 | firecrawl_scrape | https://www.udemy.com/course/data-entry-course-in-hindi-language/ (json) | 2026-09-24 | ok (price not rendered) |
| 161 | firecrawl_scrape | https://www.udemy.com/course/free-gst-certification-course-online/ (json) | 2026-09-24 | ok |
| 162 | firecrawl_scrape | https://www.udemy.com/course/basic-to-advance-makeup-course-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 163 | firecrawl_scrape | https://www.udemy.com/course/gst-the-complete-goods-and-services-tax-course-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 164 | firecrawl_search | site:coursera.org/learn "English for Career Development" OR "Bookkeeping Basics" OR "Technical Support Fundamentals" OR "Customer Service" | 2026-09-24 | ok |
| 165 | firecrawl_scrape | https://www.coursera.org/learn/technical-support-fundamentals (json) | 2026-09-24 | ok |
| 166 | firecrawl_scrape | https://www.coursera.org/learn/careerdevelopment (json) | 2026-09-24 | ok |
| 167 | firecrawl_scrape | https://www.coursera.org/learn/bookkeeping-basics (json) | 2026-09-24 | ok |
| 168 | firecrawl_scrape | https://www.coursera.org/learn/low-intermediate-english-shopping-customer-service (json) | 2026-09-24 | ok |
| 169 | firecrawl_search | site:ignou.ac.in/schools/programme certificate "Communication and IT Skills" OR "Business Skills" OR "Nutrition and Child Care" OR "Information Technology" | 2026-09-24 | ok |
| 170 | firecrawl_search | site:nielit.gov.in online course "self paced" OR "short term" beginners fee hours "Digital Marketing" OR "Tally" OR "Web Designing" OR "Office Automation" | 2026-09-24 | ok (no course pages) |
| 171 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CCITSK (json) | 2026-09-24 | ok (fee/duration tab not rendered) |
| 172 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CIT (json) | 2026-09-24 | ok (fee/duration tab not rendered) |
| 173 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CBS (json) | 2026-09-24 | ok (almost no detail rendered; no record) |
| 174 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CNCC (json) | 2026-09-24 | ok (fee/duration tab not rendered) |
| 175 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CHHA (json) | 2026-09-24 | ok (fee/duration tab not rendered) |
| 176 | firecrawl_search | site:netacad.com/courses "Get Connected" OR "Digital Awareness" OR "Operating Systems Basics" OR "Digital Safety" free | 2026-09-24 | ok |
| 177 | firecrawl_scrape | https://www.netacad.com/courses/operating-systems-basics?courseLang=en-US (json, no waitFor) | 2026-09-24 | ok-but-page-not-rendered; LLM json hallucinated ("4 weeks") -> discarded |
| 178 | firecrawl_scrape | https://www.netacad.com/courses/digital-awareness?courseLang=en-US (json, no waitFor) | 2026-09-24 | ok-but-page-not-rendered; LLM json hallucinated ("$199", "10 weeks") -> discarded |
| 179 | firecrawl_scrape | https://www.netacad.com/courses/operating-systems-basics?courseLang=en-US (markdown, waitFor) | 2026-09-24 | ok |
| 180 | firecrawl_scrape | https://www.netacad.com/courses/digital-awareness?courseLang=en-US (markdown, waitFor) | 2026-09-24 | ok |
| 181 | firecrawl_scrape | https://www.netacad.com/courses/it-essentials?courseLang=en-US (markdown, waitFor; re-check of earlier json) | 2026-09-24 | ok — earlier json confirmed |
| 182 | firecrawl_scrape | https://skilling.wadhwanifoundation.org/ (markdown, waitFor; re-check of earlier json) | 2026-09-24 | ok — earlier json confirmed |
| 183 | firecrawl_search | site:skillindiadigital.gov.in/courses/detail "Unarmed Security Guard" OR "Plumber" OR "Pharmacy Assistant" OR "Warehouse Picker" OR "Food & Beverage Service" | 2026-09-24 | ok (0 results) |
| 184 | firecrawl_search | site:skillindiadigital.gov.in security guard course online free | 2026-09-24 | ok |
| 185 | firecrawl_search | site:skillindiadigital.gov.in plumber OR "pharmacy assistant" OR "warehouse" course detail Hindi | 2026-09-24 | ok |
| 186 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/699c87c4-c5a4-471b-a888-8464f38c9cf7 (json) | 2026-09-24 | ok |
| 187 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/4051e49b-3b5c-4f83-bbed-8ea484f3a97b (json) | 2026-09-24 | ok |
| 188 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/a2cba150-1003-4e6b-a2b0-30b4c6f46992 (json) | 2026-09-24 | ok |
| 189 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/6ddacd60-81f5-46b6-beb0-680810c4f0c1 (json) | 2026-09-24 | ok |
| 190 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/a43dddc2-f363-4bb8-ba16-edbf7409b12d (json) | 2026-09-24 | error: tool connection refused (ECONNREFUSED on Firecrawl MCP side); not retried |
| 191 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/spoken-english (json) | 2026-09-24 | ok |
| 192 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/html-tutorial (json) | 2026-09-24 | ok |
| 193 | firecrawl_scrape | https://www.simplilearn.com/front-end-developer-free-course-skillup (json) | 2026-09-24 | ok |
| 194 | firecrawl_search | site:udemy.com/course Hindi "manual testing" OR "software testing" OR "Power BI" OR "data analytics" beginners | 2026-09-24 | ok |
| 195 | firecrawl_search | site:udemy.com/course Hindi "tailoring" OR "silai" OR "blouse" OR "organic farming" OR "teacher training" OR "first aid" | 2026-09-24 | ok |
| 196 | firecrawl_search | site:alison.com/course "organic farming" OR "dairy farming" OR "fashion design" OR "pattern making" OR "fibre optic" OR "warehouse management" free | 2026-09-24 | ok |
| 197 | firecrawl_scrape | https://www.udemy.com/course/manual_testing_for_job/ (json) | 2026-09-24 | ok (price not rendered) |
| 198 | firecrawl_scrape | https://www.udemy.com/course/powerbi-learn-in-hindi-for-beginners-to-pro/ (json) | 2026-09-24 | ok (price not rendered) |
| 199 | firecrawl_scrape | https://www.udemy.com/course/beginners-stitching-course-basic-indian-sewing-course/ (json) | 2026-09-24 | ok (price not rendered) |
| 200 | firecrawl_scrape | https://www.udemy.com/course/indian-saree-blouse-stitching-course-for-beginners/ (json) | 2026-09-24 | ok (price not rendered) |
| 201 | firecrawl_scrape | https://alison.com/course/warehouse-management-inventory-stock-and-supply-chains (json) | 2026-09-24 | ok |
| 202 | firecrawl_scrape | https://alison.com/course/diploma-in-fiber-optic-communication-technology (json) | 2026-09-24 | ok |
| 203 | firecrawl_scrape | https://alison.com/course/fashion-design-and-styling (json) | 2026-09-24 | ok |
| 204 | firecrawl_search | site:udemy.com/course Hindi "organic farming" OR "kheti" OR "dairy farming" OR "mushroom" OR "nursing" OR "patient care" | 2026-09-24 | ok (nothing suitable) |
| 205 | firecrawl_search | site:alison.com/course "organic farming" OR "vegetable farming" OR "agriculture" beginner free course | 2026-09-24 | ok |
| 206 | firecrawl_scrape | https://alison.com/course/growing-organic-food-sustainably (json) | 2026-09-24 | ok |
| 207 | firecrawl_scrape | https://alison.com/course/basics-of-horticulture (json) | 2026-09-24 | ok |
| 208 | firecrawl_scrape | https://alison.com/course/farm-management-and-maintenance (json) | 2026-09-24 | ok |
| 209 | firecrawl_scrape | https://alison.com/course/essentials-of-early-childhood-education-and-care-ecec (json) | 2026-09-24 | ok |
| 210 | firecrawl_scrape | https://alison.com/course/the-basics-of-security-guard-work (json) | 2026-09-24 | ok |
| 211 | firecrawl_scrape | https://www.futurelearn.com/courses/teaching-young-learners-online (json) | 2026-09-24 | ok |
| 212 | firecrawl_search | site:coursera.org/learn beginner "Introduction to Data Analytics" OR "Excel Basics for Data Analysis" OR "Solar Energy Basics" OR "Introduction to Web Development" OR "Teach English Now" | 2026-09-24 | ok |
| 213 | firecrawl_search | site:onlinecourses.swayam2.ac.in preview NIOS vocational OR "retail" OR "beauty" OR "food processing" OR "tailoring" OR "electrician" OR "plumbing" | 2026-09-24 | ok |
| 214 | firecrawl_search | site:mygreatlearning.com/academy/learn-for-free/courses "customer service" OR "retail" OR "supply chain" OR "banking" OR "Canva" OR "Google Sheets" | 2026-09-24 | ok |
| 215 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/customer-service-essentials (json) | 2026-09-24 | ok |
| 216 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/retail-management (json) | 2026-09-24 | ok |
| 217 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/supply-chain-management (json) | 2026-09-24 | ok |
| 218 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/basics-of-visual-merchandising-in-retail (json) | 2026-09-24 | ok |
| 219 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/fundamentals-of-digital-banking (json) | 2026-09-24 | ok |
| 220 | firecrawl_search | Great Learning Academy app Google Play free courses mobile | 2026-09-24 | ok |
| 221 | firecrawl_search | site:udemy.com/course "in Hindi" "computer basics" OR "basic computer" OR "house wiring" OR "electrician" OR "Hindi typing" | 2026-09-24 | ok |
| 222 | firecrawl_scrape | https://www.udemy.com/course/basic-computer-course-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 223 | firecrawl_scrape | https://www.udemy.com/course/zero-to-advance-in-computers-in-hindi-2023/ (json) | 2026-09-24 | ok (price not rendered) |
| 224 | firecrawl_scrape | https://www.coursera.org/learn/lesson-design (json) | 2026-09-24 | ok |
| 225 | firecrawl_scrape | https://www.coursera.org/learn/introduction-to-web-development (json) | 2026-09-24 | ok |
| 226 | firecrawl_scrape | https://alison.com/course/forklift-operator-training (json) | 2026-09-24 | ok |
| 227 | firecrawl_scrape | https://alison.com/course/diploma-in-reception-skills-and-front-desk-operations (json) | 2026-09-24 | ok |
| 228 | firecrawl_scrape | https://alison.com/course/understanding-basic-electricity (json) | 2026-09-24 | ok |
| 229 | firecrawl_scrape | https://alison.com/course/introduction-to-office-and-administrative-management (json) | 2026-09-24 | ok |
| 230 | firecrawl_scrape | https://www.udemy.com/course/mobile-repairing-course-online-full-a-to-z-urdu-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 231 | firecrawl_scrape | https://www.udemy.com/course/laptop-hardware-course/ (json) | 2026-09-24 | ok (price not rendered) |
| 232 | firecrawl_scrape | https://www.udemy.com/course/ms-office-complete-training-in-hindi-basic-to-expert-level/ (json) | 2026-09-24 | ok (price not rendered) |
| 233 | firecrawl_scrape | https://www.udemy.com/course/video-editing-course-for-beginner/ (json) | 2026-09-24 | ok (price not rendered) |
| 234 | firecrawl_search | site:learn.microsoft.com/en-us/training/modules beginner Excel OR Word OR "Microsoft Forms" OR OneDrive OR "Teams" introduction | 2026-09-24 | ok |
| 235 | firecrawl_search | site:edx.org/learn introductory course "customer service" OR "retail" OR "hospitality" OR "first aid" OR "electrical" free audit | 2026-09-24 | ok |
| 236 | firecrawl_scrape | https://learn.microsoft.com/en-us/training/modules/introduction-to-collaborating-microsoft-teams/ (json) | 2026-09-24 | ok |
| 237 | firecrawl_scrape | https://learn.microsoft.com/en-us/training/modules/introduction-to-office-home-and-business-2024/ (json) | 2026-09-24 | ok |
| 238 | firecrawl_scrape | https://www.edx.org/learn/retail/dartmouth-college-retail-fundamentals (json) | 2026-09-24 | ok |
| 239 | firecrawl_search | site:coursera.org/learn beginner "hospitality" OR "food safety" OR "hotel" OR "patient care" OR "first aid" course | 2026-09-24 | ok |
| 240 | firecrawl_scrape | https://www.coursera.org/learn/hotel-front-office-operations (json) | 2026-09-24 | ok |
| 241 | firecrawl_scrape | https://www.coursera.org/learn/patient-care-technician-essentials (json) | 2026-09-24 | ok |
| 242 | firecrawl_scrape | https://www.coursera.org/learn/introduction-to-hospitality-management-in-the-21st-century (json) | 2026-09-24 | ok |
| 243 | firecrawl_scrape | https://academy.hubspot.com/courses/seo-training (json) | 2026-09-24 | ok (redirected to /courses/aeo-fundamentals-certification-en) |
| 244 | firecrawl_scrape | https://academy.hubspot.com/courses/email-marketing (json) | 2026-09-24 | ok (redirected to /courses/email-marketing-certification-en) |
| 245 | firecrawl_scrape | https://www.simplilearn.com/free-html-course-for-beginners-skillup (json) | 2026-09-24 | ok |
| 246 | firecrawl_scrape | https://www.simplilearn.com/free-business-analytics-excel-course-skillup (json) | 2026-09-24 | ok |
| 247 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/6606b92d-c73a-458d-94f4-ad5ff5fff177 (json) | 2026-09-24 | ok |
| 248 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/2495990b-d4f4-4c73-b852-b5de20bf98be (json) | 2026-09-24 | ok |
| 249 | firecrawl_scrape | https://www.udemy.com/course/tally-prime-full-course-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 250 | firecrawl_scrape | https://www.udemy.com/course/learn-complete-data-entry-in-one-shot-in-hindi-language/ (json) | 2026-09-24 | ok (price not rendered) |
| 251 | firecrawl_scrape | https://www.udemy.com/course/autocad-electrical-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 252 | firecrawl_scrape | https://www.netacad.com/courses/digital-safety-security?courseLang=en-US (markdown, waitFor) | 2026-09-24 | ok |
| 253 | firecrawl_search | site:mygreatlearning.com/academy/learn-for-free/courses "in-hindi" excel OR tally OR "english" OR "communication" OR "interview" | 2026-09-24 | ok |
| 254 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/how-to-prepare-for-an-interview (json) | 2026-09-24 | ok |
| 255 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/business-intelligence-in-hindi (json) | 2026-09-24 | ok |
| 256 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/introduction-to-cyber-security-in-hindi (json) | 2026-09-24 | ok |
| 257 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/mysql-basics-in-hindi (json) | 2026-09-24 | ok |
| 258 | firecrawl_search | site:udemy.com/course "Hindi" "medical coding" OR "phlebotomy" OR "pharmacy" OR "medical terminology" OR "nursing assistant" | 2026-09-24 | ok |
| 259 | firecrawl_scrape | https://www.udemy.com/course/certificate-in-medical-records-management-g/ (json) | 2026-09-24 | ok (price not rendered) |
| 260 | firecrawl_scrape | https://www.udemy.com/course/certificate-course-in-pharmacy/ (json) | 2026-09-24 | ok (price not rendered) |
| 261 | firecrawl_scrape | https://www.coursera.org/learn/foundations-of-digital-marketing-and-e-commerce (json) | 2026-09-24 | ok |
| 262 | firecrawl_scrape | https://www.coursera.org/learn/introduction-to-customer-service-customer-supprt (json) | 2026-09-24 | ok |
| 263 | firecrawl_scrape | https://www.coursera.org/learn/software-testing-life-cycle-fundamentals (json) | 2026-09-24 | ok |
| 264 | firecrawl_scrape | https://www.coursera.org/learn/practical-software-testing (json) | 2026-09-24 | ok |
| 265 | firecrawl_scrape | https://www.coursera.org/learn/clinical-terminology (json) | 2026-09-24 | ok |
| 266 | firecrawl_scrape | https://www.coursera.org/learn/microsoft-excel-essentials-get-started-with-workbook-basics (json) | 2026-09-24 | ok |
| 267 | firecrawl_search | site:simplilearn.com skillup free course "Tally" OR "Photoshop" OR "Social Media Marketing" OR "Google Ads" OR "Selenium" OR "Manual Testing" | 2026-09-24 | ok |
| 268 | firecrawl_scrape | https://www.simplilearn.com/introduction-to-learn-social-media-free-course-skillup (json) | 2026-09-24 | ok |
| 269 | firecrawl_scrape | https://www.simplilearn.com/learn-selenium-basics-free-course-skillup (json) | 2026-09-24 | ok |
| 270 | firecrawl_scrape | https://www.simplilearn.com/learn-google-ads-fundamentals-free-course-skillup (json) | 2026-09-24 | ok |
| 271 | firecrawl_scrape | https://www.simplilearn.com/free-advanced-seo-course-skillup (json) | 2026-09-24 | ok |
| 272 | firecrawl_scrape | https://www.udemy.com/course/excel-practical-training-in-hindi-for-job-and-office-work/ (json) | 2026-09-24 | ok (price not rendered) |
| 273 | firecrawl_scrape | https://www.udemy.com/course/learn-software-testing-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 274 | firecrawl_scrape | https://www.udemy.com/course/canva-for-beginners-in-hindi-learn-canva-make-design-easy/ (json) | 2026-09-24 | ok (price not rendered) |
| 275 | firecrawl_scrape | https://www.udemy.com/course/advance-computer-course-in-hindi-urdu/ (json) | 2026-09-24 | ok (price not rendered) |
| 276 | firecrawl_search | site:coursera.org/learn beginner "warehouse" OR "logistics" OR "inventory management" OR "agriculture" OR "fashion" course | 2026-09-24 | ok |
| 277 | firecrawl_scrape | https://www.coursera.org/learn/supply-chain-logistics (json) | 2026-09-24 | ok (used only to check curated record coursera_supply_chain_logistics; no new record) |
| 278 | firecrawl_scrape | https://www.coursera.org/learn/logistics-management-fundamentals (json) | 2026-09-24 | ok |
| 279 | firecrawl_scrape | https://www.coursera.org/learn/retail-management-supply-chain-fundamentals (json) | 2026-09-24 | ok |
| 280 | firecrawl_scrape | https://www.coursera.org/learn/tesol-technology (json) | 2026-09-24 | ok |
| 281 | firecrawl_scrape | https://www.coursera.org/learn/wilderness-first-aid-introduction (json) | 2026-09-24 | ok |
| 282 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/content-marketing-in-hindi (json) | 2026-09-24 | ok |
| 283 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/wordpress-in-hindi (json) | 2026-09-24 | ok |
| 284 | firecrawl_scrape | https://www.udemy.com/course/tallyprime-training-with-gst-2022-updated-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 285 | firecrawl_scrape | https://www.udemy.com/course/microsoft-power-bi-for-beginners-in-hindi/ (json) | 2026-09-24 | ok (price not rendered) |
| 286 | firecrawl_scrape | https://www.coursera.org/learn/fundamentals-of-graphic-design (json) | 2026-09-24 | ok |
| 287 | firecrawl_scrape | https://www.coursera.org/learn/introduction-to-customer-service (json) | 2026-09-24 | ok |
| 288 | firecrawl_scrape | https://www.coursera.org/learn/communication-skill-course (json) | 2026-09-24 | ok |
| 289 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/front-end-development-html (json) | 2026-09-24 | ok |
| 290 | firecrawl_scrape | https://www.udemy.com/course/software-manual-testing-full-course-in-hindi-urdu/ (json) | 2026-09-24 | ok (price not rendered) |
| 291 | firecrawl_scrape | https://www.coursera.org/learn/customer-service-fundamentals (json) | 2026-09-24 | ok (used only to check curated record coursera_customer_service_fundamentals; no new record) |

## Fill-in pass for non-recommendable courses (2026-09-24)
Goal: fill `cost_inr`, `total_hours`, `languages`, `device` for the 98 curated records that were not recommendable. Only `proxy: basic` was used (no stealth/actions/profiles/logins, no crawl/map); `location: IN` selected the Indian storefront on Udemy/edX/SIDH. 81 Firecrawl calls in total (Udemy: 37 page reads). No domain returned 403/captcha; learning.tsscindia.com failed to load (logged, not retried).

**Result:** recommendable courses 323 -> 377 of 421 (Udemy 1 -> 36 of 36). `validate.py` ends with "OK: no errors".

**Rules applied**
- Udemy: `cost_inr` = the original/list (strikethrough) INR price, not the sale price; `cost_note` records both. Paid records without them got an honest bilingual `why_paid` and, where a free course with overlapping skills exists, a `free_alternative_id` (null for the two AutoCAD courses: no free AutoCAD course in the catalogue).
- Price surprises: 4 Udemy courses are now **free** - `web_udemy_canva_graphic_design_hindi`, `web_udemy_canva_beginners_hindi`, `web_udemy_power_bi_hindi_part1`, `web_udemy_basic_computer_course_hindi` (cost 0; their free_alternative_id/why_paid cleared). Their `credential` still says "Udemy certificate of completion"; Udemy normally gives no certificate for free courses - re-check. List prices range from ₹799 to ₹3,959 while sale prices were ₹449-₹629.
- IGNOU: full-programme fee from each programme page (CPHA ₹7,500, CCITSK ₹5,900, CIT ₹6,200, CNCC ₹2,600, CHHA ₹6,000; exam fee extra for CNCC/CHHA). Hours = credits x 30 (IGNOU: "one credit is equal to 30 hours of learners' study time"). CIT medium corrected to English only (page says "Medium of Instruction: English").
- MSME TC Rohtak CNC turning: ₹25,000, 780 h (corrected from 200 h); no tuition fee for SC/ST.
- SIDH: telecom electrician (hi) ₹199, mobile repairing (en) ₹199, web design (hi) free.
- Coursera hours: weeks x hours/week as shown (20 h each for the three /learn courses); Meta SMM = sum of listed course hours (82 h). Note: the ASU lesson-design page FAQ says materials may need the paid Certificate experience/free trial - its existing `cost_inr: 0` should be re-checked.
- edX: both show an audit option -> cost 0; hours use the upper end of the weekly range (ACCA 5x8 = 40 h, Dartmouth 4x5 = 20 h); device phone (official app, no software practice).
- Device: FutureLearn -> phone (help centre: works at all browser widths incl. mobile); 3 Microsoft Learn reading modules -> phone by rule; IGNOU CNCC/CHHA -> phone (official IGNOU e-Content app; CHHA practicals in person); IGNOU CCITSK -> computer (IT skills practice).

**Still not recommendable (44) and why**
- Great Learning (11) and Simplilearn SkillUp (11): pages do not state the teaching language (re-checked a full GL page and a Simplilearn page); `web_simplilearn_business_analytics_excel` also has no hours.
- SWAYAM/NIOS (6): preview pages render only the Course Information tab; duration/language/fees sit behind a tab click (actions not allowed).
- HubSpot (3), Cisco NetAcad Digital Awareness/Safety (2), IBM SkillsBuild (2): no official learning app and the pages do not mention mobile access -> device unknown.
- Wadhwani 21st Century Employability: no official page with hours/languages.
- Cost unknown: ISTQB (only an unofficial fee source, ~₹6,844 incl. GST, not used), Red Cross first aid (no fee published; varies by branch), NIELIT online solar (URL now redirects to an error page), MSME TC metrology (page 404), TSSC portal (site failed to load), ATDC sewing operator (fee "as per the Common Norms notification"; learner cost not stated), PSARA guard training (fees vary, no single provider), PMGDISHA (main phase ended), Cisco IT Essentials (fee set by each partner institute).

### Call log (this pass)

| # | tool | query / url | date | result |
|---|------|-------------|------|--------|
| 1 | firecrawl_scrape | https://www.udemy.com/course/microsoft-excel-beginners-to-advance-level-course-hindi/ (query, IN) | 2026-09-24 | ok - ₹589 (list ₹3049) |
| 2 | firecrawl_scrape | https://www.udemy.com/course/tally-prime-basic-to-advance-course-in-hindi/ (query, IN) | 2026-09-24 | ok (price not rendered; retried later) |
| 3 | firecrawl_scrape | https://www.udemy.com/course/english-speaking-course-beginner-advance-hindi-to-english/ (query, IN) | 2026-09-24 | ok - ₹569 (list ₹3959) |
| 4 | firecrawl_scrape | https://www.udemy.com/course/mobile-hardware-course/ (query, IN) | 2026-09-24 | ok - ₹459 (list ₹799) |
| 5 | firecrawl_scrape | https://www.udemy.com/course/computerrepairing/ (query, IN) | 2026-09-24 | ok (price not rendered; retried later) |
| 6 | firecrawl_scrape | https://www.udemy.com/course/learn-video-editing-beginner-to-advanced-in-hindi/ (query, IN) | 2026-09-24 | ok (price not rendered; retried later) |
| 7 | firecrawl_scrape | https://www.udemy.com/course/canva-basic-to-advanced-graphic-designing-in-hindi/ (query, IN) | 2026-09-24 | ok - Free |
| 8 | firecrawl_scrape | https://www.udemy.com/course/complete-autocad-course/ (query, IN) | 2026-09-24 | ok - ₹469 (list ₹3289) |
| 9 | firecrawl_scrape | https://www.udemy.com/course/cctv-installation-course-hindi/ (query, IN) | 2026-09-24 | ok - ₹459 (list ₹1859) |
| 10 | firecrawl_scrape | https://www.udemy.com/course/10kw-ongrid/ (query, IN) | 2026-09-24 | ok - ₹459 (list ₹799) |
| 11 | firecrawl_scrape | https://www.udemy.com/course/data-entry-course-in-hindi-language/ (query, IN) | 2026-09-24 | ok - ₹499 (list ₹2779) |
| 12 | firecrawl_scrape | https://www.udemy.com/course/basic-to-advance-makeup-course-in-hindi/ (query, IN) | 2026-09-24 | ok - ₹519 (list ₹1839) |
| 13 | firecrawl_scrape | https://www.udemy.com/course/gst-the-complete-goods-and-services-tax-course-in-hindi/ (query, IN) | 2026-09-24 | ok - ₹619 (list ₹2799) |
| 14 | firecrawl_scrape | https://www.udemy.com/course/manual_testing_for_job/ (query, IN) | 2026-09-24 | ok - ₹489 (list ₹2309) |
| 15 | firecrawl_scrape | https://www.udemy.com/course/powerbi-learn-in-hindi-for-beginners-to-pro/ (query, IN) | 2026-09-24 | ok - ₹459 (list ₹2939) |
| 16 | firecrawl_scrape | https://www.udemy.com/course/beginners-stitching-course-basic-indian-sewing-course/ (query, IN) | 2026-09-24 | ok - ₹469 (list ₹1909) |
| 17 | firecrawl_scrape | https://www.udemy.com/course/indian-saree-blouse-stitching-course-for-beginners/ (query, IN) | 2026-09-24 | ok - ₹459 (list ₹1679) |
| 18 | firecrawl_scrape | https://www.udemy.com/course/basic-computer-course-in-hindi/ (query, IN) | 2026-09-24 | ok - Free |
| 19 | firecrawl_scrape | https://www.udemy.com/course/zero-to-advance-in-computers-in-hindi-2023/ (query, IN) | 2026-09-24 | ok - ₹519 (list ₹809) |
| 20 | firecrawl_scrape | https://www.udemy.com/course/mobile-repairing-course-online-full-a-to-z-urdu-hindi/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹799) |
| 21 | firecrawl_scrape | https://www.udemy.com/course/laptop-hardware-course/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹2319) |
| 22 | firecrawl_scrape | https://www.udemy.com/course/ms-office-complete-training-in-hindi-basic-to-expert-level/ (query, IN) | 2026-09-24 | ok - ₹529 (list ₹3209) |
| 23 | firecrawl_scrape | https://www.udemy.com/course/video-editing-course-for-beginner/ (query, IN) | 2026-09-24 | ok - ₹459 (list ₹799) |
| 24 | firecrawl_scrape | https://www.udemy.com/course/tally-prime-full-course-in-hindi/ (query, IN) | 2026-09-24 | ok - ₹459 (list ₹799) |
| 25 | firecrawl_scrape | https://www.udemy.com/course/learn-complete-data-entry-in-one-shot-in-hindi-language/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹799) |
| 26 | firecrawl_scrape | https://www.udemy.com/course/autocad-electrical-in-hindi/ (query, IN) | 2026-09-24 | ok - ₹519 (list ₹2869) |
| 27 | firecrawl_scrape | https://www.udemy.com/course/certificate-in-medical-records-management-g/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹799) |
| 28 | firecrawl_scrape | https://www.udemy.com/course/certificate-course-in-pharmacy/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹799) |
| 29 | firecrawl_scrape | https://www.udemy.com/course/excel-practical-training-in-hindi-for-job-and-office-work/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹799) |
| 30 | firecrawl_scrape | https://www.udemy.com/course/learn-software-testing-in-hindi/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹1349) |
| 31 | firecrawl_scrape | https://www.udemy.com/course/canva-for-beginners-in-hindi-learn-canva-make-design-easy/ (query, IN) | 2026-09-24 | ok - Free |
| 32 | firecrawl_scrape | https://www.udemy.com/course/advance-computer-course-in-hindi-urdu/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹1409) |
| 33 | firecrawl_scrape | https://www.udemy.com/course/tallyprime-training-with-gst-2022-updated-in-hindi/ (query, IN) | 2026-09-24 | ok - ₹449 (list ₹799) |
| 34 | firecrawl_scrape | https://www.udemy.com/course/microsoft-power-bi-for-beginners-in-hindi/ (query, IN) | 2026-09-24 | ok - Free |
| 35 | firecrawl_scrape | https://www.udemy.com/course/software-manual-testing-full-course-in-hindi-urdu/ (query, IN) | 2026-09-24 | ok - ₹519 (list ₹799) |
| 36 | firecrawl_scrape | https://www.udemy.com/course/tally-prime-basic-to-advance-course-in-hindi/ (query, IN, waitFor 8000; retry) | 2026-09-24 | ok - ₹549 (list ₹2959) |
| 37 | firecrawl_scrape | https://www.udemy.com/course/computerrepairing/ (query, IN, waitFor 8000; retry) | 2026-09-24 | ok - ₹449 (list ₹799) |
| 38 | firecrawl_scrape | https://www.udemy.com/course/learn-video-editing-beginner-to-advanced-in-hindi/ (query, IN, waitFor 8000; retry) | 2026-09-24 | ok - ₹629 (list ₹2479) |
| 39 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/tallyprime-tutorial (query) | 2026-09-24 | ok - no language stated |
| 40 | firecrawl_scrape | https://www.simplilearn.com/learn-ms-excel-free-training-course-skillup (query) | 2026-09-24 | ok - no language stated |
| 41 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/spoken-english (query) | 2026-09-24 | MCP timeout (60 s) |
| 42 | firecrawl_scrape | https://www.mygreatlearning.com/academy/learn-for-free/courses/spoken-english (markdown) | 2026-09-24 | ok - full page, no language stated |
| 43 | firecrawl_scrape | https://www.coursera.org/learn/lesson-design (query) | 2026-09-24 | ok - 2 weeks at 10 h/week |
| 44 | firecrawl_scrape | https://www.coursera.org/learn/low-intermediate-english-shopping-customer-service (query) | 2026-09-24 | ok - 2 weeks at 10 h/week |
| 45 | firecrawl_scrape | https://www.coursera.org/learn/retail-management-supply-chain-fundamentals (query) | 2026-09-24 | ok - 2 weeks at 10 h/week |
| 46 | firecrawl_scrape | https://www.coursera.org/professional-certificates/facebook-social-media-marketing (query) | 2026-09-24 | ok - course hours 18+18+12+15+12+7 |
| 47 | firecrawl_scrape | https://www.edx.org/learn/bookkeeping/acca-introduction-to-bookkeeping (query, IN) | 2026-09-24 | ok - 5 weeks, 5-8 h/week |
| 48 | firecrawl_scrape | https://www.edx.org/learn/retail/dartmouth-college-retail-fundamentals (query, IN) | 2026-09-24 | ok - 4 weeks, 3-5 h/week |
| 49 | firecrawl_scrape | https://www.edx.org/learn/retail/dartmouth-college-retail-fundamentals (query, enrolment tracks) | 2026-09-24 | ok - Audit (access expires) / Certificate US$249 |
| 50 | firecrawl_scrape | https://www.edx.org/learn/bookkeeping/acca-introduction-to-bookkeeping (query, enrolment tracks) | 2026-09-24 | ok - 'Audit course' option |
| 51 | firecrawl_scrape | https://academy.hubspot.com/courses/digital-marketing (query) | 2026-09-24 | ok - no mobile mention |
| 52 | firecrawl_scrape | https://www.netacad.com/courses/digital-awareness?courseLang=en-US (query) | 2026-09-24 | ok - no mobile mention |
| 53 | firecrawl_scrape | https://www.futurelearn.com/courses/workplace-english (query) | 2026-09-24 | ok - no mobile mention |
| 54 | firecrawl_scrape | https://skillsbuild.org/adult-learners/try-it-before-you-register (query) | 2026-09-24 | ok - no mobile mention |
| 55 | firecrawl_search | FutureLearn app Android iOS learn on mobile official | 2026-09-24 | ok |
| 56 | firecrawl_search | Cisco Networking Academy courses mobile phone tablet supported devices netacad.com | 2026-09-24 | ok - nothing relevant |
| 57 | firecrawl_scrape | https://futurelearn-for-business.zendesk.com/hc/en-us/articles/13365383604626-How-is-learning-delivered-on-FutureLearn (query) | 2026-09-24 | ok - works on mobile browsers |
| 58 | firecrawl_scrape | https://onlinecourses.swayam2.ac.in/nos25_ge26/preview (query) | 2026-09-24 | ok - Summary tab not rendered |
| 59 | firecrawl_search | swayam2 NIOS vocational "Basic Computing" 608 course duration language weeks | 2026-09-24 | ok - nothing usable |
| 60 | firecrawl_scrape | https://onlinecourses.swayam2.ac.in/nos25_ge14/preview (markdown, waitFor 10000) | 2026-09-24 | ok - only Course Information tab; stopped SWAYAM |
| 61 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CCITSK (query, waitFor 6000) | 2026-09-24 | ok - ₹5,900 full programme |
| 62 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CIT (query, waitFor 6000) | 2026-09-24 | ok - ₹6,200 full programme |
| 63 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CNCC (query, waitFor 6000) | 2026-09-24 | ok - ₹2,600 full programme |
| 64 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CHHA (query, waitFor 6000) | 2026-09-24 | ok - ₹6,000 full programme |
| 65 | firecrawl_scrape | https://www.ignou.ac.in/schools/programme/CPHA (query, waitFor 6000) | 2026-09-24 | ok - ₹7,500 full programme |
| 66 | firecrawl_search | site:ignou.ac.in "one credit" "30 hours" study | 2026-09-24 | ok - 1 credit = 30 h |
| 67 | firecrawl_search | IGNOU e-Content mobile app study material official ignou.ac.in | 2026-09-24 | ok - official e-Content app page |
| 68 | firecrawl_scrape | https://www.nielit.gov.in/content/online-course-solar-power-installation (query) | 2026-09-24 | redirects to NIELIT error page |
| 69 | firecrawl_scrape | https://www.msmetcrohtak.org/courses/cccm-2/ (query) | 2026-09-24 | ok - ₹25,000, 780 h |
| 70 | firecrawl_scrape | https://atdcindia.co.in/atdc-sponsored-courses/ (query) | 2026-09-24 | ok - fee 'as per the Common Norms notification' |
| 71 | firecrawl_scrape | https://msmetcblr.org/short-term-course/ (query) | 2026-09-24 | Page Not Found |
| 72 | firecrawl_search | Indian Testing Board ISTQB Foundation Level CTFL exam fee INR | 2026-09-24 | ok - only unofficial fee source |
| 73 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/59f81c85-efb5-41db-aaeb-f086a6ce9348 (query, IN) | 2026-09-24 | ok - Paid 199 |
| 74 | firecrawl_scrape | https://learning.tsscindia.com/ (query) | 2026-09-24 | failed - all scraping engines failed; not retried |
| 75 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/50225429-7095-4388-be7e-935c60a4c7c4 (query, IN) | 2026-09-24 | ok - Paid 199 |
| 76 | firecrawl_scrape | https://www.skillindiadigital.gov.in/courses/detail/9ba1b184-eaae-4a5d-b007-4bad84273a22 (query, IN) | 2026-09-24 | ok - Free |
| 77 | firecrawl_search | site:indiantestingboard.com Foundation Level exam fee | 2026-09-24 | no results |
| 78 | firecrawl_scrape | https://www.pearsonvue.com/us/en/itb.html (query) | 2026-09-24 | ok - no fee shown |
| 79 | firecrawl_search | Indian Red Cross Society first aid training course fee duration site:indianredcross.org | 2026-09-24 | ok |
| 80 | firecrawl_search | Wadhwani Foundation "21st Century Employability Skills" course duration hours languages Hindi | 2026-09-24 | ok - no official hours/languages |
| 81 | firecrawl_scrape | https://www.indianredcross.org/ircs/program/firstaid/ (query) | 2026-09-24 | ok - no fee shown |

## 2026-09-29 data-quality changes (life-skill / "Learn a skill" data pass)

- Removed `web_mslearn_intro_office_home_business_2024` (0.35 h): the Microsoft Learn page (re-read 2026-09-29)
  is a product overview of Office Home & Business 2024 (what's included, when to buy it vs Microsoft 365), not
  a course that teaches Word/Excel/PowerPoint, so it was wrongly tagged `ms_word`/`excel_basic`/`ms_powerpoint`.
- Every record now carries `skill_depth` (see CONTRACT.md §3).
