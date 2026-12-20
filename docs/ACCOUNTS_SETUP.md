# Switching on online accounts (email + 6-digit code)

The website already contains everything for optional online accounts, but it stays **switched off** (no "Sign in"
anywhere) until two settings are added. This guide turns it on. It takes about 20–30 minutes, all in web dashboards.

Under 18? Supabase's and Vercel's terms may require an adult to own the accounts: ask a parent or guardian to create
them (you can do the clicking together).

---

## 1. Create the Supabase project (free)

1. Go to **supabase.com** → *Start your project* → sign up (a parent's email if needed).
2. *New project*:
   - Name: `coursedigi`
   - Database password: click *Generate*, save it in a password manager. **Never paste it into a chat.**
   - Region: **South Asia (Mumbai)** — keeps learners' data in India.
   - Plan: Free.
3. Wait ~2 minutes for it to start.

## 2. Create the table (one copy-paste)

1. Left menu → **SQL Editor** → *New query*.
2. Open `supabase/schema.sql` from this repository, copy **all** of it, paste, press **Run**. You should see "Success".

Then do the same with `supabase/orgs.sql` (organisations and Raasta cards, see `docs/ORGANISATIONS_SETUP.md`).

This makes one private row per learner. Row Level Security means each person can only ever read or change their own
row; nobody else can, even with the website's public key.

## 3. Turn on email codes

1. **Authentication → Sign In / Providers → Email**: make sure *Email* is enabled. Set **Email OTP length = 6** and
   **Email OTP expiration = 600** seconds (10 minutes).
2. **Authentication → Email Templates**. Edit **both** "Confirm signup" and "Magic Link" so the email shows the code
   (the website asks for a code, not a link). Subject: `Your Raasta code`. Body:

   ```html
   <h2>Your Raasta code</h2>
   <p style="font-size:28px;font-weight:bold;letter-spacing:6px">{{ .Token }}</p>
   <p>Type this code on the Raasta website to sign in. It works for 10 minutes.</p>
   <p>Didn't ask for it? Just ignore this email.</p>
   ```
3. **Authentication → URL Configuration**: Site URL = `https://coursedigi.vercel.app`.

## 4. Email sending (important before real users)

Supabase's built-in email is **for testing only**: it sends just a few emails per hour, and they often land in spam.
Before inviting real users, connect a proper sender (**Authentication → Emails → SMTP Settings**):

- **Resend** (resend.com, free 3,000 emails/month, 100/day) or **Brevo** (brevo.com, free 300/day).
- Both need you to prove you own the "from" address. Best: a domain of your own (≈ ₹500–800 a year for a `.in`,
  worth buying together with the final name decision), added to Resend/Brevo by following their DNS steps.
- Put the SMTP host, port, username and password they give you into Supabase's SMTP settings, sender name
  `Raasta`.

## 5. Copy the two public values

**Project Settings → API**:
- **Project URL** (looks like `https://abcdxyz.supabase.co`)
- **anon public** key (a long text starting `eyJ…`)

These two are designed to be public (they are visible in any website that uses Supabase), so they are safe to send
to Claude. **Never share the `service_role` key** or the database password.

## 6. Switch it on

Either:
- **(a) Send Claude the Project URL and anon key** — Claude adds them to `web/.env.production` and pushes; or
- **(b) Do it in Vercel yourself**: Vercel → the CourseDigi project → *Settings → Environment Variables* → add
  `VITE_SUPABASE_URL` = Project URL and `VITE_SUPABASE_ANON_KEY` = anon key (Production and Preview) → *Deployments*
  → *Redeploy*.

After the deploy, "Save progress online (sign in)" appears in the Menu and on the progress page.

## 7. Test it

1. Open the site on your phone → Menu → *Save progress online* → your email → tick the agreement → *Send me a code*.
2. Type the 6-digit code from the email. You should see "Saved online".
3. Open the site on a computer, sign in with the same email: your plans, progress and streak appear.

## Research group (the 1- and 3-month follow-ups)

Only people who tick *"Help improve Raasta: you may email me after 1 and 3 months…"* are in it (off by default,
can be turned off any time on their account page). To see them, run this in the **SQL Editor** (never in the website):

```sql
select u.email, p.birth_year, p.research_opt_in_at,
       p.data -> 'profile' -> 'plans' as plans,
       p.data -> 'progress'           as progress
  from public.profiles p join auth.users u on u.id = p.user_id
 where p.research_opt_in
 order by p.research_opt_in_at;
```

Each row links a person to the exact roadmap they followed and their course progress, so a 1- and 3-month email
("Did you get an interview? A job? Which course helped?") can be matched to what they did. Email them by hand at
first (BCC or one by one); automate later if the group grows.

## Costs and limits (free plan)

- Supabase free: 50,000 monthly active users, 500 MB database — far more than needed. A free project **pauses after
  7 days with no activity**; any visit or sign-in during the week keeps it awake.
- Email: see step 4.

## Privacy notes

- Stored per account: email, answers, plans, course progress, streak/badges, consent flags. No name, phone or
  password.
- Under 18: an account is only created after the tick box "my parent or guardian agrees" (DPDP Act 2023). The time of
  consent is recorded.
- Learners can sign out (data removed from that phone) or delete the account and everything in it from
  *My online account*.
