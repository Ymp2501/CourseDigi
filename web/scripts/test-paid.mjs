#!/usr/bin/env node
// Checks when the offline recommender lets a paid course beat a free one (src/api/mock/paid.ts, same rules as the
// back end's paid_edge) and that the mock roadmaps follow it. Run: npm run test:paid
import { build } from 'esbuild';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const load = async (file) => {
  const out = await build({ entryPoints: [join(root, file)], bundle: true, write: false, format: 'esm', platform: 'neutral', logLevel: 'error', loader: { '.json': 'json' } });
  return import(`data:text/javascript;base64,${Buffer.from(out.outputFiles[0].text).toString('base64')}`);
};
const { paidEdge, bestUpgrade, whyPaid } = await load('src/api/mock/paid.ts');
const { buildRoadmap } = await load('src/api/mock/engine.ts');

let n = 0;
const test = (name, fn) => { fn(); n++; console.log('ok', name); };
const cert = { en: 'Certificate', hi: 'सर्टिफ़िकेट' };
const course = (o = {}) => ({
  id: 'c', title: { en: 'C', hi: 'C' }, provider: 'P', url: 'https://x', costInr: 0, totalHours: 10, languages: ['hi', 'en'],
  device: 'phone', credential: cert, recognition: 'completion', prerequisites: [], skills: ['x'], ...o,
});
const free = course({ id: 'free' });
const paid = course({ id: 'paid', costInr: 900 });

test('better-recognised certificate wins', () => assert.equal(paidEdge({ ...paid, recognition: 'government' }, free, false), 'recognition'));
test('never a less recognised certificate', () => assert.equal(paidEdge(paid, { ...free, recognition: 'industry' }, true), null));
test('a certificate where the free one gives none', () => {
  assert.equal(paidEdge(paid, { ...free, credential: { en: 'No certificate', hi: '-' } }, false), 'adds_certificate');
});
test('Hindi for a Hindi learner, keeping the certificate', () => {
  const hi = { ...paid, languages: ['hi'] }, en = { ...free, languages: ['en'] };
  assert.equal(paidEdge(hi, en, true), 'hindi');
  assert.equal(paidEdge({ ...hi, credential: { en: 'No certificate', hi: '-' } }, en, true), null);
});
test('equally good paid course does not win (owner switched rule 4 off, 2026-10-22)', () => {
  assert.equal(paidEdge(paid, free, false), null);
});
test('far more work never wins', () => assert.equal(bestUpgrade([{ ...paid, totalHours: 200, recognition: 'government' }], free, false, () => 0), undefined));
test('strongest reason first', () => {
  const noCert = { ...free, credential: { en: 'No certificate', hi: '-' } };
  // 'a' only adds a certificate; 'b' has a better-recognised one: b wins even though a comes first in the order
  const up = bestUpgrade([{ ...paid, id: 'a' }, { ...paid, id: 'b', recognition: 'government' }], noCert, false, (c) => (c.id === 'a' ? 0 : 1));
  assert.equal(up.p.id, 'b');
  assert.equal(up.edge, 'recognition');
  assert.match(whyPaid(up.edge, up.p, noCert).en, /trusted more/);
});
test('mock roadmap: no paid course at ₹0, totals stay within the budget', () => {
  const a = { qualification: 'graduate', subject: 'commerce', skills: [], english: 'medium', device: 'own_computer', cityId: 'lucknow', relocation: 'city', hours: '5to10', interests: [] };
  for (const budget of ['0', '500', '2000', '5000', '20000', 'more']) {
    const r = buildRoadmap({ ...a, budget });
    const cap = budget === 'more' ? Infinity : Number(budget);
    assert.ok(r.totalCostInr <= cap, `budget ${budget}: spent ${r.totalCostInr}`);
    for (const s of r.steps) if (s.course.costInr > 0) assert.ok(s.course.whyPaid, `paid ${s.course.id} explains why`);
  }
});
console.log(`${n} paid-course tests passed`);
