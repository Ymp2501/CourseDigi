// ON-DEVICE DATA STORE — the only place that reads or writes the learner's data.
//
// There are no server accounts. "Create my account" means: save a profile in THIS browser.
//  - Adult (18+):  localStorage["cd.profile.v2"] = { profile, progress }. Stays until the learner
//                  deletes it (Settings → Delete) or clears the browser's data. Not on any server,
//                  so it cannot be recovered on another phone.
//  - Guest (<18):  sessionStorage["cd.guest.v2"] = { profile } for the current tab only (gone when the
//                  tab closes). If sessionStorage is blocked it lives in memory (gone on reload).
//                  Progress and outcome are never stored for guests.
// A profile holds several PLANS (job plans and "learn a skill" plans); course progress is shared by all
// of them. The shape and the v1 → v2 migration live in ./plan-utils.ts (tested by scripts/test-migration.mjs).
// Old v1 data ("cd.profile.v1" / "cd.guest.v1") is read once, upgraded, written under the v2 key, and the
// v1 key removed only after that write succeeded (so nothing is lost if the browser refuses to save).
// Every storage access is wrapped in try/catch: storage can throw in private mode, when the
// user blocked site data, or when it is full. Adult writes that fail throw ApiError('storage'),
// which the UI explains ("your browser isn't letting us save — you can continue as guest").
import {
  ApiError, type Answers, type CheckinAnswer, type CourseProgress, type CourseStatus, type JobPlan, type LocalData, type Outcome,
  type Plan, type Profile, type ProgressData, type SkillAnswers, type SkillPlan, type StopReason, type Bilingual, type BadgeId,
} from './types';
import { isHttpUrl } from '../lib/validate';
import { emptyLog, logStudy as addStudyDay } from '../lib/streak';
import { SCHEMA_VERSION, currentJobPlan, migrateDoc, newPlanId } from './plan-utils';

export const PROFILE_KEY = 'cd.profile.v2';
export const GUEST_KEY = 'cd.guest.v2';
const LEGACY_PROFILE_KEY = 'cd.profile.v1';
const LEGACY_GUEST_KEY = 'cd.guest.v1';
/** Keys written by the old sign-in version of the app (sessionStorage); removed on start-up. */
const LEGACY_SESSION_KEYS = ['cd.session', 'cd.draft', 'cd.mockdb'];

type Area = 'local' | 'session';
const storage = (a: Area): Storage => (a === 'local' ? window.localStorage : window.sessionStorage);

function readRaw(a: Area, key: string): string | null {
  try {
    return storage(a).getItem(key);
  } catch {
    throw new ApiError('storage');
  }
}
function writeRaw(a: Area, key: string, value: string | null): void {
  try {
    if (value === null) storage(a).removeItem(key);
    else storage(a).setItem(key, value);
  } catch {
    throw new ApiError('storage');
  }
}
const quiet = (fn: () => void) => {
  try {
    fn();
  } catch {
    /* best effort */
  }
};

/** Can this browser save data that survives closing the tab? (Writes and removes a test key.) */
export function canSaveLocally(): boolean {
  try {
    writeRaw('local', 'cd.test', '1');
    writeRaw('local', 'cd.test', null);
    return true;
  } catch {
    return false;
  }
}

/** Budget bands changed on 2026-10-06 (0 / 2,000 / 5,000 / 10,000 / more): the old "up to ₹1,000" becomes "up to ₹2,000". */
function upgradeBudgets(doc: LocalData | null): LocalData | null {
  for (const plan of doc?.profile.plans ?? []) {
    const ans = plan.answers as { budget?: string };
    if (ans.budget === '1000') ans.budget = '2000';
  }
  return doc;
}

/** Reads the v2 key, else the v1 key (upgraded, then moved to v2 when the browser lets us). Throws if storage is blocked. */
function readDoc(a: Area, key: string, legacyKey: string): LocalData | null {
  const now = upgradeBudgets(migrateDoc(readRaw(a, key)));
  if (now) return now;
  const old = upgradeBudgets(migrateDoc(readRaw(a, legacyKey)));
  if (!old) return null;
  quiet(() => {
    writeRaw(a, key, JSON.stringify(a === 'local' ? old : { profile: old.profile }));
    writeRaw(a, legacyKey, null);
  });
  return old;
}

// ---------- the active profile ----------

let memoryGuest: LocalData | null = null; // used only when sessionStorage is blocked

export type Active =
  | { kind: 'adult'; data: LocalData }
  | { kind: 'guest'; data: LocalData }
  /** storageBlocked: the browser refused to even read localStorage. */
  | { kind: 'none'; storageBlocked: boolean };

let legacyCleaned = false;

/** What is on this device right now. Never throws. */
export function loadActive(): Active {
  if (!legacyCleaned) {
    legacyCleaned = true;
    for (const k of LEGACY_SESSION_KEYS) quiet(() => writeRaw('session', k, null));
  }
  let storageBlocked = false;
  try {
    const adult = readDoc('local', PROFILE_KEY, LEGACY_PROFILE_KEY);
    if (adult) return { kind: 'adult', data: { ...adult, profile: { ...adult.profile, isGuest: false } } };
  } catch {
    storageBlocked = true;
  }
  let guest = memoryGuest;
  quiet(() => {
    guest = readDoc('session', GUEST_KEY, LEGACY_GUEST_KEY) ?? memoryGuest;
  });
  if (guest) return { kind: 'guest', data: { profile: { ...guest.profile, isGuest: true }, progress: { courses: [] } } };
  return { kind: 'none', storageBlocked };
}

function newProfile(yearOfBirth: number, isGuest: boolean): Profile {
  return { schemaVersion: SCHEMA_VERSION, isGuest, yearOfBirth, plans: [], createdAt: new Date().toISOString() };
}

// Listeners told after every successful save of the adult profile (online accounts sync it: lib/cloud.ts).
const savedListeners = new Set<(d: LocalData) => void>();
export function onAdultSaved(fn: (d: LocalData) => void): () => void {
  savedListeners.add(fn);
  return () => void savedListeners.delete(fn);
}

function saveAdult(data: LocalData, notify = true): void {
  writeRaw('local', PROFILE_KEY, JSON.stringify(data));
  if (notify) savedListeners.forEach((fn) => quiet(() => fn(data)));
}

/** Replaces this device's profile with `data` (after merging with an online account). Throws ApiError('storage'). */
export function replaceAdultDoc(data: LocalData): void {
  clearGuest();
  saveAdult({ ...data, profile: { ...data.profile, isGuest: false } }, false);
}

function saveGuest(data: LocalData): void {
  // Guests never keep progress. Try the tab's sessionStorage; if blocked, memory only.
  const doc: LocalData = { profile: data.profile, progress: { courses: [] } };
  memoryGuest = doc;
  quiet(() => writeRaw('session', GUEST_KEY, JSON.stringify({ profile: doc.profile })));
}

/** Saves a new profile on this device (any age, after the privacy notice). Throws ApiError('storage') if the browser won't save. */
export function createProfile(yearOfBirth: number): Profile {
  const data: LocalData = { profile: newProfile(yearOfBirth, false), progress: { courses: [] } };
  saveAdult(data);
  clearGuest();
  return data.profile;
}

/** Guest (the browser won't save): a profile for this tab only. Works even when storage is blocked. */
export function startGuest(yearOfBirth: number): Profile {
  const profile = newProfile(yearOfBirth, true);
  saveGuest({ profile, progress: { courses: [] } });
  return profile;
}

function current(): { kind: 'adult' | 'guest'; data: LocalData } {
  const a = loadActive();
  if (a.kind === 'none') throw new ApiError(a.storageBlocked ? 'storage' : 'not_found');
  return a;
}

function update(fn: (d: LocalData) => void): LocalData {
  const { kind, data } = current();
  fn(data);
  if (kind === 'adult') saveAdult(data);
  else saveGuest(data);
  return data;
}

// ---------- plans ----------

const now = () => new Date().toISOString();
const findPlan = (d: LocalData, id: string): Plan => {
  const p = d.profile.plans.find((x) => x.id === id);
  if (!p) throw new ApiError('not_found');
  return p;
};

/** The job plan to write to: `planId` if given, else "my job plan"; creates one when there is none yet. */
function jobPlanFor(d: LocalData, planId?: string): JobPlan {
  if (planId) {
    const p = findPlan(d, planId);
    if (p.kind !== 'job') throw new ApiError('validation');
    return p;
  }
  let p = currentJobPlan(d.profile);
  if (!p) {
    p = { id: newPlanId(d.profile.plans), kind: 'job', title: '', createdAt: now(), answers: {} };
    d.profile.plans.push(p);
  }
  return p;
}

/** Saves a job plan's answers (makes the first job plan if needed). Returns the profile and that plan's id. */
export function saveAnswers(answers: Answers, planId?: string): { profile: Profile; planId: string } {
  let id = '';
  const d = update((d) => {
    const p = jobPlanFor(d, planId);
    p.answers = answers;
    p.updatedAt = now();
    d.profile.lastPlanId = id = p.id;
  });
  return { profile: d.profile, planId: id };
}

export const selectRole = (roleId: string, planId?: string): Profile =>
  update((d) => void (jobPlanFor(d, planId).selectedRoleId = roleId)).profile;

export type NewPlan =
  | { kind: 'job'; answers?: Answers }
  | { kind: 'skill'; skillId: string; skillLabel?: Bilingual; answers: SkillAnswers };

/** Adds a plan and makes it the current one. */
export function createPlan(input: NewPlan): { profile: Profile; plan: Plan } {
  let plan!: Plan;
  const d = update((d) => {
    const base = { id: newPlanId(d.profile.plans), title: '', createdAt: now() };
    plan = input.kind === 'job'
      ? { ...base, kind: 'job', answers: input.answers ?? {} }
      : { ...base, kind: 'skill', skillId: input.skillId, ...(input.skillLabel ? { skillLabel: input.skillLabel } : {}), answers: input.answers };
    d.profile.plans.push(plan);
    d.profile.lastPlanId = plan.id;
  });
  return { profile: d.profile, plan };
}

export const saveSkillAnswers = (planId: string, answers: SkillAnswers): Profile =>
  update((d) => {
    const p = findPlan(d, planId);
    if (p.kind !== 'skill') throw new ApiError('validation');
    (p as SkillPlan).answers = answers;
    p.updatedAt = now();
    d.profile.lastPlanId = p.id;
  }).profile;

export const renamePlan = (planId: string, title: string): Profile =>
  update((d) => void (findPlan(d, planId).title = title.trim().slice(0, 60))).profile;

/** Removes a plan. Course progress is kept (it is shared by every plan). */
export const deletePlan = (planId: string): Profile =>
  update((d) => {
    d.profile.plans = d.profile.plans.filter((p) => p.id !== planId);
    if (d.profile.lastPlanId === planId) delete d.profile.lastPlanId;
  }).profile;

/** Remembers which plan was opened last (for #/roadmap). */
export const openPlan = (planId: string): Profile =>
  update((d) => {
    findPlan(d, planId);
    d.profile.lastPlanId = planId;
  }).profile;

// ---------- progress + outcome (adults only) ----------

function updateAdult(fn: (p: ProgressData) => void): ProgressData {
  const { kind, data } = current();
  if (kind !== 'adult') throw new ApiError('validation'); // guests: nothing is saved
  fn(data.progress);
  saveAdult(data);
  return data.progress;
}

function upsertCourse(p: ProgressData, courseId: string): CourseProgress {
  let c = p.courses.find((x) => x.courseId === courseId);
  if (!c) {
    c = { courseId, status: 'not_started' };
    p.courses.push(c);
  }
  return c;
}

export function getProgress(): ProgressData {
  const { kind, data } = current();
  return kind === 'adult' ? data.progress : { courses: [] };
}

/** Today counts as a study day (streaks). Updating a course also counts, unless it was to stop or reset it. */
const studied = (p: ProgressData) => void (p.study = addStudyDay(p.study ?? emptyLog()));

export const updateCourseStatus = (courseId: string, status: CourseStatus, stopReason?: StopReason) =>
  updateAdult((p) => {
    const c = upsertCourse(p, courseId);
    c.status = status;
    c.stopReason = status === 'stopped' ? stopReason : undefined;
    if (status === 'in_progress' || status === 'finished') studied(p);
  });

export const submitWeeklyCheckin = (courseId: string, answer: CheckinAnswer, stopReason?: StopReason) =>
  updateAdult((p) => {
    const c = upsertCourse(p, courseId);
    c.status = answer === 'finished' ? 'finished' : answer === 'stopped' ? 'stopped' : 'in_progress';
    c.stopReason = answer === 'stopped' ? stopReason : undefined;
    c.lastCheckinAt = new Date().toISOString();
    if (answer !== 'stopped') studied(p);
  });

/** "I studied today". */
export const logStudyToday = () => updateAdult(studied);

/** Saves badges not yet earned (with today's date); returns the progress and which ones are new. */
export function awardBadges(ids: BadgeId[]): { progress: ProgressData; added: BadgeId[] } {
  let added: BadgeId[] = [];
  const progress = updateAdult((p) => {
    const log = (p.study ??= emptyLog());
    added = ids.filter((id) => !log.badges.some((b) => b.id === id));
    const at = new Date().toISOString();
    log.badges.push(...added.map((id) => ({ id, at })));
  });
  return { progress, added };
}

export const submitCertificate = (courseId: string, url: string) =>
  updateAdult((p) => {
    if (!isHttpUrl(url)) throw new ApiError('validation');
    upsertCourse(p, courseId).certificateUrl = url.trim();
  });

export function submitOutcome(outcome: Outcome): Outcome {
  const saved = { ...outcome, submittedAt: new Date().toISOString() };
  updateAdult((p) => void (p.outcome = saved));
  return saved;
}

// ---------- your data ----------

/** Everything stored for the active adult profile (a copy). */
export function getMyData(): LocalData {
  const { data } = current();
  return JSON.parse(JSON.stringify(data)) as LocalData;
}

function clearGuest(): void {
  memoryGuest = null;
  quiet(() => writeRaw('session', GUEST_KEY, null));
  quiet(() => writeRaw('session', LEGACY_GUEST_KEY, null));
}

/**
 * Deletes everything this app stored about the learner on this device (profile, answers,
 * progress, outcome, guest data). The language choice ("cd.lang") is kept: it is not personal.
 * Throws ApiError('storage') if localStorage refused the delete.
 */
export function eraseAll(): void {
  clearGuest();
  let failed = false;
  for (const key of [PROFILE_KEY, LEGACY_PROFILE_KEY]) {
    try {
      writeRaw('local', key, null);
    } catch {
      // If we could not even read it, there is nothing of ours there to delete.
      try {
        failed ||= readRaw('local', key) !== null;
      } catch {
        /* unreadable = nothing to delete */
      }
    }
  }
  if (failed) throw new ApiError('storage');
}
