# Deviations from the "Lumora" template

The visual language (tokens, pills, eyebrow, rows, rounded cards, stats panel, footer watermark, the
four-pill band, header + full-screen menu) comes from Lumora. These are the places we changed it, and why.

## Theme v5 — calmer pages, glass cards, the lit road (owner's choice; supersedes v4 where they differ)

- **Roadmap: courses first.** Hero (title, one-line summary, total cost) → "Your path". Phones (<48rem): a tab bar
  (`role=tablist`, ←/→/Home/End, automatic activation) with Path · Jobs · My answers. Wider: the path is the main
  column, jobs a slim side column, answers folded under "Edit my answers". Suggested jobs are radio chips (all
  shown; the chosen one is light with a tick and follows a tap at once); only the chosen job shows its reason and
  the ONE job box: count headline (the number appears once, drawn large inside the translated sentence), any
  listings, one line of search links ("Search: NCS ↗ · Indeed ↗ …", dots are CSS and a dot that would start a
  wrapped line is clipped), "More on the Jobs page". One compact safety note per page. The skills gap is a
  disclosure under the path. Phone page height 5914 → ~1770px (en), 5324 → ~1555px (hi).
- **The lit road.** Steps hang off a road (blue edges, cyan edge, marigold dashes) with a small arch "gate" per step.
  Progress saved on this phone lights it: a finished step's gate is marigold with a tick and its stretch of road
  is solid marigold, a started step lights half its stretch; the next step's gate has a soft pulse (transform/opacity,
  none under reduced motion). Status is also text ("Finished" / "In progress" tags), not colour alone.
- **One main call to action per page.** The "Not sure where to start?" panel is gone; Fields, Courses and Jobs carry
  one primary pill in the hero. The big footer (CTA headline, columns, watermark) is only on the landing; other pages
  get a slim link row.
- **Calmer cards.** Course cards: at most three chips (price · duration · language), the device as a small icon with
  a spoken label, certificate / skills / how the cost is worked out under one "More details" disclosure that shares
  a row with "Open course ↗" (the spoken name still says whose site and that it leaves CourseDigi). Job cards: title,
  employer · area, salary chip, when · source, "View post ↗". Section eyebrows on the landing were removed (heroes
  and the start steps keep theirs). Card borders, the safety/notes side bars are gone; spacing tokens `--s1…--s6`
  (8/12/16/24/40/64px).
- **Glass cards.** `rgba(250,252,255,.94)` + `backdrop-filter: blur(12px) saturate(1.2)` (solid `#eceff5` without
  support), a 1px blue→cyan edge (masked `::before`), blue-tinted shadow; list cards lift 2px with a cyan glow on
  hover (fine pointers) or focus-within. Worst case (glass over `#070b1a`, = `#ebeef1`): ink 16.1:1, muted 6.7:1,
  links 5.7:1, danger 5.6:1. Frame check (375px, DPR 2, 4× CPU throttle, scroll down/up): roadmap and a course list
  hold 16.7ms mean / p95 16.7ms, so lists keep the blur.
- **Night details.** Faint static star tile over every page (`.main::after`) and a horizon glow at the page foot
  (body); heroes, the landing hero, the header and footer have a glowing curved edge. `components/NightArt.tsx`:
  shared skyline + one motif per field group (pole, sewing machine, computer, first aid, blackboard, shop; moon for
  empty states, signpost for 404), each well under 1.5KB. Route changes cross-fade (View Transitions when the
  browser has them, else a 0.22s fade-in; neither under reduced motion; query-only changes such as filters never
  animate). Lists load with shimmer skeletons (label read once via `role=status`).

## Theme v4 — "Dark with light cards" + night-city journey (owner's choice; supersedes v3 where they differ)

- **Dark everywhere.** Every page is midnight/navy: `--bg` `#0b1026` with a still grain (`--grain-s`, ≤10% white
  per speck) and soft blue/cyan glows down `main` (a 90rem tile); landing bands alternate `#0b1026` / `#0e1533`
  (`.zone`, `.zone--alt`) with their own glow; header, heroes, menu, stats panel and footer stay `#070b1a`.
  No large white page areas remain.
- **Light cards.** Content that is read at length stays light: cards, course/job cards, roadmap steps, how-it-works
  cards, notes, banners, the safety note, job counts, the job filters, and the forms (onboarding question, year of
  birth, outcome are `.panel`s). Controls (`.choice`, `.role-card`, `.toggle`, `.input`) are white wherever they sit.
  Cards float on the dark with a blue-tinted shadow and a faint blue edge (`--shadow`).
- **One token system, contextual.** `:root` is the dark context (text `#e6ecff`, muted `#b4c0e6`, links `#8fb4ff`,
  translucent surfaces, cyan focus with a midnight gap, errors `#ffa198`). The light classes above re-token to the
  light context (ink `#0b1220`, muted `#465170`, links `#1d4ed8`, `#eef3ff` surfaces, deep-blue focus with a white
  gap). Controls take the light text tokens but keep the focus colour of where they sit, because their ring is
  drawn outside them. `.dark` re-tokens back to dark (the CTA card, stats panel). A course/job card's own
  focus ring (the stretched link) is cyan, since it is drawn on the dark band (deep blue inside roadmap job blocks).
- **Contrast** (WCAG AA, computed; worst case = brightest glow + a 10% white grain speck under the text):
  `#e6ecff` ≥9.7:1, muted `#b4c0e6` ≥6.3:1 (10.8:1 on `#070b1a`), links `#8fb4ff` ≥5.5:1, errors `#ffa198` ≥5.9:1,
  cyan focus ≥6.3:1. Light cards: ink ≥15.7:1, muted ≥6.6:1, links ≥5.6:1, `#b3261e` ≥5.5:1, chips 5.8–8.7:1.
  Scene captions sit on a 90%-midnight strip: white ≥15.5:1, inactive muted ≥8.6:1 even with a white card behind.
- **Journey band replaced** by the night-city scene (`components/CityScene.tsx`, CSS "City scene"): a pinned
  (250vh desktop / 200vh phones) 2.5D drive. Night sky (stars, crescent moon, horizon glow), two parallax skyline
  layers generated from a seeded PRNG (inline SVG: a dome with minarets, a water tank, windows in three groups that
  flicker on as you go), an elevated metro with a moving train, near buildings flanking the road, and real CSS 3D:
  `perspective` = one stage height, objects placed with `translate3d(x, ground, −depth)`. The road is a static SVG
  drawn with the same projection so the gates, lamps, marigold dashes and signposts always sit on it. Three moments:
  (1) Questions gate — three light question cards float up and tick one by one, then drift away before you drive
  through; (2) Roadmap gate — four course cards (Free · Hindi · N weeks) turn from edge-on to face the road like
  signposts, a cyan→marigold progress bar fills; (3) the road ends at a lit office — its shop window turns marigold,
  "Hired! / नौकरी मिली!" pops with a spark burst. Fine pointers get a slight camera parallax (layers by depth, the
  road skews about the horizon); touch gets none.
  - *Why dashes stand upright:* flat (`rotateX(90deg)`) dashes crossed other 3D planes and made Chrome drop paint
    of nearby layers; upright dashes squashed with `scaleY` to their foreshortened length look the same.
  - *Performance:* one rAF loop, only while the section is on screen and only while the camera/pointer is still
    easing; geometry measured on resize; transform/opacity (plus a few scrubbed custom properties) written only
    when changed; `will-change` only while live; train/star/window flicker animations paused off screen.
    375px, DPR 2, 4× CPU throttle, touch-scroll gestures through the scene and back: mean frame 16.7ms, p95 16.7ms.
  - *Accessibility:* the picture is `aria-hidden`; a visually hidden sentence tells the story and the three
    captions are real text (all three always in the DOM; the current one is highlighted — on phones only the
    current one is shown in a single slot). Hindi text is never split.
  - *Reduced motion / no IntersectionObserver:* no pinning; one still picture looking down the road through both
    gates to the office (the office is drawn nearer than its true depth so the "Hired" moment reads), every moment
    finished, and the three captions listed under the picture.
- `lib/scrub.ts` now caches `scrollHeight` (reading it every frame forced a style/layout flush).

## Theme v3 — "Midnight & marigold" (owner's choice; supersedes the light scheme below)

The owner picked a mix of "midnight + electric blue" and "indigo night + marigold". Where the numbered items
below talk about the light-only scheme, orange accent, `LineReveal` or the light footer, this section wins.

- **Tokens** (`styles/global.css :root`): midnight `#070b1a` / `#0b1026` for the header, heroes, stats panel,
  menu and footer; ice-white content (`#f5f8ff` page, `#ffffff` cards, `#eef3ff` surfaces); text `#0b1220`;
  electric blue `#2f6bff` → cyan `#22d3ee` for glows, structure, the path line and progress bars; `#1d4ed8`
  for links and the focus ring on light (6.7:1 on white). **One warm spark:** marigold `#ffb020` — primary
  pills (always dark text, 10.2:1), the brand spark, the Job finale and its sparks, step-art sparkles, the
  safety note's edge. Every orange/brown/warm-grey value was replaced (screens, components, StepArt, band,
  favicon, `theme-color`). A `.dark` class re-tokens components for dark bands (text `#e6ecff`, muted
  `#b4c0e6`, or `#d6def7` over the moving aurora; links `#9cc0ff`; focus = cyan ring with a 2px midnight gap).
- **The signature, on every page:** the header is a midnight band with a faint aurora corner and rounded
  bottom; pages with a `PageHero` (Landing, Roadmap, Progress, Outcome, Settings, Fields, Courses, Jobs) join it
  into one taller rounded band (`html[data-hero]`), with the same cyan-dot eyebrow, word-by-word h1 and lead.
  Same pills (marigold primary with a midnight arrow badge), same card radius and blue-tinted shadow, the
  midnight footer with the giant gradient "CourseDigi" watermark.
- **(a) Aurora hero** (`components/Aurora.tsx`): 2–3 layers of radial gradients drifting 26–33s (transform
  only), a glow that follows the pointer or a finger (pointermove/pointerdown, eased in rAF, only while
  moving), a top mask so the hero joins the header without a seam. Lighter version (`kind="band"`) on page
  heroes, footer and menu (menu: no follow). Paused off screen via IntersectionObserver `[data-live]`.
- **(b) Scroll-scrubbed reveals** (`lib/scrub.ts`, one engine for the whole app, started in `App`): items with
  `data-rv` (and, automatically, `.card`, `.step__card`, `.summary`, `.state` inside `main`) slide/fade in as
  they rise from the bottom edge and reverse when scrolled back; `data-rv="words"` + `<WordReveal>` unmasks
  headings **whole word by whole word** (Devanagari is never split into letters); side-by-side items get a
  stagger; `data-px` layers (aurora mesh, both watermarks) drift slightly with scroll. Positions are measured
  once (offsetTop chain) and on resize/content change; each frame only reads `scrollY` and writes one custom
  property when it changed; the loop stops when nothing moves. Items already on screen play in on load.
  Keyboard focus inside an item shows it at once. Counters still count up once (`CountUp`). `useReveal` is kept
  for the step-art entrances and the counters; `LineReveal` was replaced by `WordReveal`.
- **(c) Grain + light rays** on every dark band: an inline-SVG `feTurbulence` tile jittered in 8 steps/s and
  a faint `repeating-conic-gradient` fan swaying ±7° over 38s — both CSS only, a still picture under
  reduced motion.
- **Journey band** *(removed in v4, replaced by the night-city scene)*: Questions (white/blue-tint), Roadmap liquid in electric blue
  (`#2b5ff0 → #1a3fc4`, white text ≥5.3:1), midnight arrow with a cyan charge glow and speed lines, Job
  flipping to a marigold face (ink text ≥8.7:1) with marigold/cyan/blue sparks; comet and path in blue/cyan.
- **Contrast** (WCAG AA, computed): body text 17.6:1 on page; muted `#465170` ≥7.0:1 on page/white/surface;
  links `#1d4ed8` ≥5.6:1 on every light surface incl. `#e3ebff`; chips (free 5.8, blue 8.7, warn/salary 8.0);
  control borders `#6f7b99` ≥3.9:1. On the *moving* dark bands the worst case was **measured**: text hidden,
  every animation scrubbed to several times, the pointer glow parked on the text, brightest background pixel
  (99.5th percentile) behind each text box → lowest ratio 5.2:1 (hero eyebrow), leads ≥7.9:1, titles ≥8.3:1.
- **Weight:** no new dependencies, no images (the grain and waves are inline data-URI SVG), no WebGL/canvas.

## Fields, courses and jobs pages (v3)

- `#/fields`, `#/fields/:fieldId`, `#/jobs` are lazy chunks; the landing "Fields" rows are now whole-row links
  (six featured rows mapped to real field ids; in hybrid mode `GET /fields` adds course counts and any row
  whose id the back end doesn't know links to `#/fields`). Course cards link out exactly like roadmap steps.
- **Jobs (owner/legal decision): we don't republish job-board ads.** We show the *count* of posts found in the
  last 30 days ("a sample from public job sites — not every job"), searches on job sites, and in full only
  official/employer listings (usually none) with their source labelled. When there are no listings the page
  explains why and points to the search buttons, so the empty state is intentional, not broken.
- The safety warning is visible wherever job data appears (roadmap blocks, Jobs page), in both languages.
- The roadmap roles column is no longer `position: sticky` (its job blocks can make it taller than the screen).

## Required by the product rules

1. **Light scheme everywhere.** *(Superseded by Theme v3: midnight bands + ice-white content.)* Lumora's black surfaces (loader, nav overlay, portfolio cards, stats
   panel, footer) are light: white or `#f1f0ee` with dark text and, for cards, a 1px `#e6e5e2` border.
   The only dark element is the primary pill button, so "tap here" stays the one strong cue on a screen.
   *Why:* the user asked for a light colour scheme; bright screens are also easier to read outdoors on
   dim phone displays.
2. **No vw-based root font-size / adaptive grid.** `html { font-size: 100% }` and everything in `rem`.
   *Why:* a vw root size overrides the phone's font-size setting (WCAG 1.4.4 Resize Text). The layout
   was checked at 200% text size at 375px with no sideways scrolling. (The only `vw` left is the size of
   the two decorative, `aria-hidden` "CourseDigi" watermarks, clamped 3.5–13rem.)
3. **No Lenis smooth scroll, no page loader, no canvas liquid-reveal hero, no remote hero images.**
   The hero's "liquid" look is four layered CSS radial gradients (greys `#ecebe9`/`#d9d8d5`/`#c9c9c9` and a
   faint accent glow) on one pseudo-element that drifts slowly (transform only, 26s). All motion, including
   the landing reveals below, is switched off under `prefers-reduced-motion`.
   *Why:* weight and CPU on low-end Android phones and slow data; a loader delays the first useful paint.
4. **Fonts:** one stack `'Onest','Noto Sans Devanagari',system-ui,sans-serif`; headings line-height
   1.25–1.3 (template .98 clips Devanagari matras), body 1.6. Negative letter-spacing (−0.02em) only on
   `:lang(en)` headings, because tightening Devanagari joins letters awkwardly.
5. **Contrast.** Template greys (`#8d8d8d`, `rgba(17,17,17,.45)`) fail AA, so muted text is `#5c5b58`
   (≥4.5:1 on white and on `#f1f0ee`). Accent used as text or focus ring is `#97501f` (6.4:1).
   Form controls use a `#8a8986` border (≥3:1 non-text contrast) instead of the `#e6e5e2` hairline.
6. **Sizes.** Nothing meaningful below 16px (template uses 12–14px labels). Every button, link-as-button,
   radio/checkbox row (the whole row is the `<label>`), menu row and city option is at least 48px tall.
7. **"Free" badge is green** *(still true; paid prices now use the blue tint, not orange)* (`#1d6b3f` on `#e5f1e9`), not accent orange, so free is unmistakable and
   never reads like a warning. Paid prices use the accent tint.
8. **Mobile first at 360–390px**, then centred content with a reading max-width (40rem for forms/text)
   and grids at 40rem/48rem/64rem (roadmap becomes two columns on desktop).

## Other deviations

9. **Four-pill band** *(v3 colours: see Theme v3)* ("सवाल / रास्ता / → / नौकरी", "Questions / Roadmap / → / Job", the template's
   "We / Build / → / Better"): the gradient pill uses `#b15f2c → #8a4719` because white text on the
   template's `#cf8047` is only ~3:1 (4.6:1 at the lightest end here, and it is large text). The dark tile
   holds only the arrow, so it cannot be mistaken for a button. The band is `aria-hidden` with a
   visually hidden sentence saying the same thing. On phones it stacks and the arrow points down.
10. **Header controls** are bordered light buttons with visible text ("English"/"हिन्दी", "मेन्यू"/"Menu")
    rather than icon-only, for first-time web users. The language button is labelled in the *target*
    language and carries `lang` for correct pronunciation.
11. **Menu overlay** is a real modal dialog (focus moved in, Tab trapped, Esc closes, focus returned) with
    the language switch repeated inside; no staggered text animation.
12. **Services-style rows** keep the hover fill, but also work without hover (touch) and show an arrow.
13. **Portfolio cards** became the role cards and course cards: each role card is a radio `<label>` so the
    whole card is one big target; the selected card gets a 2px dark border (not colour alone).
14. **Checked choice rows** show a 2px dark border plus the native radio/checkbox (tinted with
    `accent-color`), so the state is not shown by colour alone.
15. **Stats panel** ("By the numbers") shows catalogue facts, not vanity numbers: 421 courses, 308 of them
    free, 75 entry-level roles, 24 fields (from `shared/curated/courses*.yaml` and
    `shared/taxonomy/roles.yaml`; hardcoded in `Landing.tsx` with a comment, since `shared/` is outside the
    web bundle). The count-up writes into an `aria-hidden` copy; screen readers get the final value.
16. **Footer** *(v3: midnight with aurora; watermark in a faint blue→cyan gradient)* is full-bleed with rounded top corners on `--surface`; its watermark uses `--surface-2`
    (decorative, `aria-hidden`). It carries a call to action (hidden on `#/start`, where it would point
    at the same page).
17. **Light pills on light panels** get a white fill and a visible border, otherwise they vanish.
18. **Plain-language copy** replaces the template's marketing tone; terms like guest mode are
    explained where they appear.

## Landing page: template elements reproduced (v2)

| Template element | How it is done here |
|---|---|
| Full-bleed hero, rounded bottom corners, liquid background | CSS gradients + one drifting pseudo-element (see 3). Fills the viewport height from 64rem; natural height on phones |
| Eyebrow, big headline revealed line by line | `LineReveal`: each line in an `overflow:hidden` mask, inner span slides up (900ms, `cubic-bezier(.215,.61,.355,1)`, 120ms stagger). The mask has 0.15em/0.2em padding inside the clip so matras and descenders are never cut; line-height 1.25, not .98 |
| Rating row | "300+ free courses · 200+ in Hindi" (308 and 201 in the catalogue) with three accent sparks |
| CTA row | Dark pill + arrow badge (Get started / Continue + Start over, as before) and an outline "How it works" button that scrolls to the section (instant under reduced motion) and moves focus to its heading |
| Carousel card | `HeroCard` (≥64rem only): translucent card, dark spark tile, 3 items, dots, prev/next. Manual only (no auto-rotate), `aria-live="polite"`, labelled 48px buttons, no focus trap. Hidden on phones, where the same facts appear further down |
| Giant watermark | "CourseDigi" in `rgba(255,255,255,.55)` behind the hero content, `aria-hidden`, clamped so it never causes sideways scrolling |
| Hero status bar | Cities / languages / "scroll down". It is decorative and repeats facts found elsewhere, so it is `aria-hidden` and the only text below 1rem (0.875rem) |
| "We / Build / → / Better" band | See 9. Staggered reveal; hover scale 1.03 only on `(hover:hover) and (pointer:fine)` |
| Portfolio cards | "How it works": 4 light cards (2rem radius, `#f1f0ee`), step number + round arrow badge that turns 45° on hover, faint spark watermark, title/description/tag chips; lift `translateY(-8px) scale(1.012)` on pointer devices |
| Services list | "Fields": 6 rows (01–06) from the 24 fields in `roles.yaml`, big title, description (hidden below 48rem), dark round badge that nudges right; the row fills with `#f1f0ee` on hover |
| By the numbers | See 15. Count-up with requestAnimationFrame, ~1.2s easeOutCubic, once |
| Footer CTA + watermark | See 16. The CTA headline uses the same line reveal |

**Motion rules.** `useReveal()` (one IntersectionObserver per section, once) adds `.is-in`; items then run a
short fade/slide-up. When IntersectionObserver is missing, or `prefers-reduced-motion: reduce` is set, the
sections start revealed and nothing animates, so content never depends on an animation finishing. Focus
inside a not-yet-revealed section reveals it, so keyboard users never land on invisible content.
**Phones:** below 40rem the headline lines flow inline (natural wrapping, staggered fade only), because a
fixed line split in large type leaves orphans at 360–390px; the masked slide-up starts at 40rem.

**Still omitted, and why.** Canvas/WebGL liquid reveal, Lenis smooth scroll, the page loader, photos in the
carousel and portfolio cards (weight, CPU and data on low-end phones; no images rule). Cards and field rows
are not links (there is nothing separate to open yet), so their arrow badges are decorative. The header is
not overlaid on the hero (it stays a plain bar, which keeps the menu and language switch simple and
readable on every screen). Auto-advancing carousel (WCAG 2.2.2; the owner asked for none).

## Assumptions in the product flow (not visual, recorded here for review)

- The degree-subject question is asked only for **Graduate** and **Postgraduate**. Engineering already
  implies the subject; Class 12 / ITI / Diploma have no degree subject. "Teaching qualifications" is asked
  only when that subject is Education.
- The **trade / branch** question is asked only for **ITI** (list of ITI trades) and **Diploma** (list of
  branches), straight after the qualification. It has "Something else", no free-text box: a typed trade could
  not be matched to jobs anyway. Only a few options carry a second line (e.g. COPA spelled out); the rest are
  short enough to read at a glance.
- Minimum age 14, maximum 80 for the year of birth; under 18 = guest mode, nothing saved (year-only, see README).
- Content in mock fixtures (role names, course titles, reasons) is bilingual `{hi, en}` data rather than
  locale-file strings, because in production it comes from the back end.

## Deviations from the original product spec (owner decisions)

These change *what the product does*, not how it looks. They were decided by the owner and are recorded
here so reviewers can see what was traded away.

### A. No sign-in; accounts live only on the device (localStorage by design)

- **Original spec:** sign-up/log-in with phone or email + OTP; "store no personal data in localStorage
  beyond what is strictly needed" (the old build kept only the language choice there, with the session
  token and a guest draft in sessionStorage).
- **Now:** there is no login of any kind: no OTP, phone number, email or password, and no server
  account. "I agree — create my account" saves the learner's year of birth, answers, chosen job,
  course progress and job-search outcome in `localStorage["cd.profile.v1"]` on purpose, because that is
  the only place they can live. **No contact details are collected at all**, so what is stored cannot
  identify the person by itself.
- **Trade-offs** (all said plainly on the privacy screen and in Settings):
  - **Shared phones:** anyone using the same phone and browser can open the app and see/edit/delete the
    data. The notice suggests using your own phone. There is no PIN (a PIN on a device-only store would
    give a false sense of security: the data is readable in the browser's storage anyway).
  - **Loss:** clearing the browser's data, "clear storage" by a cleaner app, uninstalling the browser,
    or a factory reset deletes everything. Some browsers may also evict site storage under low disk space.
  - **No cross-device use or recovery:** a new phone means starting again. "Download my data" gives the
    learner a JSON copy, but there is no import yet.
  - **No outcome data for CourseDigi:** progress and job outcomes stay on the phone, so the team cannot
    learn which courses lead to jobs (the old copy "helps us learn…" was removed as no longer true).
  - **No reminders:** with no contact details nothing can be sent, so the reminders toggle was removed
    (not hidden) from Settings.
- **Removed with it:** the OTP/contact/birth-year/privacy sign-up chain (`screens/auth/*`), `#/signup`,
  `#/login`, `#/verify`, log out (menu, Settings), the session token (`api/token.ts`), the full-REST
  mode (`VITE_API_BASE_URL`, `api/http-api.ts`): with device-only accounts a server would have nothing to
  hold, so keeping an unused auth contract would only mislead. The mock's fake account database
  (`api/mock/db.ts`) went too; the mock is now only a recommendation engine.
- **Still sent over the network:** in hybrid mode, only the onboarding answers (+ chosen role id) go to
  `POST /roadmap/preview`, with no auth header or cookies. In the default mock mode nothing is sent.

### B. No parent consent; under 18 = guest mode, nothing stored

- **Original spec:** under-18s give a parent's phone number; a verifiable-consent request is sent; the
  student is in guest mode until approval, then the draft is saved to the account.
- **Now:** the whole consent flow is removed (`src/consent/`, `#/consent`, its strings and README
  section). An under-18 sees one friendly screen ("You can still see a roadmap. Because you're under 18,
  we won't save anything — it disappears when you close this tab.") and continues as a guest. Their
  answers live in `sessionStorage` for that tab only (memory if blocked); progress and outcome are never
  stored; Progress, Outcome and Settings show a plain explainer with a way back to the roadmap.
- **Rationale (DPDP Act 2023, s. 9):** processing a child's personal data requires *verifiable* consent
  of a parent/guardian, which needs identifying the parent (the old flow asked for the parent's phone
  number — itself more personal data). By not retaining anything about under-18s beyond the open tab
  (and never sending anything but anonymous answers for a recommendation), the app avoids holding
  children's personal data at all, so there is nothing to consent to and no parent data to collect. This
  is a product/legal judgement by the owner, not legal advice; it should be re-checked if the app ever
  starts storing data for minors or if the DPDP Rules' treatment of such transient processing changes.
- **Trade-off:** a 16-year-old cannot track progress. Age is by year of birth only, and self-declared
  (as before): someone can type an older year. The notice screens make the consequences clear either way.

### C. English is the default language (Hindi one tap away)

- **Original spec:** Hindi first; Hindi bundled and shown on first visit, English lazy-loaded.
- **Now (owner decision):** with no saved choice the app opens in **English**; a saved choice
  (`localStorage["cd.lang"]`) is still respected, so someone who switched to Hindi stays in Hindi.
  `en.json` is bundled and `hi.json` is the lazy chunk; `<html lang="en">`, an English `<title>`, and the
  description and `<noscript>` text English first (Hindi second). The header switch still offers "हिन्दी"
  (labelled in the target language). `check:i18n` now uses `en.json` as the reference.
- **Trade-off:** a Hindi reader's first visit is in English until they tap "हिन्दी" (one visible button in
  the header). Returning Hindi users download one extra small chunk (~10 KB gzip) before the first render;
  if it fails (offline) the app starts in English.
