# CourseDigi admin

Password-protected admin web app for CourseDigi staff: data overview, course fixes, a recommender tester,
demand coverage, and an audit log. English only, desktop-first (usable on a phone).

Vite + React 18 + TypeScript (strict), no router or UI libraries, same light design tokens as `web/`
(copied into `src/styles/global.css`). It talks only to the back end's `/admin/api` (see
`backend/coursedigi_backend/admin/`).

| Screen | What it does |
|---|---|
| Sign in | username + password (show/hide), generic error, lockout / rate-limit messages |
| Dashboard | course counts (recommendable, verified, free, Hindi, by mode / source file), taxonomy, demand, last data loads; "needs attention": incomplete courses by missing field, unverified share, roles not yet searched per city |
| Courses | search (English/Hindi title, provider, id) + filters, paginated table; edit panel with grouped fields, enum selects, searchable multi-selects for skills/fields, inline validation errors, toast on save, edit history, remove override; **Export overrides YAML** |
| Recommender tester | every onboarding answer (trade, city search, skills…), runs the real recommender: roadmap summary, ranked roles with score-component bars, excluded roles with the rule that excluded them, course path + selection trace |
| Demand | city tabs, role coverage table (searched?, postings, top-5 skills by share, job-portal counts when `scraper/exports/portal_counts.csv` exists), sort + "not searched only" filter |
| Users & outcomes | aggregate placeholder: the user tables stay empty until accounts / progress sync exist |
| Audit log | sign-ins, failed sign-ins, course edits, CLI account changes |

## Run it

```bash
# 1. back end (from backend/): migrate, load data, create the admin account (see below), serve
.venv/bin/coursedigi-backend db upgrade
.venv/bin/coursedigi-backend load all
ADMIN_COOKIE_SECURE=false .venv/bin/coursedigi-backend serve --port 8000   # local http only!

# 2. admin app (from admin/)
npm install
npm run dev            # http://localhost:5174
npm run build          # tsc strict + vite build -> dist/ (static files, any host)
npm run preview        # serves dist/ on :5174
```

Open **http://localhost:5174** (not 127.0.0.1) while the API is on **localhost**:8000. The session cookie is
`SameSite=Strict`, so the admin page and the API must be on the same *site*: `localhost:5174` →
`localhost:8000` works, `127.0.0.1:5174` → `localhost:8000` does not (different sites, the browser drops the cookie).

### Environment variables

| Variable | Where | Default | Meaning |
|---|---|---|---|
| `VITE_ADMIN_API_BASE_URL` | admin build/dev | dev: `http://localhost:8000`; production build: same origin (`''`) | API origin (no path). In production the back end serves this app at `/admin/` (see DEPLOY.md), so leave it unset. |
| `ADMIN_ALLOWED_ORIGINS` | back end | `http://localhost:5174,http://127.0.0.1:5174` | comma-separated origins allowed to call `/admin/api` with credentials |
| `ADMIN_COOKIE_SECURE` | back end | `true` | `Secure` flag on the session cookie. **Keep `true` whenever the API is served over HTTPS** (production). Set `false` only for local plain-http development; with `true` over plain http most browsers (other than for `localhost`) refuse to store the cookie and sign-in appears to "not stick". |

## Creating the admin account

The password is never passed on the command line and never stored anywhere but as a scrypt hash:

```bash
cd backend
.venv/bin/coursedigi-backend admin create-user --username AdminVardaan
# prompts twice for the password (hidden input); minimum 12 characters.
# A warning (not an error) is printed if it contains the username or "coursedigi".
```

Other commands: `admin set-password --username U` (also clears a lockout and signs that user out everywhere),
`admin list-users`, `admin revoke-sessions --username U`, `admin unlock --username U`.
For automation only, `--password-env VAR` reads the password from the environment variable `VAR` instead of
prompting (there is deliberately no `--password` flag: it would land in shell history and `ps`).

## Security model

- **Passwords**: stdlib `hashlib.scrypt` (N=2^14, r=8, p=1, 16-byte random salt, 64-byte key), stored as
  `scrypt$N$r$p$salt_b64$hash_b64`; compared with `hmac.compare_digest`.
- **Sessions**: on sign-in the server creates a random 32-byte token (`secrets.token_urlsafe`) and stores only
  its SHA-256 in `admin_sessions`. The token travels in cookie `cd_admin`: `HttpOnly` (no JavaScript access),
  `SameSite=Strict`, `Path=/admin/api`, `Secure` (see above), `Max-Age` 8 h. A session ends after **8 h without
  requests** or **24 h after sign-in**, whichever comes first (the cookie's Max-Age is refreshed while you work).
  Sign-out deletes the session row, so a copied cookie stops working immediately. `admin revoke-sessions`
  and `admin set-password` end all sessions of a user.
- **No user enumeration**: every failed sign-in answers `401 "Invalid username or password"`; an unknown
  username still costs one scrypt hash (equal timing) and gets the same lockout behaviour.
- **Brute force**: 5 wrong passwords lock that username for 15 minutes (`429`, even for the right password);
  plus an in-memory limit of 10 sign-in attempts per client IP per 15 minutes.
- **CSRF**: `SameSite=Strict` plus a required custom header `X-CourseDigi-Admin: 1` on every non-GET admin
  request (a cross-site form cannot send custom headers; a cross-origin `fetch` that tries needs a CORS
  preflight, which only `ADMIN_ALLOWED_ORIGINS` pass). The admin app sends the header on every request.
- **CORS**: `/admin/api` allows only `ADMIN_ALLOWED_ORIGINS`, with credentials. The learner API's CORS
  (`CORS_ORIGINS`, no credentials) is unchanged and separate.
- **Headers** on every `/admin/api` response: `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Content-Security-Policy: default-src 'none';
  frame-ancestors 'none'`. The admin page itself has `<meta name="robots" content="noindex,nofollow">`.
- **Audit**: sign-ins, failed sign-ins, lockouts, sign-outs, every course edit (before/after of the changed
  fields), override removals and CLI account changes go to `admin_audit`.
- **Privacy**: the Users screen shows aggregates only.

### Caveats

- The per-IP limiter and the unknown-username lockout live in process memory: they reset on restart and
  each worker process counts separately. Behind a reverse proxy, run uvicorn with `--proxy-headers
  --forwarded-allow-ips=<proxy ip>` so the real client IP is used; otherwise every request looks like the proxy.
- Serve the admin app and the API over HTTPS in production, on the same site (e.g. `admin.example.in` and
  `api.example.in`), or put both behind one origin with a reverse proxy.
- There is one role (admin); anyone with an account can edit every course.
- For the hosted admin page, also send `X-Frame-Options: DENY` / CSP from the static host if it allows.

## How course edits (overrides) work

1. Saving in the Courses screen sends `PATCH /admin/api/courses/{id}` with only the changed fields. The
   back end validates the final record with the rules of `shared/validate.py` / `shared/CONTRACT.md` §3
   (enums, known skill/field/course ids, no prerequisite cycles, a paid course with a free alternative needs
   `why_paid`, verified ⇒ `verified_at`, unverified ⇒ notes, Hindi text in Devanagari…). Errors come back as
   `422 {errors: {field: [...]}}` and show next to the fields; non-blocking warnings (e.g. "not
   recommendable until set: device") show above the form.
2. A valid edit is written to the live `courses` row (and link tables), merged into `course_overrides`
   (one row per course, `{field: value}`), audited, `is_complete` is recomputed and the recommender snapshot
   is refreshed at once (in every API process: a `data_loads` row of kind `admin_edit` is added).
3. `coursedigi-backend load courses` / `load all` re-applies every override **after** loading the files, so
   reloading data never wipes an admin edit. Overrides whose course id no longer exists are kept and reported.
4. **Export overrides YAML** downloads the final records of every edited course in the exact
   `shared/curated/*.yaml` format (snake_case, bilingual `{en, hi}` maps), with a header saying which file
   each course came from. To make edits permanent, replace those records in the named file (courses.yaml or
   courses_web.yaml) and run `shared/validate.py`; prerequisites / free alternatives resolve against the full
   file. Keeping the override afterwards is harmless (it re-applies the same values); "Remove override" stops
   re-applying it, and the file values return on the next `load courses`.
