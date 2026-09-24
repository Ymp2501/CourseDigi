# CourseDigi — web front end (v1)

A small React + TypeScript app (Vite) that builds a personalised course roadmap toward entry-level jobs.
Hindi first, English second. Built for low-end Android phones on patchy mobile data.

- No router, i18n, UI or animation libraries: only `react` and `react-dom` at runtime.
- Runs fully in the browser on **mock data** until a real back end exists (see "Replacing the mocks").

## Setup and running

```bash
cd web
npm install
npm run dev          # http://localhost:5173 (mock API)
npm run build        # type-check (tsc) + production build into dist/
npm run preview      # serve dist/ at http://localhost:4173
npm run typecheck    # tsc only
npm run check:i18n   # hi.json and en.json must have identical keys and placeholders
```

`dist/` is plain static files (relative `base: './'`, hash routes like `#/roadmap`), so it works from any
static host or sub-folder with no server config.

## Folder layout

```
web/
  index.html                 fonts (Onest + Noto Sans Devanagari), <html lang="hi">
  scripts/check-i18n.mjs     locale key / placeholder / usage check (exits 1 on problems)
  src/
    main.tsx                 bootstraps i18n, session, flash providers
    App.tsx                  route table (every screen but Landing is lazy-loaded), shell, banners
    api/
      index.ts               THE API module: typed functions all screens call
      types.ts               all request/response types + ApiError
      http.ts, http-api.ts   real fetch client (timeout, JSON errors) + endpoint mapping
      token.ts               session token (sessionStorage)
      mock/                  in-browser mock: fake db, latency, debug flags, stand-in engine, fixtures/
    consent/                 parent-consent module: ConsentProvider interface + mock + http providers
    config/
      questions.ts           onboarding questions as data (order, conditions, options)
      skills.config.json     onboarding skills checklist (served via api.getSkillsConfig)
    i18n/                    tiny i18n provider + locales/hi.json, en.json
    store/                   session (who is logged in, answers, sign-up flow) + flash messages
    lib/                     hash router, useAsync, useOnline, validation, storage helpers, age
    components/              Header, Menu, Footer, StateView, ErrorBoundary, Form, CityPicker, …
    screens/                 Landing, Entry, EducationLater, auth/*, Consent, Onboarding, Roadmap,
                             Progress, Outcome, Settings, NotFound
    styles/global.css        the whole design system (tokens on :root)
```

## Screens and routes

| Route | Screen |
|---|---|
| `#/` | Landing |
| `#/start` | "Looking for a job in the next 12 months?" |
| `#/education` | Education guidance "coming later" + useful links (no account) |
| `#/signup`, `#/login` | Phone or email |
| `#/verify` | OTP (resend countdown) |
| `#/birth-year` | Year of birth |
| `#/privacy` | Plain-language privacy notice + one "I agree" (read-only when opened from the menu) |
| `#/consent` | Parent consent (only for under-18s) |
| `#/onboarding/:question` | One question per screen; `?return=roadmap|settings` edits one answer |
| `#/roadmap` | Target roles, skill gap, ordered course path, answer summary |
| `#/progress` | Per-course status, weekly check-in, stop reasons, certificate link |
| `#/outcome` | Interview / job / role / optional salary |
| `#/settings` | All stored data, edit answers, reminders, log out, delete account |

## Language strings

All UI text lives in `src/i18n/locales/hi.json` and `en.json` (nested objects, dotted keys in code).

**Add a string**
1. Add the key to **both** files, e.g. `"roadmap": { "hello": "नमस्ते {name}" }` / `"Hello {name}"`.
2. Use it: `const { t } = useI18n(); t('roadmap.hello', { name })`.
3. Run `npm run check:i18n` — it fails if keys or `{placeholders}` differ between languages, or if a
   literal key used in code is missing.

Missing keys fall back to the other language, then to the key itself (with a console warning in dev).
Content that comes from data (role names, course titles, reasons) is **not** in the locale files: it
arrives from the API as `{ hi, en }` objects and is shown with `pick(value)`.

**Add a language** (e.g. Marathi `mr`)
1. Copy `en.json` to `mr.json` and translate.
2. In `src/i18n/index.tsx`: add `'mr'` to `LANGS` and a loader `mr: () => import('./locales/mr.json')`.
3. Widen `Lang` in `src/api/types.ts` and add `mr` to every `Bilingual` in the data (or let `pick`
   fall back), and turn `LangSwitch` into a small list.

Hindi is bundled (it is the default); other languages are separate chunks loaded on first switch.
The choice is remembered in `localStorage["cd.lang"]` — the only thing the app stores there.

## Replacing the mocks with the real API

Set the base URL at build time:

```bash
VITE_API_BASE_URL=https://api.coursedigi.example/v1 npm run build
```

With it set, `src/api/index.ts` loads `http-api.ts` instead of `mock/`. Nothing else changes.
Request/response shapes are in `src/api/types.ts`. Auth is `Authorization: Bearer <sessionToken>`.
Errors must be JSON `{ "code": ApiErrorCode, "message"?: string }` (codes in `types.ts`, e.g.
`invalid_otp`, `guest_mode`); otherwise the HTTP status is mapped (401 → unauthorized, 404, 400/422 →
validation, else server). Requests time out after 15 s.

| Function | Method & path | Body → Response |
|---|---|---|
| requestOtp | `POST /auth/otp` | `{contact}` → `OtpRequestResult` |
| verifyOtp | `POST /auth/otp/verify` | `{contact, code}` → `VerifyOtpResult` |
| createAccount | `POST /accounts` | `CreateAccountInput` → `SessionResult` |
| logout | `POST /auth/logout` | — → 204 |
| getProfile | `GET /me` | → `Profile` |
| saveAnswers | `PUT /me/answers` | `{answers}` → `Profile` (403 `guest_mode` while consent pending) |
| setReminders | `PUT /me/reminders` | `{on}` → `Profile` |
| selectRole | `PUT /me/selected-role` | `{roleId}` → 204 |
| getAccountData | `GET /me/export` | → `AccountData` |
| deleteAccount | `DELETE /me` | → 204 |
| getSkillsConfig | `GET /config/skills` | → `SkillsConfig` |
| searchCities | `GET /cities?q=` | → `City[]` (match Hindi, English and old names) |
| getCity | `GET /cities/:id` | → `City` |
| listRoles | `GET /roles` | → `RoleSummary[]` |
| getRoadmap | `GET /roadmap?roleId=` | → `Roadmap` (uses stored answers) |
| getRoadmap (guest) | `POST /roadmap/preview` | `{answers, roleId?}` → `Roadmap` (answers not stored) |
| getProgress | `GET /progress` | → `ProgressData` |
| updateCourseStatus | `PUT /progress/courses/:id` | `{status, stopReason?}` → `ProgressData` |
| submitWeeklyCheckin | `POST /progress/courses/:id/checkins` | `{answer, stopReason?}` → `ProgressData` |
| submitCertificate | `PUT /progress/courses/:id/certificate` | `{url}` → `ProgressData` |
| submitOutcome | `POST /outcome` | `Outcome` → `Outcome` |
| consent: requestConsent | `POST /consent` | `{parentPhone}` → `{status}` |
| consent: getStatus | `GET /consent` | → `{status}` |
| consent: cancel | `DELETE /consent` | → 204 |

The recommendation logic in `src/api/mock/engine.ts` is only a stand-in so the UI can be built; the
real engine belongs on the back end.

## Hybrid mode: real recommendations, mocked accounts

The recommendation back end in `../backend/` implements only the reference-data and roadmap
endpoints. To use it while login, consent, progress and settings stay on the in-browser mock:

```bash
# terminal 1 (see backend/README.md for MySQL + data loading)
cd backend && .venv/bin/coursedigi-backend serve          # http://127.0.0.1:8000
# terminal 2
cd web && VITE_RECS_API_BASE_URL=http://127.0.0.1:8000 npm run dev
```

(or put `VITE_RECS_API_BASE_URL=...` in `web/.env.local`; see `.env.example`). `VITE_API_BASE_URL`, when
set, wins and turns hybrid mode off.

In hybrid mode (`src/api/hybrid-api.ts`) `getSkillsConfig`, `searchCities`, `getCity`, `listRoles` and
`getRoadmap` call the back end; `getRoadmap` sends the profile's answers (or the guest draft in guest mode)
plus the role id to `POST /roadmap/preview`. Everything else is the mock, so the demo OTP `123456` still
works. Skill, city and role ids all come from the back end: answers saved earlier with old mock ids are
handled gracefully (unknown skill ids are ignored; an unknown city gives the normal "check your answers"
error, and the city question shows empty so it can be picked again). The back end must allow the web
origin in `CORS_ORIGINS` (default: `localhost`/`127.0.0.1` on ports 5173 and 4173).

`getAccountData` (Settings → "your data") is the mock's, with course titles looked up on the back end via
`GET /courses?ids=a,b` (a small back-end addition, not part of the full-API contract); if that call fails
the ids are shown.

## Parent consent: swapping the verification method

Everything consent-related goes through `ConsentProvider` (`src/consent/types.ts`):
`requestConsent(parentPhone)`, `getStatus()`, `cancel()` and an optional demo-only `simulateApproval()`.
The consent screen only calls these and polls `getStatus()` every 15 s (paused offline / in a hidden tab).

To use a different method (OTP to the parent, a signed SMS link, DigiLocker, in-person at a centre…):
1. Write a new provider in `src/consent/` implementing `ConsentProvider`.
2. Return it from `getConsentProvider()` in `src/consent/index.ts`.
3. If the method needs extra input (e.g. the parent's OTP typed on the student's phone), add that step
   to `src/screens/Consent.tsx`; the rest of the app only looks at `profile.consentStatus`.

Until approval the student is in **guest mode**: answers stay in `sessionStorage["cd.draft"]` (never sent
to the server), the roadmap is computed with `POST /roadmap/preview`, and progress/outcome saving is off.
On approval the draft is saved to the account and deleted from the device.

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

- **OTP is always `123456`** (a "Demo" box on the OTP screen says so). Any other code shows the error.
- **Parent approval:** on `#/consent` press "Demo: simulate parent approval".
- **Force errors:** add `?mockError=1` *before* the hash, e.g. `http://localhost:4173/?mockError=1#/roadmap`.
  Also `?mockError=offline`, `?mockError=timeout`. `?mockError=0` turns it off. Remembered for the tab.
- Real offline mode works too (DevTools → Network → Offline): banner + offline states.
- "No jobs matched" empty state: choose qualification "Other / below Class 12".
- The mock database is `sessionStorage["cd.mockdb"]`: it survives reloads but is wiped when the tab
  closes, so "log in" only finds accounts created in the same tab.
- Fixture courses/providers are **illustrative**: real platforms, approximate titles/hours/fees.

## Privacy rules in the code

- `localStorage`: only `cd.lang` (language choice).
- `sessionStorage`: `cd.session` (token), `cd.draft` (guest-mode answers), `cd.mockdb` / `cd.mockError`
  (mock only). Sign-up details (contact, year of birth) are kept in memory only.

## Accessibility and performance notes

- Real `button`/`input`/`label`/`select`; every question is a `fieldset` whose `legend` holds the `h1`.
- Focus moves to the new screen's `h1` on every route change; skip link; visible 2px focus ring.
- Status messages use `role="status"`/`role="alert"`; progress is text ("सवाल 3 / 11" — everyday Hindi instead of the more formal "प्रश्न") + an
  `aria-hidden` bar. The city picker is an ARIA 1.2 combobox.
- Rem-based sizes (works at 200% system font size with no sideways scrolling); 48px touch targets.
- Initial JS ≈ 62 KB gzip (React DOM is ~42 KB of that); every other screen is its own small chunk.

## Known limitations

- Age uses year of birth only: someone who turns 18 later this year is treated as 18 (no consent).
- Progress is tied to course ids; if answers change and a course leaves the path, its old progress is
  still kept (and shown in Settings) but not on the Progress screen.
- Reminders are only a stored preference; sending them is out of scope.
- No service worker / offline caching yet; the offline banner and states explain what happened.
