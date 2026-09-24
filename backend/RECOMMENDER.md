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
      ──coursedigi-backend load demand──► MySQL role_demand / skill_demand ──► Snapshot
```

Demand is used three ways: (a) the honest `demand` sentence on each role card, (b) the demand part of the
role score, (c) extra skills added to the gap when many local postings ask for them.

## Input

The web `Answers`. Required: `qualification`, `english`, `device`, `cityId` (else error `validation`).
Defaults: `relocation=city`, `hours=5to10`, `budget=0`, `interests=[]`. Unknown skill ids are ignored
(e.g. old ids from the web mock); an unknown `cityId` is a `validation` error. Optional `roleId` selects
the role whose path is built.

**Skills held** = ticked skills ∪ skills implied by other answers (`implied_skills`, e.g. engineering or a
computer degree ⇒ `computer_basics`; commerce ⇒ `accounting_basics`; B.Ed/D.El.Ed ⇒ `teaching_kids`,
`child_development`; high English ⇒ `spoken_english`, `english_writing`; ids not in the taxonomy are
skipped) ∪ all prerequisites of those (knowing Excel implies knowing computer basics).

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

Area = the user's city; `relocation=state` ⇒ all cities of that state; `india` ⇒ all cities.
Per role: `local` = postings in the user's city, `total` = postings in the area (from `role_demand`, or the
largest `postings_total` in `skill_demand` for that city+role when `role_demand` is missing), and
`weighted = local + relocation_weight × (total − local)` (moving is costly, so other cities count half).

Demand sentence (bilingual), in order of precedence:

| Situation | Text (en) |
|---|---|
| no demand rows at all in the area | `Lucknow: no job data collected yet` + note "We don't have job-post data for Lucknow yet, so jobs are ranked on your answers only." |
| area has data, role has 0 postings | `Jaipur: no job posts found for this in the last 60 days` |
| fewer than `min_postings_for_signal` | `Jaipur: only 6 job posts in the last 60 days - not enough data to be sure` |
| widened area | `Jodhpur: 30, Rajasthan: 150 job posts in the last 60 days` + note that the numbers include the wider area |
| otherwise | `Jaipur: 120 job posts in the last 60 days` |

Days = span of the export windows in the area.

## 3. Scoring and role list

For every eligible role a full skill gap (§4) and course path (§5) are computed, then

```
score = w_demand   × demand      demand = log(1+weighted) / log(1+max weighted among eligible roles);
                                          0.5 for everyone when the area has no data
      + w_interest × interest    1 if any of the user's interests is one of the role's, 0 if not, 0.5 if no interests given
      + w_skills   × held        share of the role's required skills already held
      + w_weeks    × speed       1 − min(path weeks, weeks_horizon) / weeks_horizon
      − stretch_penalty          if fit = stretch
      − uncovered_penalty × (required skills no allowed course can teach)
      − overqualification_penalty × (user qualification rank − role minimum rank)
```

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
2. **Greedy weighted set cover**, one course per step until every gap skill is covered or nothing fits:
   * rank key: most still-missing skills covered → **relevance**: course is tagged with the role's field, then
     fewest off-topic skills (taught skills that are neither in the gap nor already held) → better recognition
     (government > industry > university > completion; unknown = completion) → Hindi when preferred →
     **online before blended before in-person** (`mode`; missing = online) → fewer hours → lower cost → id.
     (Without the relevance step an electrician was sent to a welder course for "workplace safety" and to a
     teacher-training course for "basic maths", because those were shorter.);
   * **free first**: the best free course is taken, *unless* a paid course that fits the remaining budget has
     **strictly better recognition** than the best free course covering the same skills and covers at least as
     many missing skills — then the paid course is taken and that free course becomes its `freeAlternative`;
   * a paid course is also taken when **no free course** within the constraints teaches what is left.
3. **Clean-up**: courses made redundant by later picks are dropped (budget refunded).
4. **Course prerequisites** (`prerequisites` in the course data), transitively: skipped when the user already
   holds every skill the prerequisite teaches; replaced by an ordering edge when other courses on the path
   already teach those skills; otherwise added if it fits device/language/budget, else a note says the
   prerequisite was left out.
5. **Order**: topological sort (Kahn) on course-prerequisite edges, plus soft edges from the skill
   prerequisite graph (a course teaching `excel_basic` comes before one teaching `excel_advanced`); ties by
   course level, skill depth, id. If the soft edges make a cycle only the hard edges are used.
6. **Step fields**: `weeks = max(1, ceil(totalHours / weeklyHours))` with weeklyHours from the hours answer
   (`lt5`→3, `5to10`→7, `10to20`→14, `20plus`→20); `after` = titles of prerequisite courses placed earlier;
   `totalWeeks` = Σ weeks (courses are done one after another); `totalCostInr` = Σ costs.
   For paid courses: `whyPaid` = the curated text if present, else generated
   ("Costs ₹3,000, but its government-recognised certificate is trusted more by employers than the free
   option (…)" / "No free course for X fits your device and language, so this … is the best option within
   your budget"), and `freeAlternative` + `course.freeAlternativeId` = the free rival from step 2 or, if none,
   the course's curated `free_alternative_id` when that course itself fits the user's constraints.

**Notes** (bilingual, in this order when they apply): no local data; stretch role; numbers include the wider
area; skills no course could cover (distinguishing "doesn't fit your device/language/budget" from "no course
yet"); skipped prerequisites; in-person / blended courses ("Classes for … are held at a nearby training centre -
check availability in your district." — the web `RoadmapStep` has no per-step note field, so this is a
roadmap note naming the courses); nothing left to learn ("Start applying!"); every course free; Hindi courses
preferred. With no eligible role at all: empty roadmap, `selectedRoleId: null` and a note suggesting what to
change.

## Configuration

`RecConfig` (`config.py`); override any field with `COURSEDIGI_RECS_CONFIG='{"max_roles": 6}'`.

| Knob | Default | Meaning |
|---|---|---|
| `max_roles` | 8 | roles returned |
| `demand_share_threshold` | 0.25 | share of postings that makes a skill "demanded" |
| `min_postings_for_signal` | 10 | below this, demand is "not enough data" and adds no skills |
| `relocation_weight` | 0.5 | weight of postings outside the home city |
| `w_demand`, `w_interest`, `w_skills`, `w_weeks` | 0.35, 0.25, 0.20, 0.20 | score weights |
| `stretch_penalty` | 0.15 | English one level short |
| `uncovered_penalty` | 0.05 | per required skill no allowed course teaches |
| `overqualification_penalty` | 0.10 | per qualification rank above the role minimum |
| `weeks_horizon` | 52 | paths longer than this score 0 on speed |
| `weekly_hours` | lt5 3, 5to10 7, 10to20 14, 20plus 20 | hours band → hours per week |
| `budget_cap_inr` | 0, 1000, 5000, ∞ | budget answer → cap (`null` in JSON = ∞) |
| `implied_skills` | see above | `"<answer>:<value>"` → skill ids |
| `engineering_subjects` | science, computer | subjects an engineering degree satisfies |

## Limitations (v1)

* **Hand-set weights.** Nothing is learned yet; the weights are judgement calls, tested only for sensible
  orderings on fixtures.
* **Demand quality depends on the scraper.** Role mapping is keyword-based; skill tagging is keyword-based;
  a few job boards and two cities to start. Thin data is labelled, not hidden, but rankings for cities with no
  data rely on answers alone.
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
* Subject eligibility is only as fine as the web question (6 subjects): the loader maps degree names in
  roles.yaml (e.g. "bca", "zoology") onto them, so "science" also admits a physics graduate to a role meant
  for life sciences. Subjects never make a role *preferred*, only allowed (e.g. B.Com → accounts is not
  boosted).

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
