// Study streaks, freezes, job-readiness and badges: pure functions over the on-device study log (no storage, no
// React), so they can be tested on their own (scripts/test-streak.mjs).
//
// Daily streak with freezes:
//  - Tapping "I studied today" (or updating a course) logs today's date (the phone's local date).
//  - The streak is the number of study days in the unbroken run that ends today or yesterday.
//  - A freeze covers one missed day. Everyone starts with 1, earns 1 more for every 7 study days, and can hold 2.
//  - Freezes are used automatically when the learner comes back: if the days missed since the last study day can
//    all be covered by the freezes they have, those days are marked frozen and the streak carries on.
//    Otherwise the streak starts again from 1.
import type { BadgeId, CourseProgress, RoadmapStep, StudyLog } from '../api/types';

export const MAX_FREEZES = 2;
const START_FREEZES = 1;
const EARN_EVERY = 7;

export const emptyLog = (): StudyLog => ({ days: [], frozen: [], badges: [] });

/** "YYYY-MM-DD" for a date in the phone's own time zone. */
export function dayKey(d = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}
export function addDays(key: string, n: number): string {
  const [y, m, d] = key.split('-').map(Number);
  return dayKey(new Date(y, m - 1, d + n));
}
const daysBetween = (a: string, b: string) => {
  const [y1, m1, d1] = a.split('-').map(Number), [y2, m2, d2] = b.split('-').map(Number);
  return Math.round((Date.UTC(y2, m2 - 1, d2) - Date.UTC(y1, m1 - 1, d1)) / 86400000);
};

/** Freezes in hand now: replay the log in date order (earn one per 7 study days, spend one per frozen day). */
export function freezesLeft(log: StudyLog): number {
  const events = [...log.days.map((k) => [k, 1] as const), ...log.frozen.map((k) => [k, -1] as const)].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  let bank = START_FREEZES, studied = 0;
  for (const [, kind] of events) {
    if (kind === 1) {
      studied++;
      if (studied % EARN_EVERY === 0) bank = Math.min(MAX_FREEZES, bank + 1);
    } else bank = Math.max(0, bank - 1);
  }
  return bank;
}

const lastCovered = (log: StudyLog): string | undefined => [...log.days, ...log.frozen].sort().pop();

/** Records a study day (today by default). Uses freezes for the days missed since the last one, if it can. */
export function logStudy(log: StudyLog, today = dayKey()): StudyLog {
  if (log.days.includes(today)) return log;
  const next: StudyLog = { ...log, days: [...log.days, today].sort(), frozen: [...log.frozen] };
  const last = lastCovered(log);
  if (last && last < today) {
    const missed = daysBetween(last, today) - 1;
    if (missed > 0 && missed <= freezesLeft(log)) for (let i = 1; i <= missed; i++) next.frozen.push(addDays(last, i));
  }
  next.frozen.sort();
  // keep the log small: about 14 months is plenty for streaks and the best streak
  const cutoff = addDays(today, -430);
  next.days = next.days.filter((k) => k >= cutoff);
  next.frozen = next.frozen.filter((k) => k >= cutoff);
  return next;
}

export type StreakStatus = 'done' | 'pending' | 'saved' | 'broken' | 'none';
export type DayState = 'studied' | 'frozen' | 'missed' | 'today';
export interface StreakInfo {
  current: number;
  best: number;
  status: StreakStatus;
  /** How many freezes coming back today would use (status "saved"). */
  willUse: number;
  freezes: number;
  week: { key: string; state: DayState }[];
}

/** Study days in the covered run that ends on `end` (frozen days keep it going but don't add to it). */
function runEndingAt(covered: Set<string>, studied: Set<string>, end: string): number {
  let n = 0;
  for (let k = end; covered.has(k); k = addDays(k, -1)) if (studied.has(k)) n++;
  return n;
}

export function streakInfo(log: StudyLog, today = dayKey()): StreakInfo {
  const studied = new Set(log.days), covered = new Set([...log.days, ...log.frozen]);
  const freezes = freezesLeft(log);
  const yesterday = addDays(today, -1);
  let current = 0, status: StreakStatus = 'none', willUse = 0;
  if (studied.has(today)) {
    current = runEndingAt(covered, studied, today);
    status = 'done';
  } else if (covered.has(yesterday)) {
    current = runEndingAt(covered, studied, yesterday);
    status = 'pending';
  } else {
    const last = lastCovered(log);
    if (last) {
      const missed = daysBetween(last, today) - 1;
      if (missed <= freezes) {
        current = runEndingAt(covered, studied, last);
        status = 'saved';
        willUse = missed;
      } else status = 'broken';
    }
  }
  // best: the longest run anywhere in the log
  let best = current;
  const keys = [...covered].sort();
  let run = 0, prev = '';
  for (const k of keys) {
    run = prev && addDays(prev, 1) === k ? run : 0;
    if (studied.has(k)) run++;
    best = Math.max(best, run);
    prev = k;
  }
  const week = Array.from({ length: 7 }, (_, i) => {
    const key = addDays(today, i - 6);
    const state: DayState = studied.has(key) ? 'studied' : log.frozen.includes(key) ? 'frozen' : key === today ? 'today' : 'missed';
    return { key, state };
  });
  return { current, best, status, willUse, freezes, week };
}

// ---- job-readiness ----

/** 0…1: how far through a roadmap the learner is. Courses weigh by their length; one in progress counts 30%. */
export function readiness(steps: RoadmapStep[], byId: Map<string, CourseProgress>): number {
  let total = 0, done = 0;
  for (const s of steps) {
    const w = Math.max(1, s.weeks || 1), st = byId.get(s.course.id)?.status;
    total += w;
    done += st === 'finished' ? w : st === 'in_progress' ? w * 0.3 : 0;
  }
  return total ? done / total : 0;
}

// ---- badges ----

export const BADGES: BadgeId[] = ['first_start', 'first_finish', 'streak_3', 'streak_7', 'streak_30', 'halfway', 'plan_done', 'certificate'];

/** Every badge the learner qualifies for right now (already-earned ones included). */
export function qualifyingBadges(courses: CourseProgress[], best: number, readinessByPlan: number[], planDone: boolean): BadgeId[] {
  const out: BadgeId[] = [];
  if (courses.some((c) => c.status === 'in_progress' || c.status === 'finished')) out.push('first_start');
  if (courses.some((c) => c.status === 'finished')) out.push('first_finish');
  if (best >= 3) out.push('streak_3');
  if (best >= 7) out.push('streak_7');
  if (best >= 30) out.push('streak_30');
  if (readinessByPlan.some((r) => r >= 0.5)) out.push('halfway');
  if (planDone) out.push('plan_done');
  if (courses.some((c) => !!c.certificateUrl)) out.push('certificate');
  return out;
}
