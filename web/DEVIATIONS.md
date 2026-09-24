# Deviations from the "Lumora" template

The visual language (tokens, pills, eyebrow, rows, rounded cards, stats panel, footer watermark, the
four-pill band, header + full-screen menu) comes from Lumora. These are the places we changed it, and why.

## Required by the product rules

1. **Light scheme everywhere.** Lumora's black surfaces (loader, nav overlay, portfolio cards, stats
   panel, footer) are light: white or `#f1f0ee` with dark text and, for cards, a 1px `#e6e5e2` border.
   The only dark element is the primary pill button, so "tap here" stays the one strong cue on a screen.
   *Why:* the user asked for a light colour scheme; bright screens are also easier to read outdoors on
   dim phone displays.
2. **No vw-based root font-size / adaptive grid.** `html { font-size: 100% }` and everything in `rem`.
   *Why:* a vw root size overrides the phone's font-size setting (WCAG 1.4.4 Resize Text). The layout
   was checked at 200% text size at 375px with no sideways scrolling. (The one `vw` left is the size of
   the decorative, `aria-hidden` footer watermark.)
3. **No Lenis smooth scroll, no page loader, no canvas liquid-reveal hero, no remote hero images.**
   The hero is a CSS gradient panel; motion is limited to short colour/transform transitions and the
   spinner, all switched off under `prefers-reduced-motion`.
   *Why:* weight and CPU on low-end Android phones and slow data; a loader delays the first useful paint.
4. **Fonts:** one stack `'Onest','Noto Sans Devanagari',system-ui,sans-serif`; headings line-height
   1.25–1.3 (template .98 clips Devanagari matras), body 1.6. Negative letter-spacing (−0.02em) only on
   `:lang(en)` headings, because tightening Devanagari joins letters awkwardly.
5. **Contrast.** Template greys (`#8d8d8d`, `rgba(17,17,17,.45)`) fail AA, so muted text is `#5c5b58`
   (≥4.5:1 on white and on `#f1f0ee`). Accent used as text or focus ring is `#97501f` (6.4:1).
   Form controls use a `#8a8986` border (≥3:1 non-text contrast) instead of the `#e6e5e2` hairline.
6. **Sizes.** Nothing meaningful below 16px (template uses 12–14px labels). Every button, link-as-button,
   radio/checkbox row (the whole row is the `<label>`), menu row and city option is at least 48px tall.
7. **"Free" badge is green** (`#1d6b3f` on `#e5f1e9`), not accent orange, so free is unmistakable and
   never reads like a warning. Paid prices use the accent tint.
8. **Mobile first at 360–390px**, then centred content with a reading max-width (40rem for forms/text)
   and grids at 40rem/48rem/64rem (roadmap becomes two columns on desktop).

## Other deviations

9. **Four-pill band** ("Answer questions → Get roadmap → Learn → Get job"): the gradient pill uses a
   darkened gradient `#a85a28 → #7a4018` because white text on the template's `#cf8047` is only ~3:1.
   The template's dark pill in the band became `#e3e2df` with dark text, so no non-button looks like the
   primary button. On phones the band stacks vertically with downward arrows.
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
15. **Stats panel** content is product facts (₹0 first, 2 languages, 5 minutes), not vanity numbers.
16. **Footer watermark** uses `--surface-2` on `--surface` (purely decorative, `aria-hidden`).
17. **Light pills on light panels** get a white fill and a visible border, otherwise they vanish.
18. **Plain-language copy** replaces the template's marketing tone; terms like guest mode are
    explained where they appear.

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
