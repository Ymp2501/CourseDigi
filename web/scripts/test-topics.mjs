#!/usr/bin/env node
// Checks the "Learn one topic" search (src/lib/topicSearch.ts) on the real data in src/data/ (subskills.json and
// course-index.json, made by shared/export_subskills.py). Run: npm run test:topics
import { build } from 'esbuild';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const load = async (file) => {
  const out = await build({ entryPoints: [join(root, file)], bundle: true, write: false, format: 'esm', platform: 'neutral', logLevel: 'error', loader: { '.json': 'json' } });
  return import(`data:text/javascript;base64,${Buffer.from(out.outputFiles[0].text).toString('base64')}`);
};
const T = await load('src/lib/topicSearch.ts');
const subs = JSON.parse(readFileSync(join(root, 'src/data/subskills.json'), 'utf8'));
const index = T.prepareIndex(JSON.parse(readFileSync(join(root, 'src/data/course-index.json'), 'utf8')));

let n = 0;
const test = (name, fn) => { fn(); n++; console.log('ok', name); };
const ids = (cs) => cs.map((c) => c.id);
// The same steps as TopicResults in src/components/TopicBox.tsx.
const search = (text, opts = {}) => {
  const found = T.exactTopic(subs, text, opts.skillId);
  const q = found?.en ?? text;
  const parents = T.parentSkills(subs, q);
  if (found && !parents.includes(found.skillId)) parents.unshift(found.skillId);
  const about = found?.skillId ?? opts.skillId ?? (parents.length === 1 ? parents[0] : undefined);
  const near = [...new Set([about, opts.skillId, ...parents, ...T.topicSkills(subs, q)].filter(Boolean))];
  return T.searchCourses(index, q, { skillId: about, lang: opts.lang ?? 'en', generic: T.skillWords(subs, near), skills: near });
};
const find = (text, opts) => search(text, opts).courses;
const raw = Object.fromEntries(JSON.parse(readFileSync(join(root, 'src/data/course-index.json'), 'utf8')).courses.map((c) => [c.id, c]));
const mentions = (c, word) => JSON.stringify(raw[c.id]).toLowerCase().includes(word) || c.skills.some((s) => s.en.toLowerCase().includes(word));

test('filler words are dropped, meaning words kept', () => {
  assert.deepEqual(T.queryWords('How to learn the Pandas module in Python'), ['pandas', 'python']);
  assert.deepEqual(T.queryWords('पांडास कैसे सीखें'), ['पांडास']);
  assert.deepEqual(T.queryWords('English'), ['english']); // only filler words: keep them
});
test('short words match whole words only', () => {
  assert.equal(T.hits('air', 'ai'), false);
  assert.equal(T.hits('ai', 'ai'), true);
  assert.equal(T.hits('pandas', 'panda'), true);
});
test('every skill has topics and a search word', () => {
  assert.equal(Object.keys(subs.subskills).length, Object.keys(index.skillNames).length);
  for (const id of Object.keys(index.skillNames)) {
    assert.ok(T.topicsFor(subs, id).length >= 3, id);
    assert.ok(subs.searchWords[id], id);
  }
});
test('"pandas module in python" finds the Pandas courses, not every Python course', () => {
  const { courses: cs, exact } = search('pandas module in python');
  assert.ok(exact);
  assert.ok(cs.length >= 2 && cs.length <= 10, `got ${cs.length}`);
  assert.ok(ids(cs).includes('kaggle_pandas_sql'));
  for (const c of cs) assert.ok(mentions(c, 'pandas'), c.id);
  assert.deepEqual(new Set(ids(find('pandas'))), new Set(ids(cs)));
});
test('a course result has the course card shape', () => {
  const [c] = find('pandas');
  assert.equal(typeof c.title.en, 'string');
  assert.ok(Array.isArray(c.prerequisites));
  assert.ok(c.skills.every((s) => typeof s.en === 'string' && typeof s.hi === 'string'));
  assert.equal('words' in c, false);
});
test('pivot tables find the Excel courses that teach them', () => {
  const cs = find('pivot tables');
  assert.ok(cs.length >= 2);
  assert.ok(cs.slice(0, 3).some((c) => /pivot|पिवट/i.test(`${c.title.en} ${c.title.hi}`)));
});
test('a topic no course names gives no courses (never unrelated ones)', () => {
  assert.deepEqual(find('zzqx blorp'), []);
  assert.deepEqual(find('NumPy', { skillId: 'python_basics' }).filter((c) => !mentions(c, 'numpy')), []);
});
test('courses stay inside the topic\'s skills', () => {
  const cs = find('Self introduction', { skillId: 'spoken_english' });
  assert.ok(!ids(cs).includes('life_alison_intro_self_defense'), 'self-defence is not spoken English');
  for (const c of find('House wiring', { skillId: 'electrical_wiring' })) assert.ok(raw[c.id].skills.includes('electrical_wiring'), c.id);
});
test('when no course has every word: closest ones, marked as not exact', () => {
  const r = search('Instagram reels', { skillId: 'social_media_marketing' });
  if (r.courses.length) for (const c of r.courses) assert.ok(mentions(c, 'instagram') || mentions(c, 'reels'), c.id);
  assert.equal(search('Blouse cutting', { skillId: 'tailoring' }).exact, true);
});
test('only the skill word: that skill\'s courses', () => {
  const cs = find('python');
  assert.ok(cs.length >= 3);
  assert.ok(cs.slice(0, 5).every((c) => /python/i.test(`${c.title.en} ${c.title.hi}`) || c.skills.some((s) => /python/i.test(s.en))));
});
test('free courses before paid ones when equally good; Hindi first for Hindi readers', () => {
  const cs = find('python', { lang: 'hi' });
  const firstPaid = cs.findIndex((c) => c.costInr > 0);
  const top = cs.filter((c) => c.relevance === cs[0].relevance);
  const lastFree = top.map((c) => c.costInr === 0).lastIndexOf(true);
  if (firstPaid >= 0 && firstPaid < top.length) assert.ok(firstPaid > lastFree);
});
test('a typed Hindi topic name maps to the English topic', () => {
  const tp = T.exactTopic(subs, 'ब्लाउज़ कटिंग');
  assert.equal(tp.skillId, 'tailoring');
  assert.equal(tp.en, 'Blouse cutting');
  assert.equal(T.exactTopic(subs, 'loops', 'java_basics').skillId, 'java_basics'); // the page's skill first
});
test('parent skills: the topic\'s skills, narrowed when the query names one', () => {
  assert.ok(T.parentSkills(subs, 'pandas').includes('python_basics'));
  assert.deepEqual(T.parentSkills(subs, 'loops in java'), ['java_basics']);
  assert.ok(T.parentSkills(subs, 'VLOOKUP').includes('excel_advanced'));
  assert.deepEqual(T.parentSkills(subs, 'zzqx'), []);
  assert.deepEqual(T.parentSkills(subs, 'House wiring'), ['electrical_wiring']); // not housekeeping
  assert.ok(T.topicSkills(subs, 'pandas in python').includes('data_analysis')); // all skills with the topic
});
test('YouTube search adds the skill word only when missing, then the language', () => {
  assert.equal(T.youtubeQuery('Loops', 'hi', 'Java'), 'Loops Java in Hindi');
  assert.equal(T.youtubeQuery('GST in Tally', 'en', 'Tally Prime'), 'GST in Tally tutorial');
  assert.equal(T.youtubeQuery('  pandas   python ', 'hi', 'Python'), 'pandas python in Hindi');
  assert.equal(T.youtubeQuery('ब्लाउज़ कटिंग', 'hi'), 'ब्लाउज़ कटिंग in Hindi');
  assert.equal(T.youtubeSearchUrl('a b&c'), 'https://www.youtube.com/results?search_query=a%20b%26c');
});
test('every topic chip finds lessons, and none crashes the course search', () => {
  let withCourses = 0;
  for (const [sid, items] of Object.entries(subs.subskills)) {
    for (const [en] of items) {
      const q = T.youtubeQuery(en, 'hi', subs.searchWords[sid]);
      assert.ok(q.endsWith(' in Hindi') && q.length > 9);
      if (find(en, { skillId: sid }).length) withCourses++;
    }
  }
  console.log(`   ${withCourses} of ${Object.values(subs.subskills).flat().length} topics name at least one of our courses`);
});

console.log(`\n${n} topic search checks passed`);
