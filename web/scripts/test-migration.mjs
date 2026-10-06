#!/usr/bin/env node
// Checks the on-device data migration (v1 → v2 "several plans") with the REAL src/api/local-store.ts:
// it is bundled with esbuild (already installed with Vite) and run here against in-memory localStorage /
// sessionStorage stand-ins. Run: npm run test:migration   (exits 1 on the first failure)
import { build } from 'esbuild';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const out = await build({
  entryPoints: [join(root, 'src/api/local-store.ts')],
  bundle: true, write: false, format: 'esm', platform: 'neutral', logLevel: 'error',
});
const code = out.outputFiles[0].text;

class MemStorage {
  constructor(init = {}, { blocked = false, full = false } = {}) { this.m = new Map(Object.entries(init)); this.blocked = blocked; this.full = full; }
  getItem(k) { if (this.blocked) throw new Error('blocked'); return this.m.has(k) ? this.m.get(k) : null; }
  setItem(k, v) { if (this.blocked || this.full) throw new Error('quota'); this.m.set(k, String(v)); }
  removeItem(k) { if (this.blocked) throw new Error('blocked'); this.m.delete(k); }
}
/** A fresh copy of the store module with the given storages (module state such as memoryGuest is per copy). */
async function freshStore(local, session) {
  globalThis.window = { localStorage: local, sessionStorage: session };
  return import(`data:text/javascript;base64,${Buffer.from(code + `\n//${Math.random()}`).toString('base64')}`);
}

const V1_ANSWERS = {
  qualification: 'graduate', subject: 'commerce', skills: ['computer_basics'], english: 'medium', device: 'phone',
  cityId: 'lucknow', relocation: 'city', hours: '5to10', budget: '0', interests: ['numbers'],
};
const V1_PROGRESS = {
  courses: [
    { courseId: 'excel-hindi', status: 'finished', certificateUrl: 'https://example.org/cert/1', lastCheckinAt: '2026-08-01T10:00:00.000Z' },
    { courseId: 'typing-tutor', status: 'stopped', stopReason: 'no_time' },
    { courseId: 'deo-nsdc', status: 'in_progress' },
  ],
  outcome: { gotInterview: true, gotJob: false, submittedAt: '2026-09-01T10:00:00.000Z' },
};
const v1Doc = {
  profile: { schemaVersion: 1, isGuest: false, yearOfBirth: 2001, answers: V1_ANSWERS, selectedRoleId: 'data_entry', createdAt: '2026-07-01T09:00:00.000Z' },
  progress: V1_PROGRESS,
};

let passed = 0;
async function test(name, fn) {
  try {
    await fn();
    passed += 1;
    console.log(`  ok   ${name}`);
  } catch (e) {
    console.error(`  FAIL ${name}\n${e.stack}`);
    process.exit(1);
  }
}

console.log('Migration tests (src/api/local-store.ts + src/api/plan-utils.ts)');

await test('adult v1 profile → v2: one job plan with the same answers + chosen job; progress intact', async () => {
  const local = new MemStorage({ 'cd.profile.v1': JSON.stringify(v1Doc), 'cd.lang': 'hi' });
  const s = await freshStore(local, new MemStorage());
  const a = s.loadActive();
  assert.equal(a.kind, 'adult');
  const { profile, progress } = a.data;
  assert.equal(profile.schemaVersion, 2);
  assert.equal(profile.yearOfBirth, 2001);
  assert.equal(profile.createdAt, v1Doc.profile.createdAt);
  assert.equal(profile.isGuest, false);
  assert.equal(profile.plans.length, 1);
  const [plan] = profile.plans;
  assert.equal(plan.kind, 'job');
  assert.equal(plan.id, 'p1');
  assert.equal(plan.title, '');
  assert.deepEqual(plan.answers, V1_ANSWERS);
  assert.equal(plan.selectedRoleId, 'data_entry');
  assert.equal(profile.lastPlanId, 'p1');
  assert.equal('answers' in profile, false, 'answers moved into the plan');
  assert.deepEqual(progress, V1_PROGRESS);
  // written under the v2 key; v1 key removed; other keys untouched
  assert.equal(local.getItem('cd.profile.v1'), null);
  const stored = JSON.parse(local.getItem('cd.profile.v2'));
  assert.equal(stored.profile.schemaVersion, 2);
  assert.deepEqual(stored.progress, V1_PROGRESS);
  assert.equal(local.getItem('cd.lang'), 'hi');
  // the job screens still see the same answers and progress
  assert.deepEqual(s.getProgress(), V1_PROGRESS);
});

await test('migration is idempotent (loading again gives the same data)', async () => {
  const local = new MemStorage({ 'cd.profile.v1': JSON.stringify(v1Doc) });
  const s = await freshStore(local, new MemStorage());
  const first = s.loadActive().data;
  const second = s.loadActive().data;
  assert.deepEqual(second, first);
});

await test('if the browser refuses to write, the v1 data is kept and still read (nothing lost)', async () => {
  const local = new MemStorage({ 'cd.profile.v1': JSON.stringify(v1Doc) }, { full: true });
  const s = await freshStore(local, new MemStorage());
  const a = s.loadActive();
  assert.equal(a.kind, 'adult');
  assert.deepEqual(a.data.profile.plans[0].answers, V1_ANSWERS);
  assert.ok(local.getItem('cd.profile.v1'), 'v1 key kept');
  assert.equal(local.getItem('cd.profile.v2'), null);
});

await test('v1 profile with no answers yet → v2 with no plans', async () => {
  const doc = { profile: { schemaVersion: 1, isGuest: false, yearOfBirth: 1999, answers: {}, createdAt: '2026-07-01T09:00:00.000Z' }, progress: { courses: [] } };
  const s = await freshStore(new MemStorage({ 'cd.profile.v1': JSON.stringify(doc) }), new MemStorage());
  const { profile } = s.loadActive().data;
  assert.deepEqual(profile.plans, []);
  assert.equal(profile.lastPlanId, undefined);
});

await test('guest (under 18) v1 in sessionStorage → v2 with one job plan; progress never stored', async () => {
  const guestV1 = { profile: { schemaVersion: 1, isGuest: true, yearOfBirth: 2010, answers: V1_ANSWERS, createdAt: '2026-09-01T09:00:00.000Z' } };
  const session = new MemStorage({ 'cd.guest.v1': JSON.stringify(guestV1) });
  const s = await freshStore(new MemStorage(), session);
  const a = s.loadActive();
  assert.equal(a.kind, 'guest');
  assert.equal(a.data.profile.isGuest, true);
  assert.equal(a.data.profile.plans.length, 1);
  assert.deepEqual(a.data.profile.plans[0].answers, V1_ANSWERS);
  assert.deepEqual(a.data.progress, { courses: [] });
  assert.equal(session.getItem('cd.guest.v1'), null);
  const stored = JSON.parse(session.getItem('cd.guest.v2'));
  assert.equal(stored.progress, undefined, 'guests never store progress');
  assert.equal(stored.profile.plans[0].kind, 'job');
});

await test('garbage or a newer version is ignored (not crashed on, not overwritten)', async () => {
  const local = new MemStorage({ 'cd.profile.v2': '{not json', 'cd.profile.v1': JSON.stringify({ profile: { schemaVersion: 9, yearOfBirth: 2000 } }) });
  const s = await freshStore(local, new MemStorage());
  assert.equal(s.loadActive().kind, 'none');
  assert.equal(local.getItem('cd.profile.v2'), '{not json');
});

await test('plans: create a 2nd (skill) plan, rename, save answers, delete — progress is shared and kept', async () => {
  const local = new MemStorage({ 'cd.profile.v1': JSON.stringify(v1Doc) });
  const s = await freshStore(local, new MemStorage());
  s.loadActive();
  const skillAnswers = { level: 'none', goal: 'basics', device: 'phone', language: 'hi', hours: 'lt5', budget: '0' };
  const { plan } = s.createPlan({ kind: 'skill', skillId: 'excel', skillLabel: { en: 'Excel', hi: 'एक्सेल' }, answers: skillAnswers });
  let p = s.loadActive().data.profile;
  assert.equal(p.plans.length, 2);
  assert.equal(p.lastPlanId, plan.id);
  assert.equal(p.plans[1].skillId, 'excel');
  s.renamePlan(plan.id, '  My Excel  ');
  assert.equal(s.loadActive().data.profile.plans[1].title, 'My Excel');
  s.saveSkillAnswers(plan.id, { ...skillAnswers, goal: 'certificate' });
  assert.equal(s.loadActive().data.profile.plans[1].answers.goal, 'certificate');
  s.updateCourseStatus('excel-gl', 'finished');
  // saving the job answers without a plan id goes to "my job plan" (p1), not the skill plan
  const r = s.saveAnswers({ ...V1_ANSWERS, budget: '10000' });
  assert.equal(r.planId, 'p1');
  p = s.loadActive().data.profile;
  assert.equal(p.plans[0].answers.budget, '10000');
  s.deletePlan('p1');
  p = s.loadActive().data.profile;
  assert.deepEqual(p.plans.map((x) => x.id), [plan.id]);
  const courses = s.getProgress().courses.map((c) => c.courseId).sort();
  assert.deepEqual(courses, ['deo-nsdc', 'excel-gl', 'excel-hindi', 'typing-tutor']);
  // a job answer save with no job plan left makes a new job plan
  const r2 = s.saveAnswers({ qualification: 'iti' });
  assert.notEqual(r2.planId, 'p1');
  assert.equal(s.loadActive().data.profile.plans.length, 2);
  s.eraseAll();
  assert.equal(local.getItem('cd.profile.v2'), null);
  assert.equal(s.loadActive().kind, 'none');
});

await test('guest v2: plans work in the tab even when sessionStorage is blocked (memory only)', async () => {
  const s = await freshStore(new MemStorage(), new MemStorage({}, { blocked: true }));
  s.startGuest(2011);
  s.createPlan({ kind: 'skill', skillId: 'spoken_english', answers: {} });
  const a = s.loadActive();
  assert.equal(a.kind, 'guest');
  assert.equal(a.data.profile.plans.length, 1);
});

await test('old budget band "1000" reads back as "2000" (bands changed 2026-10-06); others unchanged', async () => {
  const doc = { profile: { schemaVersion: 2, isGuest: false, yearOfBirth: 1998, createdAt: '2026-09-01T10:00:00.000Z', plans: [
    { id: 'p1', kind: 'job', title: 'Job', answers: { qualification: 'iti', budget: '1000' }, createdAt: '2026-09-01T10:00:00.000Z' },
    { id: 'p2', kind: 'skill', skillId: 'excel_basic', title: 'Excel', answers: { budget: '5000' }, createdAt: '2026-09-01T10:00:00.000Z' },
  ] }, progress: { courses: [] } };
  const s = await freshStore(new MemStorage({ 'cd.profile.v2': JSON.stringify(doc) }), new MemStorage());
  const plans = s.loadActive().data.profile.plans;
  assert.equal(plans[0].answers.budget, '2000');
  assert.equal(plans[1].answers.budget, '5000');
});

console.log(`All ${passed} migration tests passed.`);
