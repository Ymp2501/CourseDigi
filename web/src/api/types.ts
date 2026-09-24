// Shared types for everything that crosses the API boundary.
// The real back end must return exactly these shapes (see README "Replacing the mocks").

export type Lang = 'hi' | 'en';

/** Content text that comes from data (role names, course titles…) rather than from the UI locale files. */
export interface Bilingual {
  hi: string;
  en: string;
}

// ---------- Account ----------

export type ContactKind = 'phone' | 'email';
export interface Contact {
  kind: ContactKind;
  value: string;
}

/**
 * not_needed = adult; required = minor, no request sent yet; pending = request sent;
 * approved / declined = parent answered. Anything other than not_needed/approved = guest mode.
 */
export type ConsentStatus = 'not_needed' | 'required' | 'pending' | 'approved' | 'declined';

export interface Profile {
  contact: Contact;
  yearOfBirth: number;
  consentStatus: ConsentStatus;
  /** Masked parent phone, e.g. "••••••3210", when a consent request exists. */
  parentPhoneMasked?: string;
  answers: Answers;
  /** True once every visible onboarding question has an answer. */
  answersComplete: boolean;
  selectedRoleId?: string;
  remindersOn: boolean;
  createdAt: string;
}

export interface OtpRequestResult {
  /** Seconds the user must wait before asking for another code. */
  resendAfter: number;
}

export interface VerifyOtpResult {
  /** Short-lived proof that this contact was verified; used by createAccount. */
  verificationToken: string;
  /** If the contact already has an account, the user is logged straight in. */
  existingAccount: boolean;
  sessionToken?: string;
}

export interface CreateAccountInput {
  verificationToken: string;
  yearOfBirth: number;
  privacyAccepted: true;
}

export interface SessionResult {
  sessionToken: string;
  profile: Profile;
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

export interface AccountData {
  profile: Profile;
  progress: ProgressData;
  /** Titles for every courseId in progress, so the data view can show names. */
  courseTitles: Record<string, Bilingual>;
}

// ---------- Errors ----------

export type ApiErrorCode =
  | 'offline'
  | 'timeout'
  | 'server'
  | 'unauthorized'
  | 'not_found'
  | 'invalid_otp'
  | 'otp_expired'
  | 'validation'
  | 'guest_mode';

export class ApiError extends Error {
  constructor(public code: ApiErrorCode, message?: string) {
    super(message ?? code);
    this.name = 'ApiError';
  }
}
