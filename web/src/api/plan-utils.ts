// Pure helpers for the on-device data shape (no storage access, so scripts/test-migration.mjs can run them).
//
// Stored shape, v2 (localStorage "cd.profile.v2" for adults; sessionStorage "cd.guest.v2" for guests, profile only):
//   { profile: { schemaVersion: 2, isGuest, yearOfBirth, createdAt, lastPlanId?,
//                plans: [ { id, kind: 'job',   title, createdAt, updatedAt?, answers: Answers, selectedRoleId? }
//                       | { id, kind: 'skill', title, createdAt, updatedAt?, skillId, skillLabel?, answers: SkillAnswers } ] },
//     progress: { courses: [ { courseId, status, … } ], outcome? } }
// Progress is keyed by course id and SHARED by every plan: a course finished once counts in each plan that has it.
//
// v1 (key "cd.profile.v1"): { profile: { schemaVersion: 1, isGuest, yearOfBirth, answers, selectedRoleId?, createdAt }, progress }
// → v2: the answers + chosen job become job plan "p1" (only if anything was answered); progress is kept as it is.
import type { JobPlan, LocalData, Plan, Profile, ProgressData } from './types';

export const SCHEMA_VERSION = 2;
/** Id given to the job plan made from a v1 profile (stable, so re-running the migration gives the same URL). */
export const MIGRATED_PLAN_ID = 'p1';

type Doc = Record<string, unknown>;
const isObj = (x: unknown): x is Doc => !!x && typeof x === 'object' && !Array.isArray(x);

/** Each entry upgrades a document from version `from` to `from + 1`. */
const MIGRATIONS: Record<number, (doc: Doc) => Doc> = {
  1: (doc) => {
    const p = doc.profile as Doc;
    const answers = isObj(p.answers) ? p.answers : {};
    const roleId = typeof p.selectedRoleId === 'string' ? p.selectedRoleId : undefined;
    const createdAt = typeof p.createdAt === 'string' ? p.createdAt : new Date().toISOString();
    const hasPlan = Object.keys(answers).length > 0 || !!roleId;
    const plan: JobPlan = { id: MIGRATED_PLAN_ID, kind: 'job', title: '', createdAt, answers, ...(roleId ? { selectedRoleId: roleId } : {}) };
    const { answers: _a, selectedRoleId: _r, ...rest } = p;
    return {
      ...doc,
      profile: { ...rest, schemaVersion: 2, createdAt, plans: hasPlan ? [plan] : [], ...(hasPlan ? { lastPlanId: plan.id } : {}) },
    };
  },
};

const validPlan = (x: unknown): x is Plan =>
  isObj(x) && typeof x.id === 'string' && isObj(x.answers) &&
  (x.kind === 'job' || (x.kind === 'skill' && typeof x.skillId === 'string'));

/**
 * Parses and upgrades a stored document (a JSON string or an already-parsed object).
 * Returns null if it is unreadable or from a newer app. Never throws.
 */
export function migrateDoc(raw: unknown): LocalData | null {
  let doc: unknown = raw;
  if (typeof raw === 'string') {
    try {
      doc = JSON.parse(raw);
    } catch {
      return null;
    }
  }
  if (!isObj(doc) || !isObj(doc.profile)) return null;
  let v = Number(doc.profile.schemaVersion);
  while (v < SCHEMA_VERSION && MIGRATIONS[v]) {
    doc = MIGRATIONS[v](doc as Doc);
    v += 1;
  }
  if (v !== SCHEMA_VERSION || !isObj(doc) || !isObj(doc.profile)) return null;
  const p = doc.profile as unknown as Profile;
  if (typeof p.yearOfBirth !== 'number') return null;
  const plans = Array.isArray(p.plans) ? p.plans.filter(validPlan).map((x) => ({ ...x, title: typeof x.title === 'string' ? x.title : '' })) : [];
  const lastPlanId = plans.some((x) => x.id === p.lastPlanId) ? p.lastPlanId : undefined;
  const progress = isObj(doc.progress) && Array.isArray(doc.progress.courses) ? (doc.progress as unknown as ProgressData) : { courses: [] };
  return { profile: { ...p, schemaVersion: SCHEMA_VERSION, plans, lastPlanId }, progress };
}

/** A short id that is unique on this device. */
export function newPlanId(existing: Plan[]): string {
  let id: string;
  do id = `p${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`;
  while (existing.some((p) => p.id === id));
  return id;
}

const stamp = (p: Plan) => p.updatedAt ?? p.createdAt;

/** The most recently used plan (the one opened last, else the latest saved). */
export function latestPlan(profile: Pick<Profile, 'plans' | 'lastPlanId'> | null | undefined): Plan | undefined {
  if (!profile?.plans.length) return undefined;
  return profile.plans.find((p) => p.id === profile.lastPlanId) ?? [...profile.plans].sort((a, b) => stamp(b).localeCompare(stamp(a)))[0];
}

/** "My job plan": the job plan opened last, else the most recently saved job plan. */
export function currentJobPlan(profile: Pick<Profile, 'plans' | 'lastPlanId'> | null | undefined): JobPlan | undefined {
  const jobs = (profile?.plans ?? []).filter((p): p is JobPlan => p.kind === 'job');
  if (!jobs.length) return undefined;
  return jobs.find((p) => p.id === profile!.lastPlanId) ?? [...jobs].sort((a, b) => stamp(b).localeCompare(stamp(a)))[0];
}
