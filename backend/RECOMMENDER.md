# CourseDigi recommender v1 (rule-based)

Code: `coursedigi_backend/recommender/` — `engine.py` (algorithm), `snapshot.py` (data), `config.py`
(knobs), `text.py` (every bilingual sentence it generates), `search.py` (city search).

The engine is a set of **pure functions over an in-memory `Snapshot`** (skills, roles, recommendable
courses, cities, demand). The API keeps one snapshot in memory and rebuilds it when `max(data_loads.id)`
changes, i.e. after any loader run. Same input + same snapshot ⇒ byte-identical output: every set is
iterated in sorted order and every ranking ends in an id tie-break.

```
recommend(snapshot, answers, roleId?) -> Roadmap        (web/src/api/types.ts, camelCase)
```

## How job demand flows in

```
job sites ──scraper (DuckDB)──► canonical postings ──role = best job_keywords match; skills = tagger──►
  scraper/exports/role_demand.csv  (city, role, postings_total, window)
  scraper/exports/skill_demand.csv (city, role, skill, postings_with_skill, postings_total, share, window)
  scraper/exports/role_coverage.csv (city, role, sampled, postings_found, window)  - was the role searched?
      ──coursedigi-backend load demand──► MySQL role_demand / skill_demand / role_coverage ──► Snapshot
```

Demand is used three ways: (a) the honest `demand` sentence on each role card, (b) the demand part of the
role score, (c) extra skills added to the gap when many local postings ask for them.

## Input

The web `Answers`. Required: `qualification`, `english`, `device`, `cityId` (else error `validation`).
Defaults: `relocation=city`, `hours=5to10`, `budget=0`, `interests=[]`. `trade` (ITI trade / diploma branch,
ids in CONTRACT §2) is kept only when it belongs to the qualification (an ITI trade with `iti`, a branch with
`diploma`); anything else — unknown id, stale value after the qualification changed — is ignored, never an
error. Unknown skill ids are ignored
(e.g. old ids from the web mock); an unknown `cityId` is a `validation` error. Optional `roleId` selects
the role whose path is built.

**Skills held** = ticked skills ∪ skills implied by the answers ∪ all prerequisites of those (knowing Excel
implies knowing computer basics). Implied skills come from a rules file,
`coursedigi_backend/recommender/implied_skills.yaml` (override the path with `COURSEDIGI_IMPLIED_SKILLS`, or
inline via `COURSEDIGI_RECS_CONFIG={"implied_rules": {"rules": [...]}}`). Each rule has `when` (answer → any-of
values; several keys must all match; keys `qualification | subject | trade | english | teaching | device`) and
`skills`. Skill ids missing from the taxonomy are ignored (a test checks the default file against
`shared/taxonomy/skills.yaml`). Default rules:

| Rule | When | Implies | Why |
|---|---|---|---|
| school_maths | qualification class12 or higher (not `other`) | `basic_maths` | maths to class 10 is compulsory |
| iti_workshop | qualification `iti` | `workplace_safety` | every ITI trade teaches and examines workshop safety |
| engineering_computers | qualification `engineering` | `computer_basics` | computer lab courses in every branch |
| computer_degree | subject `computer` | `computer_basics`, `internet_email` | BCA / B.Sc CS |
| commerce_accounts | subject `commerce` | `accounting_basics` | financial accounting is core to B.Com |
| english_basic | english medium/high | `english_basic` | self-rated |
| english_good | english high | `spoken_english`, `english_writing` | self-rated |
| hindi_schooling | qualification class12 or higher AND english low/medium | `hindi_communication` | studied in Hindi or a regional language; functional everyday Hindi (see limitation) |
| owns_smartphone | any device answer | `smartphone_internet` | they are using the app |
| trained_teacher | B.Ed / D.El.Ed | `teaching_kids`, `child_development` | teaching practice + child psychology |
| tet_passed | CTET / STET | `child_development` | examined |
| iti_electrician | ITI electrician / wireman | `electrical_wiring`, `electrical_safety` | core practicals of the trade |
| iti_welder | ITI welder | `welding` | the whole trade |
| iti_fitter | ITI fitter | `fitting_benchwork`, `measuring_instruments` | bench fitting with vernier/micrometer |
| iti_turner_machinist | ITI turner / machinist | `machining`, `measuring_instruments` | lathe / milling work |
| iti_mmv | ITI mechanic motor vehicle | `four_wheeler_service` | servicing light motor vehicles |
| iti_two_wheeler | ITI two-wheeler mechanic | `two_wheeler_service` | |
| iti_electronics | ITI electronics mechanic | `electronics_basics` | |
| iti_refrigeration_ac | ITI refrigeration & AC | `ac_refrigeration` | |
| iti_copa | ITI COPA | `computer_basics`, `ms_word`, `excel_basic` | examined in COPA |
| iti_plumber | ITI plumber | `plumbing` | |
| iti_draughtsman | ITI draughtsman civil / mechanical | `engineering_drawing` | |
| iti_sewing | ITI sewing technology | `tailoring`, `sewing_machine_operation` | |
| iti_cosmetology | ITI cosmetology | `beauty_basics` | |
| diploma_engineering_drawing | diploma mechanical / civil / automobile | `engineering_drawing` | first-year Engineering Graphics |
| diploma_electrical | diploma electrical | `electrical_safety` | |
| diploma_electronics | diploma electronics (ECE) | `electronics_basics` | |
| diploma_computer | diploma computer / IT | `computer_basics`, `internet_email` | |
| diploma_pharmacy | D.Pharm | `pharmacy_dispensing` | core of the course |

The table is deliberately **conservative**: an implied skill is never taught, so a wrong guess leaves a real
gap. Trade skills come only from the `trade` answer, never from the qualification alone (`diploma` by itself
implies only `basic_maths`: a diploma may be pharmacy or fashion, not engineering); ITI mechanic diesel,
carpenter, diploma chemical / textile and "other" imply nothing specific. Skills held count towards
"You already have N of M skills" in the reasons.

## 1. Eligibility (per role)

| Rule | Excluded when |
|---|---|
| Qualification | rank(user) < rank(role.min_qualification). Ranks (CONTRACT §2): other = class12 = 0, iti = diploma = 1, graduate = engineering = 2, postgraduate = 3 |
| Subject | role has `accepted_subjects`, user is graduate-level (rank ≥ 2) and their subject is not in the list. Engineering counts as `science`/`computer` (`engineering_subjects`). A graduate with no subject answer is not excluded |
| Teaching qualification | role has `requires_teaching_qual` and the user has none of them (any-of) |
| English | user is **two or more** levels below `english_min`. Exactly one level below ⇒ `fit: "stretch"`; otherwise `fit: "good"` |
| Device (job) | user's device rank < `device_min` rank (phone < shared_computer < own_computer) |
| Device (training) | user has only a phone and some required skill still to learn (or its prerequisite) is taught **only** by computer courses |

Skills that no course teaches at all do not exclude anyone (that is a data gap, reported as a note for all
users, not a device problem).

## 2. Demand

Area = the user's city; `relocation=state` ⇒ all cities of that state; `india` ⇒ all cities. **Data cities** =
the cities in the area that have any demand or coverage rows (in the 2026-09 export: Jaipur and Lucknow only).
Per role: `local` = postings in the user's city, `total` = postings in the area (from `role_demand`, or the
largest `postings_total` in `skill_demand` for that city+role when `role_demand` is missing), and
`weighted = local + relocation_weight × (total − local)` (moving is costly, so other cities count half).

**Searched or not (role coverage).** The scraper could not search every role in every city (it ran out of
Firecrawl credits), so a role missing from `role_demand` is *unknown*, not zero. `role_coverage.csv` records
which roles were searched in each city (`sampled`; see CONTRACT §4). A role counts as searched in a city
when it has postings there, or its coverage row says `sampled=1`. A city with demand rows but no coverage
rows (an old export, or the file absent) counts every role as searched, which is the pre-coverage behaviour. A
role is *sampled in the area* if it was searched in at least one data city.

Demand sentence (bilingual), in order of precedence:

| Situation | Text (en) |
|---|---|
| no data city in the area | `Lucknow: no job data collected yet` + note "We don't have job-post data for Lucknow yet, so jobs are ranked on your answers only." |
| role not searched in any data city | `Jaipur: we haven't collected job posts for this role yet` ("…इकट्ठा नहीं किए हैं") |
| searched, 0 postings | `Jaipur: no job posts found for this in the last 60 days` |
| fewer than `min_postings_for_signal` | `Jaipur: only 6 job posts in the last 60 days - not enough data to be sure` |
| ≤ 3 data cities in the area, role searched in several | per-city breakdown `Jaipur: 9, Lucknow: 1 job posts in the last 60 days` |
| otherwise | `Jaipur: 120 job posts in the last 60 days` |
| > 3 data cities (future) | `Jodhpur: 30, Rajasthan: 150 job posts…` (area label; home count left out when the role wasn't searched there) |

Place names are the **data cities where the role was searched**, not the area. A Sitapur user who may move
within UP sees "Lucknow: 25 job posts…", not "Uttar Pradesh: 25", because only Lucknow was searched. The
"job numbers include …" note appears only when data cities other than the home city are really counted, and
it names them. When the **selected** role was not searched, the roadmap adds a note: "We haven't collected job
posts for "Tailor" in Lucknow yet, so its place in the list doesn't use local job numbers."

Days = span of the export windows in the area.

## 3. Scoring and role list

For every eligible role a full skill gap (§4) and course path (§5) are computed, then

```
score = w_demand   × demand      demand = log(1+weighted) / log(1+max weighted among SAMPLED eligible roles);
                                          roles not searched in the area: neutral = unsampled_demand
                                          (default: median of the sampled eligible roles' demand; 0.5 when
                                          fewer than 3 sampled roles); 0.5 for everyone when the area has no data
      + w_interest × interest    1 if any of the user's interests is one of the role's, 0 if not, 0.5 if no interests given
      + w_skills   × held        share of the role's required skills already held
      + w_weeks    × speed       1 − min(path weeks, weeks_horizon) / weeks_horizon
      − stretch_penalty          if fit = stretch
      − uncovered_penalty × (required skills NO course in the catalogue teaches: a data gap, same for everyone)
      − blocked_required_penalty × (required skills that courses exist for, but none this learner can take)
      + w_subject                if the role uses the user's degree subject (below)
      + w_trade                  if the role lists the user's ITI trade / diploma branch in preferred_trades
      − overqualification_penalty × (user qualification rank − role minimum rank)   [not applied when the role uses the degree or the trade]
```

**Roles the learner can't train for go last.** A required skill is *blocked* when the catalogue has courses for
it but every one is ruled out by this learner's answers: device (phone-only), language (low English → Hindi
needed), money budget, or a full-time centre course the learner can't attend at `lt5` / `5to10` hours a week.
Each blocked required skill costs `blocked_required_penalty` (0.3), and with `blocked_roles_last` (default on)
such roles are sorted after every role the learner can fully train for. They stay in the list, lower down, and
are still selectable: up to `max_roles` trainable roles are shown, then up to `max_blocked_roles_shown` (3) of
the best-scoring blocked ones. The reason says why: "Training for this is usually full-time at a centre - possible if you
can give about 25 hours a week." ("…अगर आप हफ़्ते में लगभग 25 घंटे दे सकें तो संभव है।") or "We couldn't find
training for Software testing basics that fits your phone/computer, language and budget yet." Blocked *nice* or
demand-derived skills are not "required": they only lose the small coverage terms as before.
Example: a Class 12 phone user with 5–10 h/week no longer gets telecaller as #1, because tele-calling is only
taught by a 300 h full-time PMKVY course. With 20+ h/week the same learner can get it.

**Subject affinity** (graduates / postgraduates / engineers only). A role "uses the degree" when:
* the user's subject is in the role's `preferred_subjects` (soft, optional roles.yaml key) or
  `accepted_subjects` (hard) — for engineering graduates the subject counts as
  `engineering_preferred_subjects` (default `computer`; narrower than the eligibility mapping, so an engineer
  is *allowed* into a science role but it is not treated as using their degree);
* or, for roles that declare neither list (and always for engineering), the role's field is in
  `subject_field_affinity[subject]` (config; default commerce → banking/finance/accounts, computer → IT,
  testing, web dev, data; science → healthcare support; education → teaching; engineering → IT, testing,
  web dev, data, electrical, mechanical, automotive).

The reason then says "It uses your commerce degree." ("इसमें आपकी कॉमर्स की पढ़ाई काम आएगी।").

**Trade affinity** (ITI / diploma only). A role "uses the trade" when the user's `trade` is in the role's
`preferred_trades` (optional roles.yaml key, e.g. `electrician: [electrician, wireman, electrical]`,
`fitter: [fitter, mechanical]`); `other` never matches. `w_trade` (0.25) is larger than `w_subject` because a
trade is more specific than a degree subject, and the overqualification penalty is dropped for these roles (an
ITI plumber applying for a plumber job, whose minimum is `other`, is not overqualified). Reason: "It uses your
ITI electrician training." ("इसमें आपकी ITI इलेक्ट्रीशियन की ट्रेनिंग काम आएगी।") / "It uses your mechanical
diploma." ("इसमें आपका मैकेनिकल डिप्लोमा काम आएगा।").

Sorted by score (rounded to 6 decimals), then the role's order in roles.yaml, then id; the top `max_roles`
are returned. If a requested `roleId` is eligible but outside the top list it is appended, so
`selectedRoleId` is always one of `roles`. `reason` = the role's `summary` + concrete why:
"You already have 3 of the 5 skills it needs." / "Matches your interest in computers." / "Your B.Ed counts
for this job." / "It needs a little more English than you have now." (all bilingual).

The overqualification term exists because otherwise a job with nothing left to learn (e.g. data entry for
an engineer) always wins on `held` and `speed`; it nudges graduates towards jobs that use their degree when
those are also open to them.

## 4. Skill gap (selected role = `roleId` if eligible, else the top role)

```
needed = required_skills
       ∪ skills mentioned in ≥ demand_share_threshold (25%) of the role's postings in the area
         (only when the area has ≥ min_postings_for_signal postings for the role)
expand: for each needed skill the user does not hold, add its prerequisites (transitively),
        prerequisites first (DFS post-order)
gap.have = expanded ∩ held       gap.need = expanded − held
```

Share across several cities = Σ postings_with_skill / Σ postings_total over the cities that have skill rows.

## 5. Course path

1. **Candidates**: only complete, active courses (CONTRACT §3) that teach at least one gap skill, and
   * device: phone-only users ⇒ `device = phone`; shared/own computer ⇒ any;
   * language: English `low` ⇒ the course must include Hindi; `medium` ⇒ Hindi preferred (tie-break);
   * budget: the **total cost of the path** must stay ≤ the cap (`0` ⇒ ₹0, `1000`, `5000`, `more` ⇒ no cap).
     The web question is about the next 6 months; v1 treats the whole path as that period.
   * **attendance**: a *full-time centre course* (`mode` in `fulltime_modes` = in_person, longer than
     `fulltime_exclude_hours` = 60 h) is excluded for learners who answered `lt5` or `5to10` hours a week:
     centres (PMKVY/Skill India job-role courses, ITI, RSETI, DDU-GKY, JSS) run ~4–6 h a day and can't be
     attended in a few hours a week. Short centre courses (≤ 60 h) stay available. If a gap skill is left
     uncovered only because of this, the roadmap says so instead of "no course found": "Training for
     Tele-calling is usually full-time at a training centre: you'd need about 25 hours a week for about 12
     weeks. If you can make that time, change your weekly hours answer to see it."
2. **Greedy weighted set cover by coverage per effort**, one course per step until every gap skill is covered
   or nothing fits. For each candidate:

   ```
   value  = Σ weight(still-missing gap skills it teaches)       weight 1.0 for the role's required skills and
                                                                their prerequisites, extra_skill_weight (0.8)
                                                                for skills added from local demand
   effort = max(total_hours, min_effort_hours=10)
            × recognition_effort_factor   government 0.8, industry 0.85, university 0.9, completion 1.0
            × non_hindi_factor (1.3)      English-only course while Hindi is preferred (English = medium)
            × off_field_factor (1.5)      course not tagged with the role's field
            × (1 + off_topic_factor 0.15 × taught skills that are neither in the gap nor held)
            × below_level_factor (2.0)    course level < the level the qualification implies
                                          (qualification_course_level: ITI/diploma/graduate → 2) AND ≥ 50%
                                          of what it teaches is already held
            × mode_effort_factor          in_person 2.0, blended 1.4 — only when an online candidate also
                                          teaches one of the skills it would cover
   pick   = highest value / effort; ties: recognition → Hindi → online first → fewer hours → cheaper → id
   ```

   This replaced "most skills covered first, then recognition". Example from review: an ITI electrician who
   already had wiring and safety was sent to a 300-hour, level-1, in-person "Assistant electrician" course just
   to pick up "workplace safety"; that course now costs 300 × 0.8 × 2 (below level) × 2 (in person) effort,
   and (with the implied-skills rules) workplace safety is not a gap for ITI graduates at all.
   * **free first**: the best free course is taken, *unless* a paid course that fits the remaining budget is
     **clearly better** than the best free course covering the same skills (`engine.paid_edge`, owner decision
     2026-10-22), covers at least as much value, and is at most `paid_upgrade_max_effort_ratio` (3×) the
     effort — then the paid course is taken and that free course becomes its `freeAlternative`. Clearly better,
     strongest first (the strongest reason wins when several paid courses qualify; each has its own `whyPaid`):
     1. `recognition` — its certificate is better recognised (government > industry > university > completion);
     2. `adds_certificate` — it gives a certificate and the free course gives none;
     3. `hindi` — it is taught in Hindi, the learner prefers Hindi (English low/medium; skill mode: language
        "hi") and the free course is English-only — and it does not drop a certificate the free one has;
     4. `paid_choice` — only with `prefer_paid_within_budget` (owner decision 2026-10-01; **off by default
        since 2026-10-22**): an equally recognised paid course with a certificate (`whyPaid`: "fits your
        budget … the free option is …").
     A paid course never wins with a less recognised certificate than the free one. A ₹0 budget still only
     ever gets free courses; the web's offline mock (`web/src/api/mock/paid.ts`) follows the same rules;
   * a paid course is also taken when **no free course** within the constraints teaches what is left.
   * **long-course penalty**: a course longer than `long_course_share` (50 %) of the role's training budget
     (below) costs `long_course_factor` (3×) the effort when up to `max_swap_courses` (2) shorter courses
     together teach the same still-missing skills in fewer hours.
3. **Clean-up**: courses made redundant by later picks are dropped (budget refunded).
3a. **Training budget ("Length").** Each role has a budget of training hours a sensible path should stay
   within: roles.yaml `max_training_hours`, else by the role's field class (`field_training_class` →
   `max_training_hours_by_class`): **entry** jobs open to class 12 (BPO/telecalling, sales/retail, delivery &
   warehouse, security, office/front desk, data entry, hospitality) 100 h; **skilled** digital/office/teaching jobs
   (IT support, testing, accounts/BFSI, marketing, design, web/data, teaching) 200 h; **trades** where the
   centre course *is* the qualification (electrical, mechanical, automotive, construction, telecom, beauty,
   tailoring, healthcare, agriculture) 450 h. roles.yaml overrides the odd ones (security guard 160 = PSARA
   training, CCTV technician 450, commis cook 400, developers 400–450 …). Then:
   1. a course whose only contribution is demand-derived / nice skills (not the role's required skills or
      their prerequisites) is dropped when the path is over budget **or** when that one course alone exceeds
      `long_course_share` of the budget; a note says what was left out ("To keep the path short we left out
      Basic English (asked for in some local job posts, but not essential). You can learn it later.");
   2. while still over budget, each long course (longest first) is swapped for up to 2 shorter courses that
      teach the same skills it alone provides in fewer total hours (free first; paid within the budget);
   3. if still over budget (the long course is the only one that fits the answers), it is kept and a note
      explains: "This path is longer than usual for this job (about 300 hours; up to 120 is typical) because
      "Customer care executive…" is the only course we found for Tele-calling that fits your answers."
   The readiness top-up (5) never pushes a path over the budget (its target is capped at the budget).
4. **Course prerequisites** (`prerequisites` in the course data), transitively: skipped when the user already
   holds every skill the prerequisite teaches; replaced by an ordering edge when other courses on the path
   already teach those skills; otherwise added if it fits device/language/budget, else a note says the
   prerequisite was left out.
5. **Readiness top-up.** A path of one 5-hour course is not "job-ready". Target hours = the role's
   `min_training_hours` (optional roles.yaml key; `0` disables) else `min_training_hours[role.min_qualification]`
   (config; 40 h, 20 h for roles open to everyone). If the path is shorter than the target **and** the learner
   learns at least one of the role's required skills on it, up to `max_topup_courses` (2) extra courses are
   added that teach those learned required skills again ("deepen"), each ≤ `topup_max_hours` (120 h), fitting
   device/language/remaining budget and with any course prerequisites already on the path. Choice: free first →
   in the role's field → one course that reaches the target → better recognition → higher level → more learned
   skills → online first → effort → id; each top-up deepens different skills than the previous one. Top-ups
   go last in the path and a note explains them ("Employers usually expect about 40 hours of training for this
   job, so we added … to go deeper."); a paid top-up gets a generated `whyPaid`. No top-up when the learner
   already holds every required skill (they get "Start applying!").
6. **Order**: topological sort (Kahn) on course-prerequisite edges, plus soft edges from the skill
   prerequisite graph (a course teaching `excel_basic` comes before one teaching `excel_advanced`); ties by
   top-up last, course level, skill depth, id. If the soft edges make a cycle only the hard edges are used.
7. **Step fields**: `weeks = max(1, ceil(totalHours / hoursPerWeek))`. For online courses hoursPerWeek comes
   from the hours answer (`lt5`→3, `5to10`→7, `10to20`→14, `20plus`→20). For **in_person / blended** courses
   the centre sets the pace: the course's `schedule_hours_per_week` (CONTRACT §3, optional) else
   `centre_hours_per_week` (in_person 25, blended 12). So a 300 h PMKVY course is 12 weeks for everyone, not 43
   weeks for someone with 7 h a week. `weeklyHours` in the response stays the learner's own number.
   `after` = titles of prerequisite courses placed earlier;
   `totalWeeks` = Σ weeks (courses are done one after another); `totalCostInr` = Σ costs.
   For paid courses: `whyPaid` = the curated text if present, else generated
   ("Costs ₹3,000, but its government-recognised certificate is trusted more by employers than the free
   option (…)" / "No free course for X fits your device and language, so this … is the best option within
   your budget"), and `freeAlternative` + `course.freeAlternativeId` = the free rival from step 2 or, if none,
   the course's curated `free_alternative_id` when that course itself fits the user's constraints.

**Notes** (bilingual, in this order when they apply): no local data; stretch role; numbers include the wider
area; skills no course could cover (distinguishing "doesn't fit your device/language/budget" from "no course
yet"); full-time centre course not attendable with the learner's hours; demand-only skills left out; path
still over its budget; skipped prerequisites; in-person / blended courses ("Classes for … are held at a nearby
training centre, usually full-time (about 25 hours a week) - check availability in your district." — the web
`RoadmapStep` has no per-step note field, so this is a roadmap note naming the courses); readiness top-up; nothing left to learn ("Start applying!"); every course free; Hindi courses
preferred. With no eligible role at all: empty roadmap, `selectedRoleId: null` and a note suggesting what to
change.

## Learn a skill (`skill_path.py`, `POST /skill-roadmap/preview`)

A separate, simpler path for ONE skill. Depths: basic < intermediate < advanced. A course's depth for a skill is
its `skill_depth` entry (courses YAML), else inferred: level ≤ 1 or ≤ 10 h → basic; ≥ 80 h or level 3 →
advanced; else intermediate.

1. **Range.** Start from `level` (none → basic, some → intermediate, confident → advanced); target from `goal`
   (basics → basic, confident → intermediate, certificate → at least intermediate). When the learner is already
   past the goal, one course at their level (note says so).
2. **One course per depth** in the range, from recommendable courses teaching the skill at that depth that are
   `usable` (job-mode rule: phone → phone courses; long full-time centre courses need 10+ h/week). Free first; a
   paid course when no free course fits that depth and it is within the budget left, or when a paid course that
   is clearly better than the free pick (`paid_edge`, as in job mode §5a) and at most 3× its hours fits the
   budget left (`whyPaid` like job mode; `freeAlternative` = the free rival or the curated `free_alternative_id` when usable). Then: language
   (hi/any → Hindi when available, en → English), device fit (computer learners → computer courses), online
   before centre, fewer hours (floored at `min_effort_hours`), better recognition, fewer skills (focused courses).
   For `certificate`, the LAST depth is chosen among courses that carry a certificate (credential present and not
   "No certificate …"), ranked language, device, mode, recognition, focus, hours; none → a plain course, a note,
   `goalReached: false`.
3. **Prerequisites** (level none only): the skill's prerequisite skills plus the skills of the chosen courses'
   prerequisite courses (depth 1) and their prerequisite skills (depth 2; no deeper). One basic course each
   (lowest depth available), skipped when the first chosen course already teaches it. Listed in `prereqsAdded`.
4. **Order**: depth-2 prerequisites, depth-1 prerequisites, then basic → advanced. `after`: each depth after the
   previous one; the first after the direct prerequisites.
5. `goalReached` = the target depth got a course (and, for certificate, one with a certificate).
   `usedInRoles` = ≤ 6 roles requiring the skill, most job posts (all cities) first, else A–Z. `canDo` = the
   skill's `can_do`. Notes: knows the basics / already past the goal; prerequisites added or not found; a depth
   with no course (full-time centre course vs hours; over budget; nothing that fits; none at all); phone rules
   out computer courses; language fallback; certificate found / not found; centre / blended courses; all free.

## Configuration

`RecConfig` (`config.py`); override any field with `COURSEDIGI_RECS_CONFIG='{"max_roles": 6}'`.

| Knob | Default | Meaning |
|---|---|---|
| `max_roles` | 8 | roles returned |
| `demand_share_threshold` | 0.25 | share of postings that makes a skill "demanded" |
| `min_postings_for_signal` | 10 | below this, demand is "not enough data" and adds no skills |
| `unsampled_demand` | `"median"` | demand component for roles never searched in the area: `"median"` of the sampled eligible roles, or a number 0..1 |
| `unsampled_median_min_roles` / `unsampled_demand_fallback` | 3 / 0.5 | with fewer sampled eligible roles, use the fallback |
| `relocation_weight` | 0.5 | weight of postings outside the home city |
| `w_demand`, `w_interest`, `w_skills`, `w_weeks` | 0.35, 0.25, 0.20, 0.20 | score weights |
| `stretch_penalty` | 0.15 | English one level short |
| `uncovered_penalty` | 0.05 | per required skill no course in the catalogue teaches (data gap) |
| `blocked_required_penalty` | 0.3 | per required skill blocked by the learner's device / language / budget / weekly hours |
| `blocked_roles_last` | true | list roles with a blocked required skill after all fully trainable roles |
| `max_blocked_roles_shown` | 3 | blocked roles still listed (after the trainable ones) |
| `overqualification_penalty` | 0.10 | per qualification rank above the role minimum |
| `weeks_horizon` | 52 | paths longer than this score 0 on speed |
| `weekly_hours` | lt5 3, 5to10 7, 10to20 14, 20plus 20 | hours band → hours per week |
| `budget_cap_inr` | 0, 1000, 5000, ∞ | budget answer → cap (`null` in JSON = ∞) |
| `implied_rules` | `implied_skills.yaml` | skills implied by answers (see "Skills held") |
| `engineering_subjects` | science, computer | subjects an engineering degree satisfies for `accepted_subjects` |
| `engineering_preferred_subjects` | computer | subjects an engineering degree counts as for the subject boost |
| `w_subject` | 0.15 | boost when the role uses the degree subject |
| `w_trade` | 0.25 | boost when the role lists the user's ITI trade / diploma branch (`preferred_trades`) |
| `subject_field_affinity` | see §3 | subject → field ids, for roles without subject lists |
| `min_effort_hours` | 10 | floor on course hours in the effort model |
| `extra_skill_weight` | 0.8 | value of a demand-added gap skill (required = 1.0) |
| `mode_effort_factor` | online 1.0, blended 1.4, in_person 2.0 | effort multiplier when an online alternative exists |
| `off_field_factor` / `off_topic_factor` | 1.5 / 0.15 | relevance multipliers |
| `below_level_factor` / `below_level_held_share` | 2.0 / 0.5 | penalty for lower-level courses that mostly re-teach held skills |
| `qualification_course_level` | other/class12 1, others 2 | course level a qualification implies |
| `recognition_effort_factor` | 0.8 / 0.85 / 0.9 / 1.0 | government / industry / university / completion |
| `non_hindi_factor` | 1.3 | English-only course when Hindi is preferred |
| `paid_upgrade_max_effort_ratio` | 3.0 | a better-recognised paid course may be at most this much more effort |
| `min_training_hours` | 40 h (other: 20 h) | readiness target by role min_qualification |
| `max_topup_courses` / `topup_max_hours` | 2 / 120 | readiness top-up limits |
| `field_training_class` / `default_training_class` | see §5 3a / skilled | field → entry / skilled / trade |
| `max_training_hours_by_class` | entry 100, skilled 200, trade 450 | training budget when roles.yaml has no `max_training_hours` |
| `long_course_share` / `long_course_factor` / `max_swap_courses` | 0.5 / 3.0 / 2 | long-course penalty and swaps |
| `centre_hours_per_week` | in_person 25, blended 12 | centre timetable when the course has no `schedule_hours_per_week` |
| `fulltime_modes` / `fulltime_exclude_hours` / `fulltime_blocked_bands` | in_person / 60 / lt5, 5to10 | full-time centre courses hidden from learners with few hours |

## Limitations (v1)

* **Hand-set weights.** Nothing is learned yet; the weights are judgement calls, tested only for sensible
  orderings on fixtures.
* **Demand quality depends on the scraper.** Role mapping is keyword-based; skill tagging is keyword-based;
  a few job boards and two cities to start. Thin data is labelled, not hidden, but rankings for cities with no
  data rely on answers alone.
* **Implied Hindi is a Hindi-belt assumption.** A Class 12+ learner with low/medium English is assumed to
  speak and write everyday Hindi (`hindi_schooling` rule). That holds for the launch cities (Jaipur,
  Lucknow, Hindi-belt towns). In non-Hindi states (Tamil Nadu, Kerala, Karnataka, West Bengal, the North-East)
  schooling is often in the regional language, and the rule can wrongly mark Hindi as known. Before expanding
  there, make the rule depend on the city's state or add a "languages you speak" question.
* **Blocked means "blocked by today's answers".** A role demoted for a full-time centre course comes back when
  the learner changes their hours answer; the reason tells them so. Demotion applies to required skills only.
* **Budgets and centre timetables are defaults, not facts.** Field-class budgets are judgement calls; most
  curated centre courses have no `schedule_hours_per_week` yet, so 25 h/week is assumed; the full-time
  exclusion uses the weekly-hours answer only (someone with 5–10 h who could take 3 months off is not asked).
  Weeks are still sequential; a learner can't combine a centre course with online study in this model.
* **Coverage is partial.** In the 2026-09 export, 38/75 roles were searched in Jaipur and 31/75 in Lucknow.
  Unsearched roles (most trades, healthcare, agriculture) get a neutral median demand, so they are neither
  buried nor boosted, but their ranking uses answers only. Searched-with-zero can also mean the role's
  `job_keywords` missed real ads (e.g. "English Teacher" matches no role).
* **Demand is volume only** — no salary, competition, posting quality or seasonality. The latest window
  replaces the previous one (no history in the DB).
* **Greedy set cover** is not optimal (cost/time); fine at this catalogue size, deterministic, explainable.
* **Budget** is compared with the total path cost, not spread over 6 months; course costs are single
  numbers (exam-only fees, EMIs, and "free to learn, pay for certificate" are only described in `costNote`).
* **Sequential weeks.** Parallel study is not modelled; `weeks` rounds up per course.
* **Recognition** is a 4-level label per course, not per employer/sector.
* **Eligibility is binary** apart from the English stretch; no age limits, gender-specific schemes, physical
  requirements, or domicile rules for government jobs.
* **Implied skills** are a small fixed table; self-reported skills are trusted.
* **Hindi only** besides English; no regional languages.
* Course prerequisites that don't fit the user's constraints are left out with a note, not replaced.
* In-person courses (`mode`) are only flagged and ranked after equal online ones; there is no check that a
  training centre exists in the user's district, and no travel cost.
* Subject eligibility is only as fine as the web question (6 subjects): roles.yaml must use those values;
  the loader maps common degree names (e.g. "bca", "zoology") onto them with a warning, so "science" also
  admits a physics graduate to a role meant for life sciences.
* The trade / branch list is short (18 ITI trades, 9 diploma branches + "other"); "other" gets no boost and
  no implied skills. `preferred_trades` is a hand-made mapping; a trade is a soft boost, not a filter, so an ITI
  electrician still sees non-electrical jobs when they score well.
* The readiness target is hours, not competence; the top-up only re-teaches skills learned on the path.
* The effort model cannot fix catalogue gaps: if the only course for a skill is long and off-topic (e.g. no
  short stand-alone "workplace safety" course), it is still picked — or left uncovered if it does not fit.

## Ideas for v2

* **Learn from outcomes.** `course_progress` and `outcomes` (placeholder tables already exist) give
  completion rates per course, stop reasons (`too_hard`, `no_device`, …) and got-interview/got-job per role
  and city. Use them to (a) penalise courses people drop, (b) re-weight roles by observed placement rate,
  (c) fit the score weights (e.g. logistic regression / learning-to-rank on "got job"), with a minimum sample
  size and the rule-based score as the prior.
* Salary and growth from postings (`typical_salary_inr_month` today is static).
* Demand trends (keep history per window; prefer rising roles), and commute-aware areas instead of
  city/state/India.
* Optimal path search (ILP / small DP) minimising weeks subject to budget and coverage; parallel tracks.
* Per-course "free to learn, paid certificate" modelling so budget-0 users can still see the certificate
  option.
* A/B-testable config via `COURSEDIGI_RECS_CONFIG` + outcome tracking.
