# Deploying CourseDigi (free tier)

| Piece | Host | Cost |
|---|---|---|
| Learner website (`web/`) | **Vercel** (already set up via `vercel.json`) | free |
| Recommendation API + admin page (`backend/` + `admin/`) | **Render** free web service (Docker, `render.yaml`) | free |
| MySQL database | **Aiven** free MySQL plan | free |

Free-tier trade-off: Render puts the API to sleep after ~15 minutes without visitors. The first request
after that takes ~30–50 seconds while it wakes up (the learner site shows its normal loading state).

Order matters: **database → API → website**. About 20 minutes in total.

---

## 1. Database: Aiven MySQL

1. Sign up at <https://aiven.io> (free plan, no card needed at the time of writing).
2. **Create service → MySQL → Free plan**. Pick a region close to India if offered.
3. Wait until the service shows **Running**.
4. On the service's **Overview** page, copy two things (keep them private):
   - **Service URI** – looks like `mysql://avnadmin:PASSWORD@mysql-xxxx.aivencloud.com:12345/defaultdb?ssl-mode=REQUIRED`
   - **CA certificate** – click *Show / Download*; you need the whole text from
     `-----BEGIN CERTIFICATE-----` to `-----END CERTIFICATE-----`.

You don't need to create tables: the API does it on first start.

## 2. API + admin page: Render

1. Sign up at <https://render.com> with your GitHub account and allow access to the `CourseDigi` repo.
2. **New + → Blueprint** → choose the repo. Render reads `render.yaml` and proposes a service called
   `coursedigi-api` (free plan, Docker).
3. It asks for the secret values (they are stored only in Render, never in the repo):

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | the Aiven **Service URI** from step 1 (paste as-is) |
   | `DATABASE_SSL_CA_PEM` | the Aiven **CA certificate** text (paste the whole block) |
   | `CORS_ORIGINS` | your Vercel site URL, e.g. `https://coursedigi.vercel.app` (no trailing slash; comma-separate several) |
   | `ADMIN_BOOTSTRAP_PASSWORD` | the admin password you want (min 12 characters) |

   `ADMIN_BOOTSTRAP_USERNAME` is preset to `AdminVardaan`.
4. Click **Apply**. The first build takes ~5 minutes. On start the container:
   creates/updates the tables → loads the courses, roles, cities and job-demand data →
   creates your admin account (first time only) → starts the API.
5. When it shows **Live**, open `https://<your-service>.onrender.com/health` – you should see
   `"status":"ok"` and counts for skills, roles, courses and cities.
6. **Security step – do this now:** Render → your service → **Environment** → delete
   `ADMIN_BOOTSTRAP_PASSWORD` → Save. (The account already exists; the password is only stored as a
   hash in MySQL. Leaving it in the environment serves no purpose.)

**Admin page:** `https://<your-service>.onrender.com/admin/` – sign in as `AdminVardaan`.
To change the password later, re-setting `ADMIN_BOOTSTRAP_PASSWORD` does **not** work (bootstrap never
changes an existing user); instead run, from your laptop with the repo's backend installed:

```bash
cd backend
DATABASE_URL='<Aiven Service URI>' DATABASE_SSL_CA_PEM="$(cat ca.pem)" \
  .venv/bin/coursedigi-backend admin set-password --username AdminVardaan
```

## 3. Connect the website: Vercel

1. Vercel → your project → **Settings → Environment Variables** → add
   `VITE_RECS_API_BASE_URL` = `https://<your-service>.onrender.com` (no trailing slash), for
   **Production** (and Preview if you like).
2. **Deployments → ⋯ on the latest → Redeploy** (Vite bakes env vars in at build time, so a redeploy
   is required).
3. Open the site and go through the questions: the roadmap now comes from the real recommender with
   the full course catalogue and Jaipur/Lucknow job demand.

If the roadmap shows an error: check `CORS_ORIGINS` on Render exactly matches the site URL shown in
the browser's address bar (https, no trailing slash), then **Manual Deploy → Deploy latest commit**
on Render.

## Updating data later

Everything in `shared/` and `scraper/exports/` is baked into the Docker image and reloaded on every
start. Push a change to GitHub → Render rebuilds automatically → the new data is loaded. Course edits
made in the admin page are stored in MySQL and re-applied after every reload, so they are never lost;
use **Courses → Export overrides YAML** to copy them back into `shared/curated/`.

## What is *not* deployed

- Real user accounts: learners' accounts live only on their own phone (see `web/README.md`).
- The scrapers: run them on your own machine, commit the updated `scraper/exports/*.csv`, push.
