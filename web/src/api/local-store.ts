// ON-DEVICE DATA STORE — the only place that reads or writes the learner's data.
//
// There are no server accounts. "Create my account" means: save a profile in THIS browser.
//  - Adult (18+):  localStorage["cd.profile.v1"] = { profile, progress }. Stays until the learner
//                  deletes it (Settings → Delete) or clears the browser's data. Not on any server,
//                  so it cannot be recovered on another phone.
//  - Guest (<18):  sessionStorage["cd.guest.v1"] = { profile } for the current tab only (gone when the
//                  tab closes). If sessionStorage is blocked it lives in memory (gone on reload).
//                  Progress and outcome are never stored for guests.
// Every storage access is wrapped in try/catch: storage can throw in private mode, when the
// user blocked site data, or when it is full. Adult writes that fail throw ApiError('storage'),
// which the UI explains ("your browser isn't letting us save — you can continue as guest").
//
// To change the stored shape: bump SCHEMA_VERSION, add a step to MIGRATIONS, keep the key
// (or move to "cd.profile.v2" and read the old key once in loadAdult()).
import { ApiError, type Answers, type CheckinAnswer, type CourseProgress, type CourseStatus, type LocalData, type Outcome, type Profile, type ProgressData, type StopReason } from './types';
import { isHttpUrl } from '../lib/validate';

export const PROFILE_KEY = 'cd.profile.v1';
export const GUEST_KEY = 'cd.guest.v1';
export const SCHEMA_VERSION = 1;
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

// ---------- schema + migrations ----------

/** Each entry upgrades a document from version `from` to `from + 1`. Empty while only v1 exists. */
const MIGRATIONS: Record<number, (doc: Record<string, unknown>) => Record<string, unknown>> = {};

const isObj = (x: unknown): x is Record<string, unknown> => !!x && typeof x === 'object' && !Array.isArray(x);

/** Parses and upgrades a stored document. Returns null if it is unreadable or from a newer app. */
function migrate(raw: string | null): LocalData | null {
  if (!raw) return null;
  let doc: unknown;
  try {
    doc = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!isObj(doc) || !isObj(doc.profile)) return null;
  let v = Number(doc.profile.schemaVersion);
  while (v < SCHEMA_VERSION && MIGRATIONS[v]) {
    doc = MIGRATIONS[v](doc as Record<string, unknown>);
    v += 1;
  }
  if (v !== SCHEMA_VERSION || !isObj(doc)) return null;
  const p = doc.profile as Profile;
  if (typeof p.yearOfBirth !== 'number' || !isObj(p.answers)) return null;
  const progress = isObj(doc.progress) && Array.isArray(doc.progress.courses) ? (doc.progress as unknown as ProgressData) : { courses: [] };
  return { profile: { ...p, schemaVersion: SCHEMA_VERSION }, progress };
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
    const adult = migrate(readRaw('local', PROFILE_KEY));
    if (adult) return { kind: 'adult', data: { ...adult, profile: { ...adult.profile, isGuest: false } } };
  } catch {
    storageBlocked = true;
  }
  let guest = memoryGuest;
  quiet(() => {
    guest = migrate(readRaw('session', GUEST_KEY)) ?? memoryGuest;
  });
  if (guest) return { kind: 'guest', data: { profile: { ...guest.profile, isGuest: true }, progress: { courses: [] } } };
  return { kind: 'none', storageBlocked };
}

function newProfile(yearOfBirth: number, isGuest: boolean): Profile {
  return { schemaVersion: SCHEMA_VERSION, isGuest, yearOfBirth, answers: {}, createdAt: new Date().toISOString() };
}

function saveAdult(data: LocalData): void {
  writeRaw('local', PROFILE_KEY, JSON.stringify(data));
}

function saveGuest(data: LocalData): void {
  // Guests never keep progress. Try the tab's sessionStorage; if blocked, memory only.
  const doc: LocalData = { profile: data.profile, progress: { courses: [] } };
  memoryGuest = doc;
  quiet(() => writeRaw('session', GUEST_KEY, JSON.stringify({ profile: doc.profile })));
}

/** Adult: saves a new profile on this device. Throws ApiError('storage') if the browser won't save. */
export function createProfile(yearOfBirth: number): Profile {
  const data: LocalData = { profile: newProfile(yearOfBirth, false), progress: { courses: [] } };
  saveAdult(data);
  clearGuest();
  return data.profile;
}

/** Under 18: a profile for this tab only. Works even when storage is blocked. */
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

export const saveAnswers = (answers: Answers): Profile => update((d) => void (d.profile.answers = answers)).profile;
export const selectRole = (roleId: string): Profile => update((d) => void (d.profile.selectedRoleId = roleId)).profile;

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

export const updateCourseStatus = (courseId: string, status: CourseStatus, stopReason?: StopReason) =>
  updateAdult((p) => {
    const c = upsertCourse(p, courseId);
    c.status = status;
    c.stopReason = status === 'stopped' ? stopReason : undefined;
  });

export const submitWeeklyCheckin = (courseId: string, answer: CheckinAnswer, stopReason?: StopReason) =>
  updateAdult((p) => {
    const c = upsertCourse(p, courseId);
    c.status = answer === 'finished' ? 'finished' : answer === 'stopped' ? 'stopped' : 'in_progress';
    c.stopReason = answer === 'stopped' ? stopReason : undefined;
    c.lastCheckinAt = new Date().toISOString();
  });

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
}

/**
 * Deletes everything this app stored about the learner on this device (profile, answers,
 * progress, outcome, guest data). The language choice ("cd.lang") is kept: it is not personal.
 * Throws ApiError('storage') if localStorage refused the delete.
 */
export function eraseAll(): void {
  clearGuest();
  let failed = false;
  try {
    writeRaw('local', PROFILE_KEY, null);
  } catch {
    // If we could not even read it, there is nothing of ours there to delete.
    try {
      failed = readRaw('local', PROFILE_KEY) !== null;
    } catch {
      failed = false;
    }
  }
  if (failed) throw new ApiError('storage');
}
