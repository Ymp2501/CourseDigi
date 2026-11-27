# Deploying CourseDigi (free)

| Piece | Where it runs | Cost |
|---|---|---|
| Learner website (`web/`) | **Vercel** – already set up via `vercel.json` | free |
| Recommendation API (`backend/`) | **Render** free web service – `render.yaml` | free |
| Admin page (`admin/`) | **Only on your laptop** – never on the internet | free |

No separate database service is needed. On Render the API uses SQLite inside its container and
rebuilds it from the data files in this repo every time it starts, so there is nothing to lose when
Render restarts it. (The code also supports MySQL: set `DATABASE_URL` to a MySQL URL if you ever want
a persistent database – no code changes needed.)

Free-tier trade-off: Render puts the API to sleep after ~15 minutes without visitors. The first visit
after that waits ~30–50 seconds while it wakes up.

---

## Part 1 – Put the API on Render (about 10 minutes)

1. Go to <https://render.com> → **Get Started** → **Sign up with GitHub**. Allow Render to access the
   `CourseDigi` repository (you can choose "Only select repositories" → `CourseDigi`).
2. In the Render dashboard: **New +** (top right) → **Blueprint**.
3. Pick the **CourseDigi** repo. Render reads `render.yaml` and shows one service, `coursedigi-api`,
   on the **Free** plan. If it asks for a Blueprint name, type `coursedigi`.
4. (`CORS_ORIGINS` is already set to `https://coursedigi.in,https://www.coursedigi.in,https://coursedigi.vercel.app` in `render.yaml`. If your Vercel address is different, change it there or in the service's Environment tab.) Older versions asked for:

   | Variable | What to type |
   |---|---|
   | `CORS_ORIGINS` | your Vercel site address, e.g. `https://coursedigi.vercel.app` – copy it from your Vercel project page. `https`, **no** slash at the end. |

5. Click **Apply** (or **Deploy Blueprint**). The first build takes ~5 minutes. You can watch the log:
   it installs Python packages, then on start prints lines like `skills read=160 loaded=160` while it
   loads the data.
6. When the service shows **Live**, copy its address from the top of the service page
   (like `https://coursedigi-api.onrender.com`).
7. Check it: open `https://<your-service>.onrender.com/health` in your browser. You should see
   `"status":"ok"` and counts for skills, roles, courses and cities.

## Part 2 – Connect the website on Vercel (about 3 minutes)

1. Vercel → your project → **Settings** → **Environment Variables**.
2. Add: **Key** `VITE_RECS_API_BASE_URL`, **Value** your Render address from Part 1 step 6
   (no slash at the end). Tick **Production** (and **Preview** if offered). **Save**.
3. **Deployments** → **⋯** on the top (latest) one → **Redeploy**. This is required: the website reads
   the address only when it is built.
4. Open your site and answer the questions. The roadmap now comes from the real recommender (421-course
   catalogue, Jaipur/Lucknow job demand). If Render was asleep, the first roadmap takes up to a minute.

**If the roadmap shows an error:** on Render, check `CORS_ORIGINS` matches the address in your
browser's address bar exactly (https, no trailing slash). Change it under the service's
**Environment** tab → **Save** → it redeploys by itself.

---

## Your admin page (on your laptop)

`localhost` means "this computer": the admin page only exists while it is running on your laptop.

### Windows: the easy way

1. Install once: **Python 3.11+** (python.org – tick "Add python.exe to PATH"), **Node.js LTS** (nodejs.org)
   and **Git** (git-scm.com).
2. Get the code once: open PowerShell and run
   `git clone -b claude/trusting-galileo-1o3dgf https://github.com/Ymp2501/CourseDigi.git CourseDigi`
   (if the repo is private, a GitHub sign-in window pops up – sign in)
   (later, to get updates: `cd CourseDigi` then `git pull`).
3. Open the `CourseDigi` folder in File Explorer and **double-click `start-admin.bat`**.
   - First time: it installs everything (~5–10 minutes), then asks for your admin username (Enter =
     AdminVardaan) and password (typed twice, invisible while typing).
   - Every time: your browser opens **http://localhost:8000/admin/**. Keep the black window open while you
     use the admin page; close it (or Ctrl+C) when done.
   - If Windows shows "Windows protected your PC", click **More info → Run anyway** (it is the script
     from this repo).

### Manual steps (Mac/Linux, or if you prefer)

Needs Python 3.11+ and Node 20+ installed. From the repo folder:

**First time only**

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -e .
export DATABASE_URL=sqlite:///local.db ADMIN_COOKIE_SECURE=false   # Windows PowerShell: $env:DATABASE_URL="sqlite:///local.db"; $env:ADMIN_COOKIE_SECURE="false"
.venv/bin/coursedigi-backend db upgrade
.venv/bin/coursedigi-backend load all
.venv/bin/coursedigi-backend admin create-user --username AdminVardaan   # asks for your password twice
cd ../admin && npm install
```

**Every time you want to use it** – two terminals:

```bash
# terminal 1
cd backend
export DATABASE_URL=sqlite:///local.db ADMIN_COOKIE_SECURE=false
.venv/bin/coursedigi-backend load all      # picks up any data changes you pulled from GitHub
.venv/bin/coursedigi-backend serve

# terminal 2
cd admin && npm run dev
```

Open **http://localhost:5174** (use `localhost`, not `127.0.0.1`) and sign in.

`backend/local.db` is your laptop's admin database. It keeps your account, edits and audit log, and is
never committed (it's in `.gitignore`).

### Publishing admin edits to the live site

1. Make your edits in **Courses**.
2. Click **Save edits for the live site** (or run `.venv/bin/coursedigi-backend admin publish` in
   `backend/`). This writes `shared/curated/admin_overrides.yaml` – every course you edited, in full.
   That file wins over all other course files.
3. Commit and push it:

   ```bash
   git add shared/curated/admin_overrides.yaml
   git commit -m "Course edits"
   git push
   ```

4. Render rebuilds and reloads the data automatically (~5 minutes). Nothing to do on Vercel.

Optional check before pushing: `python3 shared/validate.py` (needs `pip install pyyaml`) must end with
`OK: no errors`.

## Other changes

Anything you push to GitHub deploys automatically: `web/` → Vercel rebuilds the website;
`backend/`, `shared/`, `scraper/exports/` → Render rebuilds the API. Run the scrapers on your own
machine, then commit the updated `scraper/exports/*.csv` and push.
