// Shared types for everything that crosses the API boundary.
// The recommendation back end (hybrid mode) returns exactly these shapes (see README "Hybrid mode").

export type Lang = 'hi' | 'en';

/** Content text that comes from data (role names, course titles…) rather than from the UI locale files. */
export interface Bilingual {
  hi: string;
  en: string;
}

// ---------- Profile (kept on this device only — there are no server accounts) ----------

/**
 * The learner's profile. Adults: saved in this browser's localStorage (see api/local-store.ts).
 * Under-18 guests: kept for the current tab only (sessionStorage / memory), never saved.
 * No name, phone number, email or any other contact detail is collected.
 */
export interface Profile {
  /** Version of the stored data shape; bumped when it changes (local-store.ts migrates old data). */
  schemaVersion: number;
  /** true = under 18: nothing is saved beyond this tab. */
  isGuest: boolean;
  yearOfBirth: number;
  answers: Answers;
  selectedRoleId?: string;
  /** ISO date-time the profile was created on this device. */
  createdAt: string;
}

// ---------- Onboarding answers ----------

export type Qualification = 'class12' | 'iti' | 'diploma' | 'graduate' | 'engineering' | 'postgraduate' | 'other';
export type Subject = 'commerce' | 'arts' | 'science' | 'computer' | 'education' | 'other';
/** ITI trades (asked when qualification = iti). Ids: shared/CONTRACT.md §2. */
export type ItiTrade =
  | 'electrician' | 'wireman' | 'fitter' | 'turner' | 'machinist' | 'welder'
  | 'mechanic_motor_vehicle' | 'mechanic_diesel' | 'mechanic_two_wheeler' | 'electronics_mechanic'
  | 'refrigeration_ac' | 'copa' | 'plumber' | 'carpenter' | 'draughtsman_civil' | 'draughtsman_mechanical'
  | 'sewing_technology' | 'cosmetology' | 'other';
/** Diploma branches (asked when qualification = diploma). */
export type DiplomaBranch =
  | 'mechanical' | 'civil' | 'electrical' | 'electronics' | 'computer_it' | 'automobile' | 'chemical'
  | 'pharmacy' | 'textile' | 'other';
export type Trade = ItiTrade | DiplomaBranch;
export type TeachingQual = 'bed' | 'deled' | 'ctet' | 'stet' | 'none';
export type EnglishLevel = 'low' | 'medium' | 'high';
export type Device = 'phone' | 'shared_computer' | 'own_computer';
export type Relocation = 'city' | 'state' | 'india';
export type Hours = 'lt5' | '5to10' | '10to20' | '20plus';
export type Budget = '0' | '1000' | '5000' | 'more';
export type Interest = 'computers' | 'people' | 'numbers' | 'teaching' | 'field';

export interface Answers {
  qualification?: Qualification;
  subject?: Subject;
  /** ITI trade or diploma branch; only for qualification iti / diploma. */
  trade?: Trade;
  teachingQuals?: TeachingQual[];
  skills?: string[];
  english?: EnglishLevel;
  device?: Device;
  cityId?: string;
  relocation?: Relocation;
  hours?: Hours;
  budget?: Budget;
  interests?: Interest[];
}

// ---------- Config & reference data ----------

export interface SkillOption {
  id: string;
  label: Bilingual;
  hint?: Bilingual;
}
export interface SkillsConfig {
  version: number;
  skills: SkillOption[];
}

export interface City {
  id: string;
  name: Bilingual;
  state: Bilingual;
}

export interface RoleSummary {
  id: string;
  title: Bilingual;
}

// ---------- Roadmap ----------

export interface RoleMatch {
  roleId: string;
  title: Bilingual;
  reason: Bilingual;
  demand: Bilingual;
  /** good = meets the requirements now; stretch = one level short on English. */
  fit: 'good' | 'stretch';
}

export interface SkillRef {
  id: string;
  name: Bilingual;
}

export type Recognition = 'government' | 'industry' | 'university' | 'completion';

export interface Course {
  id: string;
  title: Bilingual;
  provider: string;
  url: string;
  /** Total cost in rupees. 0 = free. */
  costInr: number;
  costNote?: Bilingual;
  totalHours: number;
  languages: Lang[];
  device: 'phone' | 'computer';
  credential: Bilingual;
  recognition: Recognition;
  prerequisites: string[];
  skills: string[];
  whyPaid?: Bilingual;
  freeAlternativeId?: string;
}

export interface RoadmapStep {
  course: Course;
  weeks: number;
  /** Titles of prerequisite courses in this path (already placed earlier). */
  after: Bilingual[];
  freeAlternative?: { id: string; title: Bilingual };
}

export interface Roadmap {
  roles: RoleMatch[];
  selectedRoleId: string | null;
  gap: { have: SkillRef[]; need: SkillRef[] };
  steps: RoadmapStep[];
  totalWeeks: number;
  totalCostInr: number;
  weeklyHours: number;
  notes: Bilingual[];
}

// ---------- Progress & outcome ----------

export type CourseStatus = 'not_started' | 'in_progress' | 'finished' | 'stopped';
export type StopReason = 'too_hard' | 'no_time' | 'no_device' | 'lost_interest' | 'got_job';
export type CheckinAnswer = 'finished' | 'not_yet' | 'stopped';

export interface CourseProgress {
  courseId: string;
  status: CourseStatus;
  stopReason?: StopReason;
  certificateUrl?: string;
  lastCheckinAt?: string;
}

export interface Outcome {
  gotInterview: boolean;
  gotJob: boolean;
  roleId?: string;
  otherRole?: string;
  monthlySalaryInr?: number;
  submittedAt?: string;
}

export interface ProgressData {
  courses: CourseProgress[];
  outcome?: Outcome;
}

/** Everything saved on this device for an adult (the "Download my data" file holds this). */
export interface LocalData {
  profile: Profile;
  progress: ProgressData;
}

// ---------- Errors ----------

export type ApiErrorCode =
  | 'offline'
  | 'timeout'
  | 'server'
  | 'not_found'
  | 'validation'
  /** The browser refused to save (storage blocked, private mode, or full). */
  | 'storage';

export class ApiError extends Error {
  constructor(public code: ApiErrorCode, message?: string) {
    super(message ?? code);
    this.name = 'ApiError';
  }
}
