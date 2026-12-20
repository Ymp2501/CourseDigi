# Organisations and Raasta cards

Raasta lets organisations (NGOs, skill centres, self-help groups, schools, CSR and government programmes) use
Raasta with the people they help, including people who have no phone number or email.

It needs online accounts switched on first (`docs/ACCOUNTS_SETUP.md`, Supabase). Until then the pages
`#/org`, `#/card` and `#/card/new` only say "Online accounts are coming soon", and nothing about cards or
organisations appears in the menu or on the "Get started" page.

## How it works

| Who | Signs in with | Can do |
|---|---|---|
| Organisation admin | Their email + 6-digit code | Register the organisation, invite or remove staff, everything staff can do |
| Organisation staff | Their email + 6-digit code | See the organisation's learners, add learners, help them on this device, set a new PIN, take someone off the list, download a report |
| Learner | A **Raasta card**: 6-character code (like `K7Q-3M9`) + a 4-digit PIN they choose | Their own plans and progress; join, change or leave an organisation; delete the card |

- **Learners join by choosing the organisation's name** (they type part of the name or city and pick it). There is
  no confirm step: the organisation sees their plans and progress straight away. The consent screen names the
  organisation ("Pragati Foundation, Jaipur will see..."), and the learner can leave it at any time from their card page.
- **Staff can add someone** who isn't using a phone: first name, year of birth, a PIN the learner chooses, and the
  consent text read aloud (plus a parent's or guardian's agreement under 18). Staff then answer the questions *with*
  the learner on the centre's device ("helping"). A yellow banner shows whose card is open; **Finish** removes that
  learner's data from the device and puts the staff member's own data back. While helping, every save goes to the
  learner's card, never to the staff member's account.
- **Only organisations approved by the Raasta team** can be found by learners or see learners (see below).
- The report (CSV, opens in Excel or Google Sheets) has, per learner: first name, card code, year of birth, when and
  how they joined, job goal, courses started / finished / stopped, days studied, interview / job / salary (from the
  learner's own "how did it go" answers), last update.

## Data and safety

- Stored for a card: first name (or nickname), year of birth, the plans and progress the learner makes, and when
  they agreed (and, under 18, that a parent or guardian agreed). **No phone, email, address, Aadhaar, caste or
  religion of learners.** Staff accounts store the staff member's email.
- PINs are stored only as bcrypt hashes. **5 wrong PINs lock the card for 15 minutes**; staff can set a new PIN
  (which also signs the card out everywhere else).
- A card sign-in lasts 60 days on that device; a staff "helping" session lasts 12 hours and stops at once if the
  staff member is removed or the learner leaves the organisation.
- The website can't read or write any of these tables directly: everything goes through database functions that
  check who is asking (`supabase/orgs.sql`). `supabase/test/orgs.test.mjs` checks 77 of these rules.
- Every important action is logged in `org_audit` (who registered, joined, left, was added, opened, PIN reset,
  removed, staff invited / removed).
- Weak PINs (0000, 1111, 1234, 4321, 2222, 9999) are refused. A 4-digit PIN is still guessable, which is why cards
  lock, store so little, and only ever open that one learner's plans.

## Setting it up (once)

1. Do `docs/ACCOUNTS_SETUP.md` first (Supabase project, `supabase/schema.sql`, email codes, Resend).
2. Supabase → **SQL Editor → New query** → paste all of `supabase/orgs.sql` → **Run** → "Success". It's safe to run
   again later (it keeps the data).
3. That's all: the website already contains the pages. They appear as soon as accounts are switched on.

## Approving an organisation (the Raasta team)

New organisations wait as "pending". To see them, run in the **SQL Editor**:

```sql
select id, name, kind, city, contact_name, contact_phone, reg_id, about, created_at
  from public.orgs where status = 'pending' order by created_at;
```

Check that it's real (look up the registration number, e.g. on NGO Darpan; call the office number; look at its
website or social pages). Then approve it:

- **Table Editor → orgs** → the row → set `status` to `approved` → Save, or
- SQL: `update public.orgs set status = 'approved' where id = '…';`

To pause an organisation (it then can't see learners and disappears from the search), set `status` to `suspended`.
Status can only be changed from the Supabase dashboard, never from the website.

## Testing on your own computer (no Supabase needed)

```bash
cd web
VITE_SUPABASE_URL=fake npm run dev
```

The dev server then uses an in-browser stand-in: any email signs in with code `123456`; two approved organisations
exist ("Pragati Foundation", Jaipur and "Disha Skill Centre", Lucknow). A newly registered organisation is pending;
to approve every organisation while testing, run `localStorage.setItem('cd.fakeorgs.approveAll', '1')` in the
browser console and reload.

Database rules test (from `supabase/test/`): `npm i --no-save @electric-sql/pglite@0.5.17 && node orgs.test.mjs`.
