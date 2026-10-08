#!/usr/bin/env node
// Checks the streak / freeze / readiness / badge rules in src/lib/streak.ts (bundled with esbuild, run here).
// Run: npm run test:streak   (exits 1 on the first failure)
import { build } from 'esbuild';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const out = await build({ entryPoints: [join(root, 'src/lib/streak.ts')], bundle: true, write: false, format: 'esm', platform: 'neutral', logLevel: 'error' });
const S = await import(`data:text/javascript;base64,${Buffer.from(out.outputFiles[0].text).toString('base64')}`);

let n = 0;
const test = (name, fn) => { fn(); n++; console.log('ok', name); };
const logDays = (...days) => days.reduce((log, d) => S.logStudy(log, d), S.emptyLog());

test('dates cross month and year ends', () => {
  assert.equal(S.addDays('2026-12-31', 1), '2027-01-01');
  assert.equal(S.addDays('2026-03-01', -1), '2026-02-28');
});
test('three days in a row = streak 3, done today', () => {
  const i = S.streakInfo(logDays('2026-10-06', '2026-10-07', '2026-10-08'), '2026-10-08');
  assert.equal(i.current, 3); assert.equal(i.status, 'done');
});
test('not yet studied today: streak still shows, pending', () => {
  const i = S.streakInfo(logDays('2026-10-06', '2026-10-07'), '2026-10-08');
  assert.equal(i.current, 2); assert.equal(i.status, 'pending');
});
test('logging twice on one day changes nothing', () => {
  const a = logDays('2026-10-08'); assert.equal(S.logStudy(a, '2026-10-08'), a);
});
test('one missed day is covered by the starting freeze', () => {
  const log = logDays('2026-10-05', '2026-10-06', '2026-10-08');
  assert.deepEqual(log.frozen, ['2026-10-07']);
  const i = S.streakInfo(log, '2026-10-08');
  assert.equal(i.current, 3); assert.equal(i.freezes, 0);
});
test('coming back after one missed day: "saved", will use 1', () => {
  const i = S.streakInfo(logDays('2026-10-05', '2026-10-06'), '2026-10-08');
  assert.equal(i.status, 'saved'); assert.equal(i.willUse, 1); assert.equal(i.current, 2);
});
test('two missed days with one freeze: streak breaks and restarts at 1', () => {
  const log = logDays('2026-10-05', '2026-10-08');
  assert.deepEqual(log.frozen, []);
  assert.equal(S.streakInfo(log, '2026-10-08').current, 1);
  assert.equal(S.streakInfo(logDays('2026-10-05'), '2026-10-08').status, 'broken');
});
test('7 study days earn a freeze (max 2); two missed days then covered', () => {
  const days = Array.from({ length: 7 }, (_, i) => S.addDays('2026-10-01', i));
  let log = logDays(...days);
  assert.equal(S.freezesLeft(log), 2);
  log = S.logStudy(log, '2026-10-10'); // missed 8th and 9th
  assert.deepEqual(log.frozen, ['2026-10-08', '2026-10-09']);
  const i = S.streakInfo(log, '2026-10-10');
  assert.equal(i.current, 8); assert.equal(i.freezes, 0);
});
test('freezes never go above 2', () => {
  const days = Array.from({ length: 30 }, (_, i) => S.addDays('2026-09-01', i));
  assert.equal(S.freezesLeft(logDays(...days)), 2);
});
test('best streak survives a break', () => {
  const log = logDays('2026-10-01', '2026-10-02', '2026-10-03', '2026-10-04', '2026-10-08');
  const i = S.streakInfo(log, '2026-10-08');
  assert.equal(i.current, 1); assert.equal(i.best, 4);
});
test('week strip: last 7 days with studied / frozen / missed / today', () => {
  const i = S.streakInfo(logDays('2026-10-05', '2026-10-07'), '2026-10-08');
  assert.deepEqual(i.week.map((d) => d.state), ['missed', 'missed', 'missed', 'studied', 'frozen', 'studied', 'today']);
});
test('readiness weighs courses by length; in progress counts 30%', () => {
  const steps = [{ course: { id: 'a' }, weeks: 3 }, { course: { id: 'b' }, weeks: 1 }];
  const by = new Map([['a', { courseId: 'a', status: 'finished' }], ['b', { courseId: 'b', status: 'in_progress' }]]);
  assert.equal(S.readiness(steps, by), (3 + 0.3) / 4);
  assert.equal(S.readiness([], by), 0);
});
test('badges', () => {
  const b = S.qualifyingBadges([{ courseId: 'a', status: 'finished', certificateUrl: 'https://x' }], 7, [0.6], false);
  assert.deepEqual(b, ['first_start', 'first_finish', 'streak_3', 'streak_7', 'halfway', 'certificate']);
});
console.log(`${n} streak tests passed`);
