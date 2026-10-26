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
  /** true = guest (the browser won't save): nothing is saved beyond this tab. Older profiles: under-18 guest mode. */
  isGuest: boolean;
  yearOfBirth: number;
  /** Saved plans, oldest first. A v1 profile's answers + chosen job became plan #1. */
  plans: Plan[];
  /** The plan opened last (what #/roadmap opens). */
  lastPlanId?: string;
  /** ISO date-time the profile was created on this device. */
  createdAt: string;
}

// ---------- Plans (several per profile) ----------

interface PlanBase {
  id: string;
  /** The learner's own name for the plan; '' = automatic ("My job plan" / the skill's name). */
  title: string;
  createdAt: string;
  updatedAt?: string;
}
export interface JobPlan extends PlanBase {
  kind: 'job';
  answers: Answers;
  selectedRoleId?: string;
}
export interface SkillPlan extends PlanBase {
  kind: 'skill';
  skillId: string;
  /** The skill's name when the plan was made (for the automatic title, in both languages). */
  skillLabel?: Bilingual;
  answers: SkillAnswers;
}
export type Plan = JobPlan | SkillPlan;
export type PlanKind = Plan['kind'];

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
/** Rupees for the next 6 months, as digits ("0", "1500", "7500" — the budget slider), or "more" (no limit). See lib/budget.ts. */
export type Budget = string;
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

// ---------- "Learn a skill" answers ----------

export type SkillLevel = 'none' | 'some' | 'confident';
export type SkillGoal = 'basics' | 'confident' | 'certificate';
export type SkillLanguage = 'hi' | 'en' | 'any';

export interface SkillAnswers {
  level?: SkillLevel;
  goal?: SkillGoal;
  device?: Device;
  language?: SkillLanguage;
  hours?: Hours;
  budget?: Budget;
}

/** Body of POST /skill-roadmap/preview. level, goal and device are required (422 otherwise); the back end
 *  defaults language "any", hours "5to10", budget "0" — the app always sends all six. */
export interface SkillRoadmapRequest {
  skillId: string;
  answers: Required<Pick<SkillAnswers, 'level' | 'goal' | 'device'>> & Pick<SkillAnswers, 'language' | 'hours' | 'budget'>;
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
  /** Posts found for this role in the learner's area in the 30 days up to jobsAsOf (a sample of public job sites). */
  jobsCount?: number;
  /** YYYY-MM-DD: last day of the 30-day job window — today, or the last job-collection date if that is earlier. */
  jobsAsOf?: string;
  /** Listings we may show in full — only from official / employer sources, so usually empty. */
  recentJobs?: JobListing[];
  /** Ready-made searches for this role + city on job sites (NCS, Indeed, Naukri, Google …). */
  searchLinks?: SearchLink[];
}

export interface SkillRef {
  id: string;
  name: Bilingual;
}

export type Recognition = 'government' | 'industry' | 'university' | 'completion';

/** one_time = paid once; subscription = billed monthly; per_exam = paid for each exam attempt; per_year = yearly fee. */
export type CostType = 'one_time' | 'subscription' | 'per_exam' | 'per_year';

export interface Course {
  id: string;
  title: Bilingual;
  provider: string;
  url: string;
  /** TOTAL cost in rupees for the whole course. 0 = free. */
  costInr: number;
  /** How the total is made up (paid courses only). Absent = one_time. */
  costType?: CostType;
  /** true = costInr is our estimate, not a published price ("about ₹X"). */
  costEstimate?: boolean;
  /** subscription: price per month (may be an estimate) and [min, max] months it usually takes. */
  monthlyInr?: number;
  months?: number[];
  /** per_year: fee per year and number of years. */
  yearlyInr?: number;
  years?: number;
  /** "Enroll for free" is a trial of this many days, then it is charged. */
  freeTrialDays?: number;
  /** The provider's financial aid can make it free. */
  financialAid?: boolean;
  /** Can be watched free, without the certificate. */
  auditFree?: boolean;
  costNote?: Bilingual;
  /** "portal": url is a website, not the course page itself; linkHint says what to do there. */
  linkKind?: 'portal';
  linkHint?: Bilingual;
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

// ---------- Skills: catalogue (GET /skills/catalog) and a path for one skill (POST /skill-roadmap/preview) ----------

export interface SkillCatalogItem {
  id: string;
  label: Bilingual;
  courseCount: number;
  freeCount: number;
  /** Courses available in Hindi. */
  hindiCount: number;
}
export interface SkillGroup {
  id: string;
  title: Bilingual;
  /** Most popular first. */
  skills: SkillCatalogItem[];
}
export interface SkillCatalog {
  groups: SkillGroup[];
}

export type SkillDepth = 'basic' | 'intermediate' | 'advanced';
export interface SkillRoadmapStep extends RoadmapStep {
  depth: SkillDepth;
}
export interface SkillRoadmap {
  kind: 'skill';
  skill: { id: string; label: Bilingual; group: { id: string; title: Bilingual } };
  steps: SkillRoadmapStep[];
  totalWeeks: number;
  totalCostInr: number;
  weeklyHours: number;
  notes: Bilingual[];
  /** "What you'll be able to do" at the end of the path. */
  canDo: Bilingual[];
  /** Courses put first because the skill needs them (e.g. computer basics before Excel). */
  prereqsAdded: Bilingual[];
  /** Jobs where people use this skill (links only — never a promise of a job). */
  usedInRoles: Array<{ roleId: string; title: Bilingual }>;
  /** false = no course we know takes the learner all the way to their goal. */
  goalReached: boolean;
}

// ---------- Fields & their courses (GET /fields, GET /fields/{id}/courses) ----------

export interface FieldSummary {
  id: string;
  title: Bilingual;
  courseCount: number;
  freeCount: number;
  roleCount: number;
}

/** A course in a field's list: the roadmap Course plus a relevance score and readable skill names. */
export type FieldCourse = Omit<Course, 'skills'> & { relevance: number; skills: Bilingual[] };

export interface FieldCourseFilters {
  free?: boolean;
  /** 'hi' = Hindi available */
  lang?: Lang;
  device?: 'phone';
  limit?: number;
  offset?: number;
}

export interface FieldCourses {
  field: { id: string; title: Bilingual };
  total: number;
  courses: FieldCourse[];
}

// ---------- Jobs (GET /jobs, GET /jobs/cities) — public posts, last 30 days ----------

/** A search for a role/field + city on an outside job site (we link to it; we don't copy its ads). */
export interface SearchLink {
  site: string;
  label: Bilingual;
  url: string;
}

/**
 * A job post we can show in full. Only official (e.g. National Career Service) or employer sources — we don't
 * republish job-board ads. sourceKind/sourceName are optional (older API versions don't send them).
 */
export interface JobListing {
  id: string;
  title: string;
  company: string | null;
  locality: string | null;
  cityId: string;
  cityName: Bilingual;
  salaryText: string | null;
  experienceText: string | null;
  employmentType: string | null;
  /** ISO date the post was published ('posted') or first seen by our scraper ('seen'). */
  date: string;
  dateKind: 'posted' | 'seen';
  daysAgo: number;
  url: string;
  sourceDomain: string;
  roleId: string;
  roleTitle: Bilingual;
  sourceKind?: 'official' | 'employer' | 'board';
  /** e.g. "National Career Service" */
  sourceName?: string | null;
}

export interface JobQuery {
  city?: string;
  role?: string;
  field?: string;
  limit?: number;
  offset?: number;
}

export interface JobsPage {
  /** Posts found (a count from our sample; the posts themselves stay on the job sites). */
  total: number;
  windowDays: number;
  /** ISO date the sample was taken. */
  asOf: string;
  /** Official / employer listings only — usually empty. */
  jobs: JobListing[];
  searchLinks: SearchLink[];
}

/** Live catalogue and job numbers for the landing page (GET /stats). */
export interface SiteStats {
  courses: number;
  freeCourses: number;
  paidCourses: number;
  hindiCourses: number;
  skills: number;
  roles: number;
  fields: number;
  jobCities: number;
  /** Job posts in the last 30 days, all cities. */
  jobPosts: number;
}

export interface JobCity {
  cityId: string;
  name: Bilingual;
  count: number;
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

export type BadgeId = 'first_start' | 'first_finish' | 'streak_3' | 'streak_7' | 'streak_30' | 'halfway' | 'plan_done' | 'certificate';

/** Study days for the streak (local dates "YYYY-MM-DD"), days covered by a streak freeze, and badges earned. */
export interface StudyLog {
  days: string[];
  frozen: string[];
  badges: { id: BadgeId; at: string }[];
}

export interface ProgressData {
  courses: CourseProgress[];
  outcome?: Outcome;
  /** Added with streaks (2026-10); missing in older saved data. */
  study?: StudyLog;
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
