// "Learn one topic": find a small topic ("Pandas", "VLOOKUP", "blouse cutting") in our own course list and make the
// free YouTube lesson searches for it. Data from shared/ (shared/export_subskills.py):
//   src/data/subskills.json     topics per skill + one search word per skill
//   src/data/course-index.json  every recommendable course, with the words we search in
// Both are loaded only when the topic box is used, so pages stay small. The same files serve the mock site and the
// real back end. Pure functions here (tested by scripts/test-topics.mjs); the box itself is components/TopicBox.tsx.
import type { Bilingual, Course, FieldCourse, Lang } from '../api/types';
import { normText } from './text';

export interface SubskillData {
  subskills: Record<string, [string, string][]>;
  searchWords: Record<string, string>;
}
export interface IndexCourse extends Omit<Course, 'skills' | 'prerequisites'> {
  skills: string[];
  /** Distinct words of our notes about the course (English). */
  words?: string;
}
export interface CourseIndex {
  skills: Record<string, [string, string]>;
  courses: IndexCourse[];
}
/** One topic of one skill. `en` is what we search with; `label` is shown. */
export interface Topic {
  skillId: string;
  en: string;
  label: Bilingual;
}

// ---------- loading (once per visit; a failed load is tried again next time) ----------

let subP: Promise<SubskillData> | undefined;
let idxP: Promise<PreparedIndex> | undefined;

export function loadSubskills(): Promise<SubskillData> {
  subP ??= import('../data/subskills.json').then((m) => m.default as unknown as SubskillData).catch((e: unknown) => {
    subP = undefined;
    throw e;
  });
  return subP;
}

export function loadCourseIndex(): Promise<PreparedIndex> {
  idxP ??= import('../data/course-index.json').then((m) => prepareIndex(m.default as unknown as CourseIndex)).catch((e: unknown) => {
    idxP = undefined;
    throw e;
  });
  return idxP;
}

// ---------- words ----------

/** Words that say nothing about the topic itself ("how to learn pandas in hindi" → pandas). */
const STOP = new Set([
  'a', 'an', 'the', 'in', 'on', 'of', 'for', 'to', 'and', 'or', 'with', 'by', 'at', 'from', 'how', 'what', 'is', 'are',
  'i', 'me', 'my', 'want', 'need', 'learn', 'learning', 'study', 'teach', 'about', 'full', 'complete', 'course', 'courses',
  'class', 'classes', 'tutorial', 'tutorials', 'lesson', 'lessons', 'video', 'videos', 'free', 'online', 'module',
  'modules', 'library', 'basic', 'basics', 'beginner', 'beginners', 'step', 'steps', 'hindi', 'english', 'using', 'use',
  'में', 'का', 'की', 'के', 'को', 'और', 'से', 'पर', 'सीखें', 'सीखना', 'सीखो', 'कैसे', 'क्या', 'है', 'हैं', 'हिंदी', 'हिन्दी',
  'अंग्रेजी', 'कोर्स', 'वीडियो', 'मुझे', 'चाहिए',
]);
const WORD = /[\p{L}\p{M}\p{N}]+/gu;

/** All words of a text, lower case, without nukta. */
export const words = (s: string): string[] => normText(s).match(WORD) ?? [];

/** The words of a query that carry meaning. If every word is a filler word ("English"), keep them all. */
export function queryWords(s: string): string[] {
  const all = words(s);
  const kept = all.filter((w) => !STOP.has(w));
  return [...new Set(kept.length ? kept : all)];
}

/** Does a word of the text match a query word? Short query words must match whole words ("ai" ≠ "air"); longer
 *  ones may be the start of a word ("pivot" → "pivot", "panda" → "pandas"). */
export const hits = (word: string, q: string): boolean => (q.length >= 3 ? word.startsWith(q) : word === q);
const hitsAny = (text: string[], q: string) => text.some((w) => hits(w, q));

// ---------- topics ----------

/** A skill's topics, in the current data order. */
export function topicsFor(data: SubskillData, skillId: string): Topic[] {
  return (data.subskills[skillId] ?? []).map(([en, hi]) => ({ skillId, en, label: { en, hi } }));
}

/** The topic whose English or Hindi name is exactly this text (so a tapped or retyped chip searches in English). */
export function exactTopic(data: SubskillData, text: string, preferSkill?: string): Topic | undefined {
  const t = normText(text);
  if (!t) return undefined;
  let found: Topic | undefined;
  for (const [skillId, items] of Object.entries(data.subskills)) {
    for (const [en, hi] of items) {
      if (normText(en) === t || normText(hi) === t) {
        const topic = { skillId, en, label: { en, hi } };
        if (skillId === preferSkill) return topic;
        found ??= topic;
      }
    }
  }
  return found;
}

/**
 * The skills a topic belongs to, best first: skills with a topic whose words all appear in the query (or the other
 * way round), or whose search word is in the query. If the query also names a skill ("loops in java"), only the
 * skills it names are kept.
 */
export function parentSkills(data: SubskillData, query: string): string[] {
  return skillsFor(data, query, true);
}

/** Every skill with a topic like this query (not narrowed to the skill the query names): where to look for courses. */
export function topicSkills(data: SubskillData, query: string): string[] {
  return skillsFor(data, query, false);
}

function skillsFor(data: SubskillData, query: string, narrow: boolean): string[] {
  const q = queryWords(query);
  if (!q.length) return [];
  const named = (sid: string) => {
    const sw = queryWords(data.searchWords[sid] ?? '');
    return sw.length > 0 && sw.every((w) => q.some((x) => hits(x, w)));
  };
  const out: string[] = [];
  for (const [sid, items] of Object.entries(data.subskills)) {
    const viaTopic = items.some(([en, hi]) => {
      const t = [...queryWords(en), ...queryWords(hi)];
      const tEn = queryWords(en);
      return (q.every((x) => hitsAny(t, x))) || (tEn.length > 0 && tEn.every((w) => q.some((x) => hits(w, x) || hits(x, w))));
    });
    if (viaTopic || named(sid)) out.push(sid);
  }
  const naming = narrow ? out.filter(named) : [];
  return naming.length ? naming : out;
}

/** The words that only name these skills (their search words), for searchCourses' `generic`. */
export const skillWords = (data: SubskillData, skillIds: string[]): string[] =>
  [...new Set(skillIds.flatMap((id) => queryWords(data.searchWords[id] ?? '')))];

// ---------- courses ----------

interface Row {
  course: IndexCourse;
  title: string[];
  skill: string[];
  notes: string[];
}
export interface PreparedIndex {
  skillNames: Record<string, Bilingual>;
  rows: Row[];
}

export function prepareIndex(idx: CourseIndex): PreparedIndex {
  const skillNames: Record<string, Bilingual> = {};
  for (const [id, [en, hi]] of Object.entries(idx.skills)) skillNames[id] = { en, hi };
  const rows = idx.courses.map((course) => ({
    course,
    title: words(`${course.title.en} ${course.title.hi} ${course.provider}`),
    skill: course.skills.flatMap((s) => (skillNames[s] ? words(`${skillNames[s].en} ${skillNames[s].hi}`) : [])),
    notes: (course.words ?? '').split(' ').filter(Boolean),
  }));
  return { skillNames, rows };
}

/** How well a course matches one query word: 3 in its title or provider, 2 in its skills' names, 1 in our notes. */
function level(r: Row, q: string): number {
  if (hitsAny(r.title, q)) return 3;
  if (hitsAny(r.skill, q)) return 2;
  if (hitsAny(r.notes, q)) return 1;
  return 0;
}

/**
 * Our courses for a topic, best first.
 *  - Topic words: the query's words except those that only name the skill (`generic`: "python" in "pandas in
 *    python"), unless that is all it has.
 *  - `skills` (the topic's skills, if known): only courses that teach one of them, so "Self introduction" in spoken
 *    English never brings up "Introduction to Self-Defense".
 *  - A course must have every topic word (in its title, its skills' names or our notes about it). If none has them
 *    all, it must have the rarest topic word any of them has. No course has it → no result, never unrelated courses.
 * Order: how well it matches (title 3, skill names 2, notes 1 per word), then the skill being learnt, then free, then
 * Hindi (for a Hindi reader), then shorter. `exact`: every course has all the topic words (false: only part of them).
 */
export function searchCourses(
  p: PreparedIndex,
  query: string,
  opts: { skillId?: string; lang: Lang; generic?: string[]; skills?: string[] },
): { courses: FieldCourse[]; exact: boolean } {
  const q = queryWords(query);
  if (!q.length) return { courses: [], exact: true };
  const generic = opts.generic ?? [];
  const isGeneric = (w: string) => generic.some((g) => hits(w, g) || hits(g, w));
  const topicIdx = q.map((w, i) => (isGeneric(w) ? -1 : i)).filter((i) => i >= 0);
  const want = topicIdx.length ? topicIdx : q.map((_, i) => i);
  const within = opts.skills?.length ? new Set(opts.skills) : undefined;
  const rows = p.rows
    .filter((r) => !within || r.course.skills.some((s) => within.has(s)))
    .map((r) => ({ r, l: q.map((w) => level(r, w)) }));
  let picked = rows.filter(({ l }) => want.every((i) => l[i] > 0));
  const exact = picked.length > 0 || want.length < 2;
  if (!picked.length) {
    let key = -1;
    let keyCount = Infinity;
    for (const i of want) {
      const n = rows.reduce((sum, { l }) => sum + (l[i] > 0 ? 1 : 0), 0);
      if (n > 0 && n < keyCount) {
        key = i;
        keyCount = n;
      }
    }
    picked = key < 0 ? [] : rows.filter(({ l }) => l[key] > 0);
  }
  const scored = picked.map(({ r, l }) => ({
    r,
    score: l.reduce((a, b) => a + b, 0),
    own: opts.skillId && r.course.skills.includes(opts.skillId) ? 1 : 0,
  }));
  const hindi = (c: IndexCourse) => (opts.lang === 'hi' && c.languages.includes('hi') ? 1 : 0);
  scored.sort(
    (a, b) =>
      b.score - a.score ||
      b.own - a.own ||
      Number(a.r.course.costInr > 0) - Number(b.r.course.costInr > 0) ||
      hindi(b.r.course) - hindi(a.r.course) ||
      a.r.course.totalHours - b.r.course.totalHours ||
      a.r.course.id.localeCompare(b.r.course.id),
  );
  return { courses: scored.map(({ r, score }) => toFieldCourse(r.course, p.skillNames, score)), exact: exact || !scored.length };
}

function toFieldCourse(c: IndexCourse, names: Record<string, Bilingual>, relevance: number): FieldCourse {
  const { words: _notes, skills, ...rest } = c;
  void _notes;
  return { ...rest, prerequisites: [], relevance, skills: skills.flatMap((s) => (names[s] ? [names[s]] : [])) };
}

// ---------- YouTube ----------

/**
 * The YouTube search for a topic: the topic, the skill's search word unless the topic already has one of its words
 * ("Loops" on the Java page → "Loops Java"), then "in Hindi" or "tutorial".
 */
export function youtubeQuery(text: string, lang: 'hi' | 'en', skillWord?: string): string {
  let q = text.trim().replace(/\s+/g, ' ');
  const have = words(q);
  if (skillWord && !queryWords(skillWord).some((w) => have.some((h) => hits(h, w) || hits(w, h)))) q += ` ${skillWord}`;
  return `${q} ${lang === 'hi' ? 'in Hindi' : 'tutorial'}`;
}

export const youtubeSearchUrl = (q: string) => `https://www.youtube.com/results?search_query=${encodeURIComponent(q)}`;
