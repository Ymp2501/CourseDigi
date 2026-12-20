-- Raasta organisations (NGOs, skill centres, self-help groups...) and Raasta cards. Run ONCE in the Supabase
-- dashboard AFTER schema.sql: SQL Editor → New query → paste all of this → Run. Safe to run again (it replaces
-- the functions and keeps the data). Setup and approval steps: docs/ORGANISATIONS_SETUP.md.
--
-- Who is who
--   * Organisation staff sign in with their email + 6-digit code (the normal Supabase account). The person who
--     registers an organisation is its admin; admins invite more staff by email.
--   * Learners don't need a phone or an email: they get a Raasta card (a code like K7Q-3M9) and choose a 4-digit
--     PIN. A learner can pick an organisation by its name when they sign up (no confirm step: the organisation sees
--     their plans and progress straight away), or staff can add them. A learner can leave the organisation at any time.
--   * A new organisation is "pending" until the Raasta team approves it (Table Editor → orgs → status = approved).
--     Only approved organisations can be found by learners or see learners.
--
-- Security model
--   * Row Level Security is on for every table. Learners, cards and sessions have NO direct table access from the
--     website at all: everything goes through the functions below, which check who is asking.
--   * PINs are stored only as bcrypt hashes. 5 wrong PINs lock the card for 15 minutes.
--   * A signed-in card gets a random session token; only its SHA-256 hash is stored. Sessions started by staff
--     ("helping a learner") last 12 hours and stop working if the staff member or the learner leaves the organisation.
--   * Only the minimum is stored: first name (or nickname), year of birth, the plans/progress the learner makes.
--     No phone, email, address, Aadhaar, caste or religion of learners.

create extension if not exists pgcrypto with schema extensions;

-- ---------------------------------------------------------------- tables

create table if not exists public.orgs (
  id            uuid primary key default gen_random_uuid(),
  name          text not null check (char_length(btrim(name)) between 2 and 120),
  kind          text not null default 'ngo' check (kind in ('ngo', 'skill_centre', 'shg', 'school', 'csr', 'govt', 'other')),
  city          text not null check (char_length(btrim(city)) between 2 and 80),
  contact_name  text not null check (char_length(btrim(contact_name)) between 2 and 80),
  contact_phone text check (contact_phone is null or char_length(contact_phone) <= 20),  -- the organisation's office number
  reg_id        text check (reg_id is null or char_length(reg_id) <= 60),                 -- e.g. NGO Darpan ID (optional)
  about         text check (about is null or char_length(about) <= 500),
  status        text not null default 'pending' check (status in ('pending', 'approved', 'suspended')),
  created_by    uuid references auth.users (id) on delete set null,
  created_at    timestamptz not null default now(),
  approved_at   timestamptz
);

create table if not exists public.org_members (
  org_id   uuid not null references public.orgs (id) on delete cascade,
  user_id  uuid not null references auth.users (id) on delete cascade,
  role     text not null default 'staff' check (role in ('admin', 'staff')),
  email    text not null,
  added_at timestamptz not null default now(),
  primary key (org_id, user_id)
);

create table if not exists public.org_invites (
  org_id     uuid not null references public.orgs (id) on delete cascade,
  email      text not null check (email = lower(btrim(email)) and email like '%_@_%._%'),
  role       text not null default 'staff' check (role in ('admin', 'staff')),
  invited_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  primary key (org_id, email)
);

create table if not exists public.learners (
  id               uuid primary key default gen_random_uuid(),
  card_code        text not null unique,                 -- 6 characters, stored without the dash
  pin_hash         text not null,
  pin_fails        int not null default 0,
  locked_until     timestamptz,
  first_name       text not null check (char_length(btrim(first_name)) between 1 and 40),
  birth_year       int not null check (birth_year between 1900 and 2100),
  guardian_consent boolean not null default false,       -- under 18: a parent or guardian agreed
  consent_at       timestamptz not null default now(),
  org_id           uuid references public.orgs (id) on delete set null,
  joined_org_at    timestamptz,
  added_by         uuid references auth.users (id) on delete set null,  -- staff member who added them (null: joined themselves)
  data             jsonb check (data is null or pg_column_size(data) < 400000),
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index if not exists learners_org_idx on public.learners (org_id);

create table if not exists public.learner_sessions (
  token_hash text primary key,
  learner_id uuid not null references public.learners (id) on delete cascade,
  staff_id   uuid references auth.users (id) on delete cascade,  -- set when staff opened the learner
  created_at timestamptz not null default now(),
  expires_at timestamptz not null
);
create index if not exists learner_sessions_learner_idx on public.learner_sessions (learner_id);

create table if not exists public.org_audit (
  id         bigserial primary key,
  org_id     uuid references public.orgs (id) on delete cascade,
  learner_id uuid references public.learners (id) on delete set null,
  actor      uuid,            -- staff user id; null when the learner did it with their card
  action     text not null,
  at         timestamptz not null default now()
);
create index if not exists org_audit_org_idx on public.org_audit (org_id, at desc);

alter table public.orgs             enable row level security;
alter table public.org_members      enable row level security;
alter table public.org_invites      enable row level security;
alter table public.learners         enable row level security;
alter table public.learner_sessions enable row level security;
alter table public.org_audit        enable row level security;

-- The website never touches these tables directly; only the functions below do.
revoke all on public.orgs, public.org_members, public.org_invites, public.learners, public.learner_sessions, public.org_audit
  from anon, authenticated;
revoke all on sequence public.org_audit_id_seq from anon, authenticated;

-- ---------------------------------------------------------------- helpers (not callable from the website)

create or replace function public._fail(code text) returns void language plpgsql as $$
begin
  raise exception 'RAASTA:%', code using errcode = 'P0001';
end $$;

create or replace function public._me() returns uuid language plpgsql stable as $$
declare u uuid := auth.uid();
begin
  if u is null then perform public._fail('not_signed_in'); end if;
  return u;
end $$;

-- The caller's role in an approved (or, with any_status, any) organisation; raises if they're not a member.
create or replace function public._role(p_org uuid, any_status boolean default false) returns text
language plpgsql stable security definer set search_path = public, extensions, pg_temp as $$
declare r text; s text;
begin
  select m.role, o.status into r, s from org_members m join orgs o on o.id = m.org_id
   where m.org_id = p_org and m.user_id = public._me();
  if r is null then perform public._fail('not_member'); end if;
  if not any_status and s <> 'approved' then perform public._fail('org_not_approved'); end if;
  return r;
end $$;

create or replace function public._pin_ok(pin text) returns boolean language sql immutable as $$
  select pin ~ '^[0-9]{4}$' and pin not in ('0000', '1111', '1234', '4321', '2222', '9999')
$$;

create or replace function public._norm_code(code text) returns text language sql immutable as $$
  select upper(regexp_replace(coalesce(code, ''), '[^A-Za-z0-9]', '', 'g'))
$$;

-- A new random card code: 6 characters from an alphabet without look-alikes (no 0/O, 1/I/L).
create or replace function public._new_code() returns text
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare alphabet text := '23456789ABCDEFGHJKMNPQRSTUVWXYZ'; c text; b bytea; i int;
begin
  loop
    c := ''; b := gen_random_bytes(6);
    for i in 0..5 loop c := c || substr(alphabet, 1 + (get_byte(b, i) % 31), 1); end loop;
    exit when not exists (select 1 from learners where card_code = c);
  end loop;
  return c;
end $$;

create or replace function public._new_session(p_learner uuid, p_staff uuid) returns text
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare tok text := encode(gen_random_bytes(32), 'hex');
begin
  delete from learner_sessions where expires_at < now();
  insert into learner_sessions (token_hash, learner_id, staff_id, expires_at)
  values (encode(digest(tok, 'sha256'), 'hex'), p_learner, p_staff,
          now() + case when p_staff is null then interval '60 days' else interval '12 hours' end);
  return tok;
end $$;

-- The learner a session token belongs to. Staff sessions stop working when the staff member or the learner has
-- left the organisation, or the organisation is no longer approved.
create or replace function public._session_learner(p_token text) returns uuid
language plpgsql stable security definer set search_path = public, extensions, pg_temp as $$
declare s record;
begin
  select ls.learner_id, ls.staff_id into s from learner_sessions ls
   where ls.token_hash = encode(digest(coalesce(p_token, ''), 'sha256'), 'hex') and ls.expires_at > now();
  if s.learner_id is null then perform public._fail('bad_session'); end if;
  if s.staff_id is not null and not exists (
       select 1 from learners l join org_members m on m.org_id = l.org_id and m.user_id = s.staff_id
         join orgs o on o.id = l.org_id and o.status = 'approved'
        where l.id = s.learner_id) then
    perform public._fail('bad_session');
  end if;
  return s.learner_id;
end $$;

create or replace function public._learner_json(p_learner uuid) returns jsonb
language sql stable security definer set search_path = public, extensions, pg_temp as $$
  select jsonb_build_object(
    'id', l.id, 'cardCode', l.card_code, 'firstName', l.first_name, 'birthYear', l.birth_year,
    'orgId', o.id, 'orgName', o.name, 'orgCity', o.city, 'data', l.data, 'updatedAt', l.updated_at)
    from learners l left join orgs o on o.id = l.org_id and o.status = 'approved'
   where l.id = p_learner
$$;

create or replace function public._audit(p_org uuid, p_learner uuid, p_action text) returns void
language sql volatile security definer set search_path = public, extensions, pg_temp as $$
  insert into org_audit (org_id, learner_id, actor, action) values (p_org, p_learner, auth.uid(), p_action)
$$;

-- Status can only be changed by the Raasta team (Supabase dashboard), never from the website.
create or replace function public._orgs_guard() returns trigger language plpgsql as $$
begin
  if new.status is distinct from old.status then
    if current_user in ('anon', 'authenticated') then perform public._fail('forbidden'); end if;
    if new.status = 'approved' and new.approved_at is null then new.approved_at := now(); end if;
  end if;
  return new;
end $$;
drop trigger if exists orgs_guard on public.orgs;
create trigger orgs_guard before update on public.orgs for each row execute function public._orgs_guard();

-- ---------------------------------------------------------------- public: finding an organisation

-- Approved organisations whose name (or city) contains the text. Anyone can search.
create or replace function public.search_orgs(q text)
returns table (id uuid, name text, kind text, city text)
language sql stable security definer set search_path = public, extensions, pg_temp as $$
  select o.id, o.name, o.kind, o.city from orgs o
   where o.status = 'approved' and char_length(btrim(coalesce(q, ''))) >= 2
     and (o.name ilike '%' || btrim(q) || '%' or o.city ilike '%' || btrim(q) || '%')
   order by (o.name ilike btrim(q) || '%') desc, o.name
   limit 20
$$;

-- ---------------------------------------------------------------- learners with a Raasta card

-- Make a card (optionally joining an organisation). Returns the card code and a session token.
create or replace function public.learner_register(
  p_first_name text, p_birth_year int, p_pin text, p_org uuid default null,
  p_guardian_consent boolean default false, p_data jsonb default null)
returns jsonb
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare lid uuid; code text; minor boolean := extract(year from now())::int - p_birth_year < 18;
begin
  if char_length(btrim(coalesce(p_first_name, ''))) not between 1 and 40 then perform public._fail('bad_name'); end if;
  if p_birth_year is null or p_birth_year not between extract(year from now())::int - 100 and extract(year from now())::int - 14 then
    perform public._fail('bad_year');
  end if;
  if not public._pin_ok(p_pin) then perform public._fail('bad_pin'); end if;
  if minor and not coalesce(p_guardian_consent, false) then perform public._fail('need_guardian'); end if;
  if p_org is not null and not exists (select 1 from orgs where id = p_org and status = 'approved') then
    perform public._fail('bad_org');
  end if;
  -- simple brakes against a script filling the database
  if (select count(*) from learners where created_at > now() - interval '1 hour') >= 2000
     or (p_org is not null and (select count(*) from learners where org_id = p_org and created_at > now() - interval '1 hour') >= 300) then
    perform public._fail('too_many');
  end if;
  code := public._new_code();
  insert into learners (card_code, pin_hash, first_name, birth_year, guardian_consent, org_id, joined_org_at, data)
  values (code, crypt(p_pin, gen_salt('bf', 8)), btrim(p_first_name), p_birth_year, coalesce(p_guardian_consent, false),
          p_org, case when p_org is null then null else now() end, p_data)
  returning id into lid;
  if p_org is not null then perform public._audit(p_org, lid, 'learner_joined'); end if;
  return public._learner_json(lid) || jsonb_build_object('token', public._new_session(lid, null));
end $$;

-- A wrong code or PIN returns {"error": "bad_card" | "locked"} instead of raising, because raising would also undo
-- the wrong-PIN count (and the lock would never happen).
create or replace function public.learner_login(p_code text, p_pin text) returns jsonb
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare l record;
begin
  select id, pin_hash, pin_fails, locked_until into l from learners where card_code = public._norm_code(p_code);
  if l.id is null then return jsonb_build_object('error', 'bad_card'); end if;
  if l.locked_until is not null and l.locked_until > now() then return jsonb_build_object('error', 'locked'); end if;
  if l.pin_hash <> crypt(coalesce(p_pin, ''), l.pin_hash) then
    update learners set pin_fails = case when l.pin_fails + 1 >= 5 then 0 else l.pin_fails + 1 end,
                        locked_until = case when l.pin_fails + 1 >= 5 then now() + interval '15 minutes' else locked_until end
     where id = l.id;
    return jsonb_build_object('error', case when l.pin_fails + 1 >= 5 then 'locked' else 'bad_card' end);
  end if;
  update learners set pin_fails = 0, locked_until = null where id = l.id;
  return public._learner_json(l.id) || jsonb_build_object('token', public._new_session(l.id, null));
end $$;

create or replace function public.learner_me(p_token text) returns jsonb
language sql stable security definer set search_path = public, extensions, pg_temp as $$
  select public._learner_json(public._session_learner(p_token))
$$;

create or replace function public.learner_save(p_token text, p_data jsonb) returns timestamptz
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare lid uuid := public._session_learner(p_token); t timestamptz := now();
begin
  update learners set data = p_data, updated_at = t where id = lid;
  return t;
end $$;

create or replace function public.learner_logout(p_token text) returns void
language sql volatile security definer set search_path = public, extensions, pg_temp as $$
  delete from learner_sessions where token_hash = encode(digest(coalesce(p_token, ''), 'sha256'), 'hex')
$$;

-- Join (or switch to) an organisation by its id (found with search_orgs). Only the learner's own card can do this.
create or replace function public.learner_join_org(p_token text, p_org uuid) returns jsonb
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare lid uuid := public._session_learner(p_token); old uuid;
begin
  if exists (select 1 from learner_sessions where learner_id = lid and staff_id is not null
              and token_hash = encode(digest(p_token, 'sha256'), 'hex')) then perform public._fail('forbidden'); end if;
  if not exists (select 1 from orgs where id = p_org and status = 'approved') then perform public._fail('bad_org'); end if;
  select org_id into old from learners where id = lid;
  if old is distinct from p_org then
    delete from learner_sessions where learner_id = lid and staff_id is not null;  -- the old organisation loses access
    update learners set org_id = p_org, joined_org_at = now() where id = lid;
    if old is not null then perform public._audit(old, lid, 'learner_left'); end if;
    perform public._audit(p_org, lid, 'learner_joined');
  end if;
  return public._learner_json(lid);
end $$;

-- Leave the organisation: it can no longer see this learner. The card keeps working.
create or replace function public.learner_leave_org(p_token text) returns jsonb
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare lid uuid := public._session_learner(p_token); old uuid;
begin
  if exists (select 1 from learner_sessions where learner_id = lid and staff_id is not null
              and token_hash = encode(digest(p_token, 'sha256'), 'hex')) then perform public._fail('forbidden'); end if;
  select org_id into old from learners where id = lid;
  if old is not null then
    delete from learner_sessions where learner_id = lid and staff_id is not null;
    update learners set org_id = null, joined_org_at = null where id = lid;
    perform public._audit(old, lid, 'learner_left');
  end if;
  return public._learner_json(lid);
end $$;

-- Delete the card and everything saved with it (the learner's own right; staff sessions can't do this).
create or replace function public.learner_delete(p_token text) returns void
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare lid uuid := public._session_learner(p_token); old uuid;
begin
  if exists (select 1 from learner_sessions where learner_id = lid and staff_id is not null
              and token_hash = encode(digest(p_token, 'sha256'), 'hex')) then perform public._fail('forbidden'); end if;
  select org_id into old from learners where id = lid;
  if old is not null then perform public._audit(old, null, 'learner_deleted_card'); end if;
  delete from learners where id = lid;
end $$;

-- ---------------------------------------------------------------- organisation staff (signed in with email)

-- Register an organisation; the caller becomes its admin. It stays "pending" until the Raasta team approves it.
create or replace function public.register_org(
  p_name text, p_kind text, p_city text, p_contact_name text,
  p_contact_phone text default null, p_reg_id text default null, p_about text default null)
returns uuid
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare me uuid := public._me(); oid uuid; em text;
begin
  if (select count(*) from orgs where created_by = me) >= 3 then perform public._fail('too_many'); end if;
  select email into em from auth.users where id = me;
  insert into orgs (name, kind, city, contact_name, contact_phone, reg_id, about, created_by)
  values (btrim(p_name), coalesce(p_kind, 'ngo'), btrim(p_city), btrim(p_contact_name),
          nullif(btrim(p_contact_phone), ''), nullif(btrim(p_reg_id), ''), nullif(btrim(p_about), ''), me)
  returning id into oid;
  insert into org_members (org_id, user_id, role, email) values (oid, me, 'admin', coalesce(lower(em), ''));
  perform public._audit(oid, null, 'org_registered');
  return oid;
end $$;

-- The caller's organisations. Also accepts any invitation sent to the caller's email.
create or replace function public.my_orgs()
returns table (id uuid, name text, kind text, city text, status text, role text, learner_count bigint)
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare me uuid := public._me(); em text;
begin
  select lower(u.email) into em from auth.users u where u.id = me;
  if em is not null then
    insert into org_members (org_id, user_id, role, email)
    select i.org_id, me, i.role, em from org_invites i where i.email = em
    on conflict (org_id, user_id) do nothing;
    delete from org_invites i where i.email = em;
  end if;
  return query
    select o.id, o.name, o.kind, o.city, o.status, m.role,
           (select count(*) from learners l where l.org_id = o.id)
      from org_members m join orgs o on o.id = m.org_id
     where m.user_id = me order by o.name;
end $$;

-- Everyone in the organisation's list, newest first, with their saved plans and progress.
create or replace function public.org_learners(p_org uuid)
returns table (id uuid, card_code text, first_name text, birth_year int, joined_at timestamptz,
               self_joined boolean, added_by_email text, data jsonb, updated_at timestamptz)
language plpgsql stable security definer set search_path = public, extensions, pg_temp as $$
begin
  perform public._role(p_org);
  return query
    select l.id, l.card_code, l.first_name, l.birth_year, l.joined_org_at, l.added_by is null,
           (select m.email from org_members m where m.org_id = p_org and m.user_id = l.added_by), l.data, l.updated_at
      from learners l where l.org_id = p_org order by l.joined_org_at desc nulls last;
end $$;

-- Staff add someone who isn't using a phone themselves. Returns the card code and a 12-hour helping session.
create or replace function public.staff_add_learner(
  p_org uuid, p_first_name text, p_birth_year int, p_pin text, p_guardian_consent boolean default false)
returns jsonb
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare me uuid := public._me(); lid uuid; code text; minor boolean := extract(year from now())::int - p_birth_year < 18;
begin
  perform public._role(p_org);
  if char_length(btrim(coalesce(p_first_name, ''))) not between 1 and 40 then perform public._fail('bad_name'); end if;
  if p_birth_year is null or p_birth_year not between extract(year from now())::int - 100 and extract(year from now())::int - 14 then
    perform public._fail('bad_year');
  end if;
  if not public._pin_ok(p_pin) then perform public._fail('bad_pin'); end if;
  if minor and not coalesce(p_guardian_consent, false) then perform public._fail('need_guardian'); end if;
  code := public._new_code();
  insert into learners (card_code, pin_hash, first_name, birth_year, guardian_consent, org_id, joined_org_at, added_by)
  values (code, crypt(p_pin, gen_salt('bf', 8)), btrim(p_first_name), p_birth_year, coalesce(p_guardian_consent, false), p_org, now(), me)
  returning id into lid;
  perform public._audit(p_org, lid, 'staff_added_learner');
  return public._learner_json(lid) || jsonb_build_object('token', public._new_session(lid, me));
end $$;

-- Open a learner on this device to fill in questions or update progress with them (12-hour session).
create or replace function public.staff_open_learner(p_learner uuid) returns jsonb
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare me uuid := public._me(); o uuid;
begin
  select org_id into o from learners where id = p_learner;
  if o is null then perform public._fail('not_found'); end if;
  perform public._role(o);
  perform public._audit(o, p_learner, 'staff_opened_learner');
  return public._learner_json(p_learner) || jsonb_build_object('token', public._new_session(p_learner, me));
end $$;

create or replace function public.staff_reset_pin(p_learner uuid, p_pin text) returns void
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare o uuid;
begin
  select org_id into o from learners where id = p_learner;
  if o is null then perform public._fail('not_found'); end if;
  perform public._role(o);
  if not public._pin_ok(p_pin) then perform public._fail('bad_pin'); end if;
  update learners set pin_hash = crypt(p_pin, gen_salt('bf', 8)), pin_fails = 0, locked_until = null where id = p_learner;
  delete from learner_sessions where learner_id = p_learner and staff_id is null;  -- old card sign-ins end
  perform public._audit(o, p_learner, 'staff_reset_pin');
end $$;

-- Take someone off the organisation's list. Their card and plans stay theirs.
create or replace function public.staff_remove_learner(p_learner uuid) returns void
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare o uuid;
begin
  select org_id into o from learners where id = p_learner;
  if o is null then perform public._fail('not_found'); end if;
  perform public._role(o);
  delete from learner_sessions where learner_id = p_learner and staff_id is not null;
  update learners set org_id = null, joined_org_at = null where id = p_learner;
  perform public._audit(o, p_learner, 'staff_removed_learner');
end $$;

create or replace function public.org_staff(p_org uuid)
returns table (email text, role text, pending boolean, is_me boolean)
language plpgsql stable security definer set search_path = public, extensions, pg_temp as $$
begin
  perform public._role(p_org, true);
  return query
    select m.email, m.role, false, m.user_id = auth.uid() from org_members m where m.org_id = p_org
    union all
    select i.email, i.role, true, false from org_invites i where i.org_id = p_org
    order by 3, 1;
end $$;

create or replace function public.invite_staff(p_org uuid, p_email text, p_role text default 'staff') returns void
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare em text := lower(btrim(coalesce(p_email, '')));
begin
  if public._role(p_org, true) <> 'admin' then perform public._fail('not_admin'); end if;
  if em !~ '^[^@\s]+@[^@\s]+\.[^@\s]{2,}$' then perform public._fail('bad_email'); end if;
  if (select count(*) from org_invites where org_id = p_org) >= 50 then perform public._fail('too_many'); end if;
  if exists (select 1 from org_members where org_id = p_org and email = em) then return; end if;
  insert into org_invites (org_id, email, role, invited_by) values (p_org, em, coalesce(p_role, 'staff'), auth.uid())
  on conflict (org_id, email) do update set role = excluded.role;
  perform public._audit(p_org, null, 'staff_invited');
end $$;

-- Remove a staff member or cancel an invitation. Admins only; nobody can remove the last admin.
create or replace function public.remove_staff(p_org uuid, p_email text) returns void
language plpgsql volatile security definer set search_path = public, extensions, pg_temp as $$
declare em text := lower(btrim(coalesce(p_email, ''))); r text;
begin
  if public._role(p_org, true) <> 'admin' then perform public._fail('not_admin'); end if;
  delete from org_invites where org_id = p_org and email = em;
  select role into r from org_members where org_id = p_org and email = em;
  if r = 'admin' and (select count(*) from org_members where org_id = p_org and role = 'admin') <= 1 then
    perform public._fail('last_admin');
  end if;
  delete from learner_sessions s using org_members m
   where m.org_id = p_org and m.email = em and s.staff_id = m.user_id;
  delete from org_members where org_id = p_org and email = em;
  perform public._audit(p_org, null, 'staff_removed');
end $$;

-- ---------------------------------------------------------------- who may call what

-- Supabase lets the website call every function in "public" by default, so first take that away from all of
-- them (the _helpers above must never be callable: _new_session would hand out sign-ins), then allow only these.
revoke all on all functions in schema public from public, anon, authenticated;
grant execute on function public.search_orgs(text) to anon, authenticated;
grant execute on function public.learner_register(text, int, text, uuid, boolean, jsonb) to anon, authenticated;
grant execute on function public.learner_login(text, text) to anon, authenticated;
grant execute on function public.learner_me(text) to anon, authenticated;
grant execute on function public.learner_save(text, jsonb) to anon, authenticated;
grant execute on function public.learner_logout(text) to anon, authenticated;
grant execute on function public.learner_join_org(text, uuid) to anon, authenticated;
grant execute on function public.learner_leave_org(text) to anon, authenticated;
grant execute on function public.learner_delete(text) to anon, authenticated;
grant execute on function public.register_org(text, text, text, text, text, text, text) to authenticated;
grant execute on function public.my_orgs() to authenticated;
grant execute on function public.org_learners(uuid) to authenticated;
grant execute on function public.staff_add_learner(uuid, text, int, text, boolean) to authenticated;
grant execute on function public.staff_open_learner(uuid) to authenticated;
grant execute on function public.staff_reset_pin(uuid, text) to authenticated;
grant execute on function public.staff_remove_learner(uuid) to authenticated;
grant execute on function public.org_staff(uuid) to authenticated;
grant execute on function public.invite_staff(uuid, text, text) to authenticated;
grant execute on function public.remove_staff(uuid, text) to authenticated;
-- schema.sql's "delete my account" for email users must stay callable:
grant execute on function public.delete_me() to authenticated;
grant execute on function public.profiles_sync_birth_year() to authenticated;

-- For the Raasta team only (SQL Editor): organisations waiting for approval.
-- select id, name, kind, city, contact_name, contact_phone, reg_id, about, created_at from public.orgs where status = 'pending';
-- update public.orgs set status = 'approved' where id = '...';
