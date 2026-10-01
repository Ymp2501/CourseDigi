# CourseDigi — web front end (v1)

A small React + TypeScript app (Vite) that builds a personalised course roadmap toward entry-level jobs.
English by default, Hindi one tap away (the choice is remembered). Built for low-end Android phones on patchy mobile data.

- No router, i18n, UI or animation libraries: only `react` and `react-dom` at runtime.
- **No sign-in.** No OTP, phone number, email or password. "Create my account" saves the learner's data
  **on this phone, in this browser only** (localStorage). There is no server copy and no way to recover it
  on another device; the app says so plainly. Under-18s use **guest mode**: nothing is saved beyond the tab.
- Recommendations come from an in-browser mock engine by default, or from the recommendation back end
  (`backend/`) in hybrid mode (see "Hybrid mode"). Either way, the learner's data stays on the device.

## Setup and running

```bash
cd web
npm install
npm run dev          # http://localhost:5173 (mock recommendations, no server needed)
npm run build        # type-check (tsc) + production build into dist/
npm run preview      # serve dist/ at http://localhost:4173
npm run typecheck    # tsc only
npm run check:i18n   # same keys + placeholders in hi/en, every code key exists, no unused keys
```

`dist/` is plain static files (relative `base: './'`, hash routes like `#/roadmap`), so it works from any
static host or sub-folder with no server config.

## Folder layout

```
web/
  index.html                 fonts (Onest + Noto Sans Devanagari), <html lang="en">
  scripts/check-i18n.mjs     locale key / placeholder / usage check (exits 1 on problems)
  src/
    main.tsx                 bootstraps i18n, session, flash providers
    App.tsx                  route table (every screen but Landing is lazy-loaded), shell, banners
    api/
      index.ts               THE API module: typed functions all screens call (local data + recommendations)
      local-store.ts         the learner's data on this device: versioned localStorage / sessionStorage
      types.ts               all data types + ApiError
      http.ts                fetch client for the recommendation back end (timeout, JSON errors, no auth)
      hybrid-api.ts          recommendations from backend/ (VITE_RECS_API_BASE_URL)
      mock/                  in-browser stand-in recommendation engine: latency, debug flags, fixtures/
    config/
      questions.ts           onboarding questions as data (order, conditions, options)
      skills.config.json     onboarding skills checklist (served via api.getSkillsConfig)
    i18n/                    tiny i18n provider + locales/en.json (default, bundled), hi.json (lazy)
    store/                   session (the profile on this device as React state) + flash messages
    lib/                     hash router, useAsync, useOnline, validation, storage helpers, age
    components/              Header, Menu, Footer, StateView, ProfileGate, ErrorBoundary, Form, CityPicker, …
    screens/                 Landing, Entry, EducationLater, start/* (BirthYear, Privacy, GuestNotice,
                             StartOver), Onboarding, Roadmap, Progress, Outcome, Settings, NotFound
    styles/global.css        the whole design system (tokens on :root)
```

## Screens and routes

| Route | Screen |
|---|---|
| `#/` | Landing. No profile: "Get started". Profile on this device (or guest in this tab): "Continue to my roadmap" + "Start over" |
| `#/start` | "Looking for a job in the next 12 months?" (No → education screen) |
| `#/education` | Education guidance "coming later" + useful links (no profile) |
| `#/birth-year` | Year of birth (step 1 of 2), then `#/privacy` |
| `#/privacy` | Plain-language notice + one "I agree — create my account" (read-only when opened from the menu/footer) |
| `#/guest` | Old link: redirects to `#/privacy` (or the roadmap for an open guest tab) |
| `#/start-over` | Confirmation: erases everything on this device, then back to `#/start` |
| `#/onboarding/:question` | One question per screen; `?return=roadmap|settings` edits one answer |
| `#/roadmap` | Target roles, skill gap, ordered course path, answer summary |
| `#/progress` | Per-course status, weekly check-in, stop reasons, certificate link (adults; guests see an explainer) |
| `#/outcome` | Interview / job / role / optional salary (adults; guests see an explainer) |
| `#/settings` | "Your data on this phone": every stored value, edit answers, download JSON, delete (adults) |
| `#/fields` | Every field of work with course / free / job counts; each row opens its course list (no profile needed) |
| `#/fields/:fieldId` | "Courses for <field>": filters Free / Hindi / Works on a phone (kept in the URL: `?free=1&hi=1&phone=1`), course cards linking out, "Show more", roadmap call to action. Unknown id → not-found state |
| `#/jobs` | Job posts in the last 30 days: city / field / job pickers (`?city=&field=&role=`), the count, "Search on <site>" links, official/employer listings when there are any, safety warning |

Screens that need a profile are wrapped in `ProfileGate`: with no profile you get "Let's start first" +
"Get started"; `adultOnly` screens show guests a plain explainer with a link back to the roadmap.
The menu shows Roadmap / Progress / My data for adults, Roadmap / Start over for guests, and Home /
Get started otherwise — plus "Courses by field" and "Recent job posts" for everyone (also inline in the header
from 48rem, and in the footer). There is no log out (there is nothing to log out of).

**Jobs, honestly.** We don't republish job-board ads. The roadmap (under each suggested job) and `#/jobs` show
how many posts were found in the learner's city in the last 30 days ("a sample from public job sites — not
every job"), ready-made searches on National Career Service / Indeed / Naukri / Google, and in full only
listings from official or employer sources. The safety warning ("We don't check these employers. Never pay
money to get a job. Never share OTPs or bank details.") is always visible next to them; every outside link
opens in a new tab with `rel="noopener noreferrer"`, `referrerpolicy="no-referrer"` and says it leaves CourseDigi.
No phone numbers or emails are ever shown.

## Language strings

All UI text lives in `src/i18n/locales/en.json` and `hi.json` (nested objects, dotted keys in code).
`en.json` is the reference file for `check:i18n` (every other locale must have exactly its keys).

**Add a string**
1. Add the key to **both** files, e.g. `"roadmap": { "hello": "नमस्ते {name}" }` / `"Hello {name}"`.
2. Use it: `const { t } = useI18n(); t('roadmap.hello', { name })`.
3. Run `npm run check:i18n` — it fails if keys or `{placeholders}` differ between languages, if a
   literal key used in code is missing, or if a key is never used. A key counts as used when it appears
   as a string literal anywhere in `src/`, or starts with the static prefix of a template literal
   (`` t(`q.${id}.opt.${o}`) `` covers every `q.*` key), so dynamic keys never cause false alarms.

Missing keys fall back to the other language, then to the key itself (with a console warning in dev).
Content that comes from data (role names, course titles, reasons) is **not** in the locale files: it
arrives from the API as `{ hi, en }` objects and is shown with `pick(value)`.

**Add a language** (e.g. Marathi `mr`)
1. Copy `en.json` to `mr.json` and translate.
2. In `src/i18n/index.tsx`: add `'mr'` to `LANGS` and a loader `mr: () => import('./locales/mr.json')`.
3. Widen `Lang` in `src/api/types.ts` and add `mr` to every `Bilingual` in the data (or let `pick`
   fall back), and turn `LangSwitch` into a small list.

English is bundled (it is the default when nothing is saved); Hindi and any other language is a
separate chunk (~10 KB gzip for Hindi) loaded on first switch, or before the first render when a saved
choice says Hindi. If that chunk can't load (offline), the app starts in English. The Devanagari font
needs no extra step: Google Fonts serves it by `unicode-range`, so the phone downloads it only when
Hindi text is on screen. The choice is remembered in `localStorage["cd.lang"]` (for everyone, profile or not).

## Where the learner's data lives (device-only accounts)

All reads and writes of the learner's own data go through `src/api/local-store.ts` (re-exported by
`src/api/index.ts`; screens never touch storage directly).

| Who | Where | Lifetime |
|---|---|---|
| Adult (18+) who pressed "I agree — create my account" | `localStorage["cd.profile.v1"]` | until Settings → Delete, "Start over", or the browser's data is cleared |
| Guest (only when the browser won't save) | `sessionStorage["cd.guest.v1"]` (memory if sessionStorage is blocked) | until the tab is closed (memory: until reload) |
| Everyone | `localStorage["cd.lang"]` (language choice) | kept even after Delete (not personal) |
| Mock only | `sessionStorage["cd.mockError"]` (debug flag) | the tab |

The stored document is `{ profile, progress }` (types `Profile`, `ProgressData` in `types.ts`):

```jsonc
{
  "profile": {
    "schemaVersion": 1, "isGuest": false, "yearOfBirth": 2001, "createdAt": "2026-09-24T10:00:00.000Z",
    "answers": { "qualification": "graduate", "subject": "commerce", "cityId": "jaipur", ... },
    "selectedRoleId": "accounts_assistant"
  },
  "progress": {
    "courses": [{ "courseId": "tally_basics", "status": "in_progress", "lastCheckinAt": "..." }],
    "outcome": { "gotInterview": true, "gotJob": false, "submittedAt": "..." }
  }
}
```

No name, phone number, email or other contact detail exists anywhere in the app. Guests never have
`progress` stored; the progress/outcome functions refuse to save for them.

- **Schema changes:** bump `SCHEMA_VERSION` in `local-store.ts` and add a step to `MIGRATIONS`
  (`{ [fromVersion]: doc => upgradedDoc }`). Unreadable documents, or ones from a newer app version,
  are ignored (treated as "no profile"); they are overwritten only if the learner creates a new one.
- **Storage blocked or full:** every access is in try/catch. If the browser refuses to save when the
  learner agrees to the notice, the privacy screen shows "Your browser isn't letting us save" with
  "Try again" and "Continue as guest". A failed later save shows the `errors.storage` message inline.
  If localStorage can't even be read at start-up, the landing page says saving is blocked.
- **Download my data** (Settings) saves the stored document as `coursedigi-my-data-YYYY-MM-DD.json`
  (built in the browser, works offline). There is no import yet.
- **Delete** (Settings, with a confirmation tick box) and **Start over** remove `cd.profile.v1` and
  `cd.guest.v1`. Keys left by the old sign-in version (`cd.session`, `cd.draft`, `cd.mockdb` in
  sessionStorage) are removed on start-up.
- Two tabs open at once each keep their own copy in memory; the last save wins.

## Hybrid mode: real recommendations from `backend/`

With no configuration, recommendations come from the stand-in engine in `src/api/mock/engine.ts`
(fixture data, fake 300–700 ms latency, nothing sent anywhere). To use the real recommendation back end:

```bash
# terminal 1 (see backend/README.md for MySQL + data loading)
cd backend && .venv/bin/coursedigi-backend serve          # http://127.0.0.1:8000
# terminal 2
cd web && VITE_RECS_API_BASE_URL=http://127.0.0.1:8000 npm run dev
```

(or put `VITE_RECS_API_BASE_URL=...` in `web/.env.local`; see `.env.example`). `src/api/hybrid-api.ts` then calls:

| Function | Method & path | Sent → Response |
|---|---|---|
| getSkillsConfig | `GET /config/skills` | → `SkillsConfig` |
| searchCities | `GET /cities?q=` | → `City[]` (match Hindi, English and old names) |
| getCity | `GET /cities/:id` | → `City` (404 → `null`) |
| listRoles | `GET /roles` | → `RoleSummary[]` |
| getRoadmap | `POST /roadmap/preview` | `{answers, roleId?}` → `Roadmap` |
| getCourseTitles | `GET /courses?ids=a,b` | → `[{id, title}]` (Settings only; on failure the ids are shown) |
| getFields | `GET /fields` | → `FieldSummary[]` (also fetched on the landing page in hybrid mode for course counts) |
| getFieldCourses | `GET /fields/:id/courses?free=true&lang=hi&device=phone&limit=20&offset=0` | → `{field, total, courses}` (404 → not_found) |
| getJobs | `GET /jobs?city=&role=&field=&limit=50&offset=0` | → `{total, windowDays, asOf, jobs, searchLinks}` |
| getJobCities | `GET /jobs/cities` | → `[{cityId, name, count}]` |

**What is sent:** only `answers` (passed through `sanitizeAnswers`, so only the onboarding question
fields) and the chosen role id. The browse pages send only their filters in the query string (a city id, a
field or role id, free/lang/device). Never the year of birth, progress, outcome, a device id or any contact
detail. Requests have no `Authorization` header and use `credentials: 'omit'` (no cookies). Errors must be
JSON `{ "code": ApiErrorCode, "message"?: string }`, otherwise the HTTP status is mapped (404 → not_found,
400/422 → validation, else server). Requests time out after 15 s. The back end must allow the web origin
in `CORS_ORIGINS` (default: `localhost`/`127.0.0.1` on ports 5173 and 4173).

Skill, city and role ids all come from the back end: answers saved earlier with old mock ids are handled
gracefully (unknown skill ids are ignored; an unknown city gives the normal "check your answers" error,
and the city question shows empty so it can be picked again).

The privacy notice adapts: in mock mode it says nothing is sent; in hybrid mode it says only the answers
are sent, to work out recommendations.

The old full-REST mode (`VITE_API_BASE_URL`, `http-api.ts`, bearer tokens, `/auth/*`, `/me/*`,
`/progress/*`, `/consent`) was removed with sign-in: with device-only accounts there is nothing for such
a server to hold. See DEVIATIONS.md.

## Editing the skills checklist

Edit `src/config/skills.config.json`: add, remove or reorder `{ id, label: {hi, en}, hint?: {hi, en} }`
and bump `version`. Each `id` must exist in the skill catalogue (`src/api/mock/fixtures/skills.json` for
the mock; the back end's catalogue otherwise). With a real API the list comes from `GET /config/skills`.

Onboarding questions themselves (order, show-if conditions, options) are in `src/config/questions.ts`;
their text is under `q.<id>` in the locale files. A question can take its options from earlier answers
(`optionsFor`), word its title per case (`variant` → `q.<id>.title_<variant>` / `help_<variant>`) and give only
some options a second line (`hints` → `q.<id>.desc.<option>`). Example: `trade` (ITI trade / diploma branch) is
shown only for ITI and Diploma, right after the qualification, with the ITI or the diploma list; ids are in
`shared/CONTRACT.md` §2. `sanitizeAnswers` drops it when the qualification changes to something else (or from
ITI to Diploma, since the old value is no longer an option). In hybrid / real-API mode it is sent to the back end
as part of `answers`, which uses it to rank roles (`preferred_trades` in roles.yaml); the mock engine gives roles
with a matching `preferredTrades` a small boost.

## Mock demo tips

- **Force errors** (mock recommendations only): add `?mockError=1` *before* the hash, e.g.
  `http://localhost:4173/?mockError=1#/roadmap`. Also `?mockError=offline`, `?mockError=timeout`.
  `?mockError=0` turns it off. Remembered for the tab. Saving your own data is local and unaffected.
- Real offline mode works too (DevTools → Network → Offline): banner + offline states. Progress can
  still be saved offline (it is local), but the roadmap needs the recommendation engine.
- "No jobs matched" empty state: choose qualification "Other / below Class 12".
- Under 18: enter a year of birth like the current year − 16; the privacy step asks for the parent/guardian tick. Guest mode: use a browser that blocks site storage.
- Storage blocked: open the app in a browser profile that blocks site data; the privacy screen offers
  "Continue as guest".
- Fixture courses/providers are **illustrative**: real platforms, approximate titles/hours/fees.
- Mock fields/jobs (`fixtures/fields.json`, `fixtures/jobs.json`): 9 fields, job counts for **Jaipur** and
  **Lucknow** only (other cities show the honest "no posts found" line plus search links), and three made-up
  official/employer listings that link to example.org/example.com.

## Accessibility and performance notes

- Real `button`/`input`/`label`/`select`; every question is a `fieldset` whose `legend` holds the `h1`.
- Focus moves to the new screen's `h1` on every route change; skip link; visible 3px focus ring (blue on
  light, cyan with a midnight gap on dark bands). "Show more" moves focus to the first new card.
- Status messages use `role="status"`/`role="alert"`; progress is text ("सवाल 3 / 11" — everyday Hindi instead of the more formal "प्रश्न") + an
  `aria-hidden` bar. The city picker is an ARIA 1.2 combobox.
- Rem-based sizes (works at 200% system font size with no sideways scrolling); 48px touch targets.
- Initial JS ≈ 71 KB gzip (React DOM is ~42 KB of that; Landing and the English strings are in it);
  every other screen, the mock engine and the Hindi strings are their own small chunks.
- Motion (see DEVIATIONS.md "Theme v3"): one shared scroll engine (`lib/scrub.ts`) for scrubbed reveals,
  word-by-word headings and parallax on every page; the aurora, rays and grain are CSS layers that pause off
  screen; the journey band is unchanged apart from colour. All of it is off under `prefers-reduced-motion`,
  and content never waits on it (no JS / no rAF → everything is simply shown).

## Known limitations

- Age uses year of birth only: someone who turns 18 later this year is treated as 18 (can save data).
- Device-only accounts: data is lost if the browser's data is cleared or the phone changes, anyone
  using the same browser can see it, and there is no way to move it to another device (the JSON
  download is a copy for the learner, not an import). See DEVIATIONS.md.
- Guests (browser won't save) lose their answers when the tab closes; nothing (not even progress) is saved.
- Progress is tied to course ids; if answers change and a course leaves the path, its old progress is
  still kept (and shown in Settings) but not on the Progress screen.
- No reminders: with no contact details there is nothing to send them to (the setting was removed).
- No service worker / offline caching yet; the offline banner and states explain what happened.
