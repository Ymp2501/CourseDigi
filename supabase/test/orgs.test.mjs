// Tests supabase/schema.sql + supabase/orgs.sql in an in-memory Postgres (PGlite) set up like Supabase:
// the same roles (anon, authenticated), the same default grants (the website may call every new function and
// touch every new table unless revoked), auth.users and auth.uid(). Run from this folder:
//   npm i --no-save @electric-sql/pglite@0.5.17 && node orgs.test.mjs
import { readFileSync } from 'node:fs';
import { PGlite } from '@electric-sql/pglite';
import { pgcrypto } from '@electric-sql/pglite/contrib/pgcrypto';

const here = new URL('.', import.meta.url);
const sql = (f) => readFileSync(new URL(`../${f}`, here), 'utf8');
const db = new PGlite({ extensions: { pgcrypto } });

let passed = 0;
const ok = (cond, msg) => {
  if (!cond) throw new Error('FAILED: ' + msg);
  passed++;
};
const as = async (role, uid) => {
  await db.exec('reset role');
  await db.query(`select set_config('request.jwt.claim.sub', $1, false)`, [uid ?? '']);
  if (role) await db.exec(`set role ${role}`);
};
const call = async (q, params = []) => (await db.query(q, params)).rows;
const fails = async (q, params, code) => {
  try {
    await db.query(q, params);
  } catch (e) {
    const m = String(e.message);
    if (code && !m.includes(code)) throw new Error(`expected ${code}, got: ${m}`);
    passed++;
    return m;
  }
  throw new Error(`expected failure (${code}) for: ${q}`);
};

// ---- a Supabase-like database
await db.exec(`
  create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
  create schema extensions; create schema auth;
  create table auth.users (id uuid primary key, email text);
  create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
  grant usage on schema public, auth, extensions to anon, authenticated;
  grant execute on function auth.uid() to anon, authenticated;
  alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
  alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
  alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
  insert into auth.users values
    ('aaaaaaaa-0000-0000-0000-000000000001', 'Admin@NGO.org'),
    ('bbbbbbbb-0000-0000-0000-000000000002', 'staff@ngo.org'),
    ('cccccccc-0000-0000-0000-000000000003', 'stranger@x.com');
  set search_path = public, extensions;
`);
await db.exec(sql('schema.sql'));
await db.exec(sql('orgs.sql'));
await db.exec(sql('orgs.sql')); // running it twice must work
const A = 'aaaaaaaa-0000-0000-0000-000000000001';
const B = 'bbbbbbbb-0000-0000-0000-000000000002';
const C = 'cccccccc-0000-0000-0000-000000000003';
const year = new Date().getFullYear();

// ---- the website (anon) can't reach tables or helpers
await as('anon');
for (const t of ['learners', 'orgs', 'org_members', 'learner_sessions', 'org_audit'])
  await fails(`select * from public.${t}`, [], 'permission denied');
await fails(`select public._new_session('00000000-0000-0000-0000-000000000000', null)`, [], 'permission denied');
await fails(`select public._role('00000000-0000-0000-0000-000000000000')`, [], 'permission denied');
await fails(`select public.register_org('X', 'ngo', 'Jaipur', 'Me')`, [], 'permission denied');
await fails(`select * from public.org_learners('00000000-0000-0000-0000-000000000000')`, [], 'permission denied');

// ---- an organisation registers; it's pending and invisible
await as('authenticated', A);
const [{ register_org: org }] = await call(`select public.register_org('Pragati Foundation', 'ngo', 'Jaipur', 'Asha Verma', '0141 222 3333', 'RJ/2020/123')`);
let mine = await call(`select * from public.my_orgs()`);
ok(mine.length === 1 && mine[0].status === 'pending' && mine[0].role === 'admin', 'creator is admin of a pending org');
await fails(`select * from public.org_learners($1)`, [org], 'RAASTA:org_not_approved');
await fails(`update public.orgs set status = 'approved' where id = $1`, [org], 'permission denied');
await as('anon');
ok((await call(`select * from public.search_orgs('pragati')`)).length === 0, 'pending org not searchable');
await fails(`select public.learner_register('Ravi', $1, '4821', $2)`, [year - 20, org], 'RAASTA:bad_org');

// ---- the Raasta team approves it (dashboard = owner)
await as(null);
await db.query(`update public.orgs set status = 'approved' where id = $1`, [org]);
ok((await call(`select approved_at is not null as a from public.orgs where id = $1`, [org]))[0].a, 'approved_at set');

// ---- a learner finds it by name and joins with a card
await as('anon');
const found = await call(`select * from public.search_orgs('prag')`);
ok(found.length === 1 && found[0].city === 'Jaipur', 'search by part of the name');
ok((await call(`select * from public.search_orgs('jaip')`)).length === 1, 'search by city');
ok((await call(`select * from public.search_orgs('p')`)).length === 0, 'one letter returns nothing');
await fails(`select public.learner_register('Ravi', $1, '1234', $2)`, [year - 20, org], 'RAASTA:bad_pin');
await fails(`select public.learner_register('Ravi', $1, '48', $2)`, [year - 20, org], 'RAASTA:bad_pin');
await fails(`select public.learner_register('Ravi', $1, '4821', $2)`, [year - 16, org], 'RAASTA:need_guardian');
await fails(`select public.learner_register('Ravi', $1, '4821', $2)`, [year - 10, org], 'RAASTA:bad_year');
const doc = { profile: { yearOfBirth: year - 20, plans: [] }, progress: {} };
const [{ learner_register: ravi }] = await call(`select public.learner_register('Ravi', $1, '4821', $2, false, $3::jsonb)`, [year - 20, org, JSON.stringify(doc)]);
ok(/^[2-9A-HJ-NP-Z]{6}$/.test(ravi.cardCode) && ravi.token.length === 64 && ravi.orgName === 'Pragati Foundation', 'card made, org attached');
const [{ learner_register: teen }] = await call(`select public.learner_register('Meena', $1, '7305', $2, true)`, [year - 16, org]);
ok(teen.orgId === org, 'under 18 with guardian consent');

// ---- the card works on another device; saves go up
const pretty = ravi.cardCode.slice(0, 3).toLowerCase() + '-' + ravi.cardCode.slice(3).toLowerCase();
const [{ learner_login: login }] = await call(`select public.learner_login($1, '4821')`, [pretty]);
ok(login.id === ravi.id && login.data.profile.yearOfBirth === year - 20, 'login with dash + lower case');
await call(`select public.learner_save($1, $2::jsonb)`, [login.token, JSON.stringify({ ...doc, progress: { courses: { c1: { status: 'done' } } } })]);
ok((await call(`select public.learner_me($1) as m`, [ravi.token]))[0].m.data.progress.courses.c1.status === 'done', 'save + me');
await fails(`select public.learner_me('nope')`, [], 'RAASTA:bad_session');

// ---- wrong PINs lock the card
const tryLogin = async (code, pin) => (await call(`select public.learner_login($1, $2) as r`, [code, pin]))[0].r;
for (let i = 0; i < 4; i++) ok((await tryLogin(ravi.cardCode, '9998')).error === 'bad_card', 'wrong PIN ' + (i + 1));
ok((await tryLogin(ravi.cardCode, '9998')).error === 'locked', '5th wrong PIN locks');
ok((await tryLogin(ravi.cardCode, '4821')).error === 'locked', 'right PIN refused while locked');
ok((await tryLogin('ZZZZZZ', '4821')).error === 'bad_card', 'unknown card looks the same as a wrong PIN');

// ---- staff: the admin sees the learners straight away (no confirm step)
await as('authenticated', A);
let list = await call(`select * from public.org_learners($1)`, [org]);
ok(list.length === 2 && list.some((l) => l.first_name === 'Ravi' && l.self_joined && l.data.progress.courses.c1), 'org sees self-joined learner + data');
ok(!('pin_hash' in list[0]), 'no PIN hash in the list');

// ---- invite staff by email; they're in after signing in
await fails(`select public.invite_staff($1, 'not-an-email')`, [org], 'RAASTA:bad_email');
await call(`select public.invite_staff($1, ' Staff@NGO.org ')`, [org]);
await as('authenticated', B);
mine = await call(`select * from public.my_orgs()`);
ok(mine.length === 1 && mine[0].role === 'staff' && Number(mine[0].learner_count) === 2, 'invite accepted on my_orgs');
await fails(`select public.invite_staff($1, 'x@y.com')`, [org], 'RAASTA:not_admin');

// ---- staff reset a forgotten PIN (unlocks; old card sign-ins end)
await call(`select public.staff_reset_pin($1, '6152')`, [ravi.id]);
await fails(`select public.learner_me($1)`, [login.token], 'RAASTA:bad_session');
await as('anon');
const [{ learner_login: again }] = await call(`select public.learner_login($1, '6152')`, [ravi.cardCode]);
ok(again.id === ravi.id, 'new PIN works and the lock is gone');

// ---- staff add someone without a phone and help them
await as('authenticated', B);
const [{ staff_add_learner: sita }] = await call(`select public.staff_add_learner($1, 'Sita', $2, '3907')`, [org, year - 30]);
ok(sita.token && sita.orgId === org && sita.data === null, 'staff added learner, helping session');
await call(`select public.learner_save($1, $2::jsonb)`, [sita.token, JSON.stringify(doc)]);
await fails(`select public.learner_leave_org($1)`, [sita.token], 'RAASTA:forbidden');
await fails(`select public.learner_delete($1)`, [sita.token], 'RAASTA:forbidden');
const [{ staff_open_learner: open }] = await call(`select public.staff_open_learner($1)`, [ravi.id]);
ok(open.data.progress.courses.c1, 'staff open a learner with their data');

// ---- strangers see nothing
await as('authenticated', C);
await fails(`select * from public.org_learners($1)`, [org], 'RAASTA:not_member');
await fails(`select public.staff_open_learner($1)`, [ravi.id], 'RAASTA:not_member');
await fails(`select public.staff_reset_pin($1, '5555')`, [ravi.id], 'RAASTA:not_member');
for (const t of ['learners', 'orgs', 'org_members'])
  await fails(`select * from public.${t}`, [], 'permission denied');
ok((await call(`select * from public.my_orgs()`)).length === 0, 'stranger has no orgs');

// ---- the learner leaves: the organisation loses access, staff sessions end, the card still works
await as('anon');
const [{ learner_leave_org: left }] = await call(`select public.learner_leave_org($1)`, [again.token]);
ok(left.orgId === null, 'left the org');
await fails(`select public.learner_save($1, '{}'::jsonb)`, [open.token], 'RAASTA:bad_session');
ok((await call(`select public.learner_me($1) as m`, [again.token]))[0].m.id === ravi.id, 'card still works');
await as('authenticated', A);
list = await call(`select * from public.org_learners($1)`, [org]);
ok(!list.some((l) => l.id === ravi.id), 'org no longer lists them');
await fails(`select public.staff_open_learner($1)`, [ravi.id], 'RAASTA:not_found');

// ---- join again with the card; switching orgs works
await as('anon');
await call(`select public.learner_join_org($1, $2)`, [again.token, org]);
await as('authenticated', A);
ok((await call(`select * from public.org_learners($1)`, [org])).some((l) => l.id === ravi.id), 'rejoined');

// ---- staff removal: their access ends at once; the last admin can't be removed
const [{ staff_open_learner: bOpen }] = await (async () => {
  await as('authenticated', B);
  return call(`select public.staff_open_learner($1)`, [sita.id]);
})();
await as('authenticated', A);
const staff = await call(`select * from public.org_staff($1)`, [org]);
ok(staff.length === 2 && staff.some((s) => s.email === 'admin@ngo.org' && s.is_me), 'staff list');
await call(`select public.remove_staff($1, 'staff@ngo.org')`, [org]);
await fails(`select public.remove_staff($1, 'admin@ngo.org')`, [org], 'RAASTA:last_admin');
await as('anon');
await fails(`select public.learner_me($1)`, [bOpen.token], 'RAASTA:bad_session');
await as('authenticated', B);
await fails(`select * from public.org_learners($1)`, [org], 'RAASTA:not_member');

// ---- staff remove a learner from the list; the learner can delete their own card
await as('authenticated', A);
await call(`select public.staff_remove_learner($1)`, [teen.id]);
ok(!(await call(`select * from public.org_learners($1)`, [org])).some((l) => l.id === teen.id), 'removed from list');
await as('anon');
await call(`select public.learner_delete($1)`, [teen.token]);
ok((await tryLogin(teen.cardCode, '7305')).error === 'bad_card', 'deleted card is gone');

// ---- a suspended organisation loses access and disappears from search
await as(null);
await db.query(`update public.orgs set status = 'suspended' where id = $1`, [org]);
await as('authenticated', A);
await fails(`select * from public.org_learners($1)`, [org], 'RAASTA:org_not_approved');
await as('anon');
ok((await call(`select * from public.search_orgs('pragati')`)).length === 0, 'suspended org not searchable');
ok((await call(`select public.learner_me($1) as m`, [again.token]))[0].m.orgName === null, 'learner no longer shows a suspended org');

// ---- the audit trail recorded what happened
await as(null);
const actions = (await call(`select action from public.org_audit where org_id = $1 order by id`, [org])).map((r) => r.action);
for (const a of ['org_registered', 'learner_joined', 'staff_invited', 'staff_reset_pin', 'staff_added_learner', 'staff_opened_learner', 'learner_left', 'staff_removed', 'staff_removed_learner'])
  ok(actions.includes(a), `audit has ${a}`);

// ---- schema.sql still works for email accounts
await as('authenticated', C);
await call(`insert into public.profiles (user_id, data) values ($1, '{}'::jsonb)`, [C]);
ok((await call(`select count(*)::int as n from public.profiles`))[0].n === 1, 'profiles: own row visible');
await call(`select public.delete_me()`);

console.log(`orgs.sql: ${passed} checks passed`);
