// THE single entry point for data. Screens and components import only from here.
//
// Two responsibilities, two modules behind this one:
//  1. The learner's own data (profile, answers, chosen job, progress, outcome) lives ON THIS DEVICE:
//     ./local-store.ts (localStorage for adults, the tab's sessionStorage for guests when the browser won't save).
//     There are no accounts, no sign-in and no server copy.
//  2. Recommendations and reference data (skills checklist, cities, roles, roadmaps), chosen at build time
//     and loaded lazily so the landing page doesn't download them:
//      - VITE_RECS_API_BASE_URL set: HYBRID (./hybrid-api.ts) — the recommendation back end (backend/).
//        Only the answers (no name, phone, email or any id of the person) are sent, to POST /roadmap/preview
//        and POST /skill-roadmap/preview.
//      - not set: the in-browser mock engine (./mock), nothing leaves the phone.
import { isChunkError, reloadForNewRelease } from '../lib/lazyRetry';
import * as store from './local-store';
import type {
  Answers, BadgeId, Bilingual, CheckinAnswer, City, CourseStatus, FieldCourseFilters, FieldCourses, FieldSummary, JobCity, JobQuery, JobsPage, SiteStats,
  Outcome, ProgressData, Roadmap, RoleSummary, SkillAnswers, SkillCatalog, SkillRoadmap, SkillsConfig, StopReason,
} from './types';

export interface RecsImpl {
  getSkillsConfig(): Promise<SkillsConfig>;
  searchCities(query: string): Promise<City[]>;
  getCity(id: string): Promise<City | null>;
  listRoles(): Promise<RoleSummary[]>;
  /** Roadmap for these answers. Throws ApiError('validation') if the answers are incomplete. */
  getRoadmap(answers: Answers, roleId?: string): Promise<Roadmap>;
  /** Course names for the "your data" page. Unknown ids are left out. */
  getCourseTitles(ids: string[]): Promise<Record<string, Bilingual>>;
  /** Every field of work with course / role counts. */
  getFields(): Promise<FieldSummary[]>;
  /** Courses for one field, best match first. Throws ApiError('not_found') for an unknown field id. */
  getFieldCourses(fieldId: string, filters?: FieldCourseFilters): Promise<FieldCourses>;
  /** Public job posts from the last 30 days (a sample, not every job). */
  getJobs(query: JobQuery): Promise<JobsPage>;
  /** Cities we have job posts for, with how many. */
  getJobCities(): Promise<JobCity[]>;
  /** Live course / skill / job numbers for the landing page. */
  getStats(): Promise<SiteStats>;
  /** Every skill we can make a learning path for, grouped by area, popular first. */
  getSkillCatalog(): Promise<SkillCatalog>;
  /** A learning path for one skill. Throws ApiError('validation') if the answers are incomplete, 'not_found' for an unknown skill. */
  getSkillRoadmap(skillId: string, answers: SkillAnswers): Promise<SkillRoadmap>;
}

export const apiMode: 'mock' | 'hybrid' = import.meta.env.VITE_RECS_API_BASE_URL ? 'hybrid' : 'mock';
/** True when recommendations are worked out in the browser (nothing is sent anywhere). */
export const isMockApi = apiMode === 'mock';

let recsPromise: Promise<RecsImpl> | undefined;
function recs(): Promise<RecsImpl> {
  recsPromise ??= (apiMode === 'hybrid' ? import('./hybrid-api').then((m) => m.hybridRecs) : import('./mock').then((m) => m.mockRecs)).catch((e) => {
    recsPromise = undefined; // a failed chunk load must not stick: the next call tries again
    if (isChunkError(e)) reloadForNewRelease();
    throw e;
  });
  return recsPromise;
}

// Typed forwarding wrapper: api.foo(...) === (await recs()).foo(...)
function call<K extends keyof RecsImpl>(name: K): RecsImpl[K] {
  return (async (...args: unknown[]) => {
    const i = await recs();
    return (i[name] as (...a: unknown[]) => unknown)(...args);
  }) as RecsImpl[K];
}

// ---------- recommendations + reference data ----------
export const getSkillsConfig = call('getSkillsConfig');
export const searchCities = call('searchCities');
export const getCity = call('getCity');
export const listRoles = call('listRoles');
export const getRoadmap = call('getRoadmap');
export const getCourseTitles = call('getCourseTitles');
export const getFields = call('getFields');
export const getFieldCourses = call('getFieldCourses');
export const getJobs = call('getJobs');
export const getJobCities = call('getJobCities');
export const getStats = call('getStats');
export const getSkillCatalog = call('getSkillCatalog');
export const getSkillRoadmap = call('getSkillRoadmap');

// ---------- the learner's data, on this device ----------
// Synchronous: used by the session store on start-up (no loading flash on the landing page).
export { loadActive, canSaveLocally, createProfile, startGuest, getMyData, eraseAll, onAdultSaved, replaceAdultDoc, PROFILE_KEY } from './local-store';
export type { Active, NewPlan } from './local-store';
export { currentJobPlan, latestPlan } from './plan-utils';

// Promise-returning, so screens handle a failed save (e.g. storage full) like any other error.
const promised =
  <A extends unknown[], R>(fn: (...a: A) => R) =>
  (...a: A): Promise<R> =>
    new Promise((resolve) => resolve(fn(...a)));

export const saveAnswers = promised(store.saveAnswers);
export const selectRole = promised(store.selectRole);
export const createPlan = promised(store.createPlan);
export const saveSkillAnswers = promised(store.saveSkillAnswers);
export const renamePlan = promised(store.renamePlan);
export const deletePlan = promised(store.deletePlan);
/** Synchronous (used inside a state update); throws like the store does. */
export const openPlanSync = store.openPlan;
export const getProgress: () => Promise<ProgressData> = promised(store.getProgress);
export const updateCourseStatus: (courseId: string, status: CourseStatus, stopReason?: StopReason) => Promise<ProgressData> = promised(store.updateCourseStatus);
export const submitWeeklyCheckin: (courseId: string, answer: CheckinAnswer, stopReason?: StopReason) => Promise<ProgressData> = promised(store.submitWeeklyCheckin);
export const logStudyToday: () => Promise<ProgressData> = promised(store.logStudyToday);
export const awardBadges: (ids: BadgeId[]) => Promise<{ progress: ProgressData; added: BadgeId[] }> = promised(store.awardBadges);
export const submitCertificate: (courseId: string, url: string) => Promise<ProgressData> = promised(store.submitCertificate);
export const submitOutcome: (outcome: Outcome) => Promise<Outcome> = promised(store.submitOutcome);

export * from './types';
