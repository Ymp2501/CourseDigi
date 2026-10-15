-- CourseDigi online accounts (Supabase). Run once in the Supabase dashboard: SQL Editor → New query → paste → Run.
-- One row per signed-in learner, holding the same data the website keeps on the phone (plans, course progress,
-- streak, badges), plus their research opt-in and (under 18) parent/guardian consent.
-- Row Level Security: each person can only ever read, write or delete their OWN row. Nobody else can, through the
-- website or the public API key. Only the project owner sees all rows (dashboard / service role).

create table if not exists public.profiles (
  user_id            uuid primary key references auth.users (id) on delete cascade,
  data               jsonb,                       -- the learner's data (see web/src/api/types.ts LocalData)
  birth_year         int,                         -- copied from data for research filtering; no exact birthday
  parent_consent     boolean not null default false,
  parent_consent_at  timestamptz,
  research_opt_in    boolean not null default false,  -- "email me at 1 and 3 months" (off unless ticked)
  research_opt_in_at timestamptz,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);

alter table public.profiles enable row level security;

drop policy if exists "own row: read"   on public.profiles;
drop policy if exists "own row: insert" on public.profiles;
drop policy if exists "own row: update" on public.profiles;
drop policy if exists "own row: delete" on public.profiles;
create policy "own row: read"   on public.profiles for select using (auth.uid() = user_id);
create policy "own row: insert" on public.profiles for insert with check (auth.uid() = user_id);
create policy "own row: update" on public.profiles for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own row: delete" on public.profiles for delete using (auth.uid() = user_id);

-- keep birth_year in step with the saved data
create or replace function public.profiles_sync_birth_year() returns trigger language plpgsql as $$
begin
  new.birth_year := nullif(new.data -> 'profile' ->> 'yearOfBirth', '')::int;
  return new;
end $$;
drop trigger if exists profiles_birth_year on public.profiles;
create trigger profiles_birth_year before insert or update on public.profiles
  for each row execute function public.profiles_sync_birth_year();

-- "Delete my account": removes the login itself; the profile row goes with it (on delete cascade).
create or replace function public.delete_me() returns void
language sql security definer set search_path = public as $$
  delete from auth.users where id = auth.uid();
$$;
revoke all on function public.delete_me() from public, anon;
grant execute on function public.delete_me() to authenticated;

-- For the owner only (run in the SQL editor, never exposed to the website): the research group.
-- select u.email, p.birth_year, p.research_opt_in_at, p.data -> 'profile' -> 'plans' as plans,
--        p.data -> 'progress' as progress
--   from public.profiles p join auth.users u on u.id = p.user_id
--  where p.research_opt_in order by p.research_opt_in_at;
