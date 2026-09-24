// THE single entry point for talking to the back end. Screens import only from here.
//
// Three modes, chosen at build time (implementation loaded lazily, so the landing page doesn't download it):
//  - VITE_API_BASE_URL set: everything goes to the real REST API (./http-api.ts, endpoints in README).
//  - only VITE_RECS_API_BASE_URL set: HYBRID (./hybrid-api.ts). Reference data + roadmaps come from the
//    recommendation back end (backend/), auth / progress / settings stay on the in-browser mock.
//  - neither: the in-browser mock (./mock).
import type {
  AccountData, Answers, CheckinAnswer, City, Contact, CourseStatus, CreateAccountInput, Outcome,
  OtpRequestResult, Profile, ProgressData, Roadmap, RoleSummary, SessionResult, SkillsConfig,
  StopReason, VerifyOtpResult,
} from './types';

export interface ApiImpl {
  // Auth & account
  requestOtp(contact: Contact): Promise<OtpRequestResult>;
  verifyOtp(contact: Contact, code: string): Promise<VerifyOtpResult>;
  createAccount(input: CreateAccountInput): Promise<SessionResult>;
  logout(): Promise<void>;
  getProfile(): Promise<Profile>;
  saveAnswers(answers: Answers): Promise<Profile>;
  setReminders(on: boolean): Promise<Profile>;
  getAccountData(): Promise<AccountData>;
  deleteAccount(): Promise<void>;
  // Reference data
  getSkillsConfig(): Promise<SkillsConfig>;
  searchCities(query: string): Promise<City[]>;
  getCity(id: string): Promise<City | null>;
  listRoles(): Promise<RoleSummary[]>;
  // Roadmap. guestAnswers is used in guest mode, when answers are not stored on the server.
  getRoadmap(opts: { roleId?: string; guestAnswers?: Answers }): Promise<Roadmap>;
  selectRole(roleId: string): Promise<void>;
  // Progress & outcome
  getProgress(): Promise<ProgressData>;
  updateCourseStatus(courseId: string, status: CourseStatus, stopReason?: StopReason): Promise<ProgressData>;
  submitWeeklyCheckin(courseId: string, answer: CheckinAnswer, stopReason?: StopReason): Promise<ProgressData>;
  submitCertificate(courseId: string, url: string): Promise<ProgressData>;
  submitOutcome(outcome: Outcome): Promise<Outcome>;
}

/** True while auth/accounts are mocked (mock and hybrid modes): demo OTP, simulated consent, debug flags. */
export const isMockApi = !import.meta.env.VITE_API_BASE_URL;
export const apiMode: 'mock' | 'hybrid' | 'http' = !isMockApi ? 'http' : import.meta.env.VITE_RECS_API_BASE_URL ? 'hybrid' : 'mock';

let implPromise: Promise<ApiImpl> | undefined;
function impl(): Promise<ApiImpl> {
  implPromise ??=
    apiMode === 'http'
      ? import('./http-api').then((m) => m.httpApi)
      : apiMode === 'hybrid'
        ? import('./hybrid-api').then((m) => m.hybridApi)
        : import('./mock').then((m) => m.mockApi);
  return implPromise;
}

// Typed forwarding wrapper: api.foo(...) === (await impl()).foo(...)
function call<K extends keyof ApiImpl>(name: K): ApiImpl[K] {
  return (async (...args: unknown[]) => {
    const i = await impl();
    return (i[name] as (...a: unknown[]) => unknown)(...args);
  }) as ApiImpl[K];
}

export const requestOtp = call('requestOtp');
export const verifyOtp = call('verifyOtp');
export const createAccount = call('createAccount');
export const logout = call('logout');
export const getProfile = call('getProfile');
export const saveAnswers = call('saveAnswers');
export const setReminders = call('setReminders');
export const getAccountData = call('getAccountData');
export const deleteAccount = call('deleteAccount');
export const getSkillsConfig = call('getSkillsConfig');
export const searchCities = call('searchCities');
export const getCity = call('getCity');
export const listRoles = call('listRoles');
export const getRoadmap = call('getRoadmap');
export const selectRole = call('selectRole');
export const getProgress = call('getProgress');
export const updateCourseStatus = call('updateCourseStatus');
export const submitWeeklyCheckin = call('submitWeeklyCheckin');
export const submitCertificate = call('submitCertificate');
export const submitOutcome = call('submitOutcome');

export { getToken, setToken } from './token';
export * from './types';
