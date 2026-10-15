#!/usr/bin/env node
// Checks merging this phone's data with the online account's copy (src/lib/merge-doc.ts). Run: npm run test:merge
import { build } from 'esbuild';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const out = await build({ entryPoints: [join(root, 'src/lib/merge-doc.ts')], bundle: true, write: false, format: 'esm', platform: 'neutral', logLevel: 'error' });
const { mergeDocs } = await import(`data:text/javascript;base64,${Buffer.from(out.outputFiles[0].text).toString('base64')}`);

let n = 0;
const test = (name, fn) => { fn(); n++; console.log('ok', name); };
const doc = (o = {}) => ({
  profile: { schemaVersion: 2, isGuest: false, yearOfBirth: 2000, plans: [], createdAt: '2026-10-01T00:00:00Z', ...o.profile },
  progress: { courses: [], ...o.progress },
});
const plan = (id, createdAt, extra = {}) => ({ id, kind: 'job', title: '', createdAt, answers: {}, ...extra });

test('one side missing: the other is used as is', () => {
  const a = doc();
  assert.equal(mergeDocs(a, null), a);
  assert.equal(mergeDocs(null, a), a);
  assert.equal(mergeDocs(null, null), null);
});
test('plans from both phones are kept, oldest first; same plan keeps the newer edit', () => {
  const here = doc({ profile: { plans: [plan('pA', '2026-10-02', { title: 'old', updatedAt: '2026-10-03' }), plan('pB', '2026-10-05')], lastPlanId: 'pB' } });
  const cloud = doc({ profile: { plans: [plan('pA', '2026-10-02', { title: 'new', updatedAt: '2026-10-04' }), plan('pC', '2026-10-01')], lastPlanId: 'pC' } });
  const m = mergeDocs(here, cloud);
  assert.deepEqual(m.profile.plans.map((p) => p.id), ['pC', 'pA', 'pB']);
  assert.equal(m.profile.plans.find((p) => p.id === 'pA').title, 'new');
  assert.equal(m.profile.lastPlanId, 'pB'); // this phone's open plan stays open
});
test('a course keeps its furthest status and any certificate', () => {
  const here = doc({ progress: { courses: [{ courseId: 'x', status: 'finished' }, { courseId: 'y', status: 'in_progress', lastCheckinAt: '2026-10-09' }] } });
  const cloud = doc({ progress: { courses: [{ courseId: 'x', status: 'in_progress', certificateUrl: 'https://c' }, { courseId: 'z', status: 'not_started' }] } });
  const by = Object.fromEntries(mergeDocs(here, cloud).progress.courses.map((c) => [c.courseId, c]));
  assert.equal(by.x.status, 'finished');
  assert.equal(by.x.certificateUrl, 'https://c');
  assert.equal(by.y.status, 'in_progress');
  assert.ok(by.z);
});
test('study days and badges are combined; a studied day is no longer frozen; earliest badge date kept', () => {
  const here = doc({ progress: { study: { days: ['2026-10-01', '2026-10-03'], frozen: [], badges: [{ id: 'streak_3', at: '2026-10-05' }] } } });
  const cloud = doc({ progress: { study: { days: ['2026-10-02'], frozen: ['2026-10-03'], badges: [{ id: 'streak_3', at: '2026-10-04' }, { id: 'first_start', at: '2026-10-01' }] } } });
  const s = mergeDocs(here, cloud).progress.study;
  assert.deepEqual(s.days, ['2026-10-01', '2026-10-02', '2026-10-03']);
  assert.deepEqual(s.frozen, []);
  assert.equal(s.badges.find((b) => b.id === 'streak_3').at, '2026-10-04');
  assert.equal(s.badges.length, 2);
});
test('the newer job-search outcome wins; the older profile creation date is kept', () => {
  const here = doc({ profile: { createdAt: '2026-10-05' }, progress: { outcome: { gotInterview: true, gotJob: false, submittedAt: '2026-10-08' } } });
  const cloud = doc({ profile: { createdAt: '2026-09-30' }, progress: { outcome: { gotInterview: false, gotJob: false, submittedAt: '2026-10-01' } } });
  const m = mergeDocs(here, cloud);
  assert.equal(m.progress.outcome.gotInterview, true);
  assert.equal(m.profile.createdAt, '2026-09-30');
});
console.log(`${n} merge tests passed`);
