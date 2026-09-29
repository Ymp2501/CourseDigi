// Shapes of /admin/api responses (snake_case), plus the learner Roadmap (camelCase, web/src/api/types.ts).

export interface Me {
  username: string;
  last_login_at: string | null;
  session_expires_at: string;
  idle_timeout_seconds: number;
}

export interface Named { id: string; name: string }
export interface Meta {
  course_enums: { languages: string[]; device: string[]; mode: string[]; recognition: string[]; level: number[]; cost_type: string[] };
  editable_fields: string[];
  fields: Named[];
  skills: { id: string; name: string; label: string; category: string; onboarding: boolean }[];
  roles: { id: string; title: string; field: string }[];
  answers: {
    qualification: string[]; subject: string[]; teaching_quals: string[]; english: string[]; device: string[];
    relocation: string[]; hours: string[]; budget: string[]; interests: string[]; trades: Record<string, string[]>;
  };
}

export interface Bilingual { hi: string; en: string }
export interface City { id: string; name: Bilingual; state: Bilingual }

export interface DemandCitySummary {
  city_id: string; name: string; postings: number; roles_sampled: number; roles_not_sampled: number; unsampled_roles: string[];
}
export interface Overview {
  courses: {
    total: number; active: number; inactive: number; recommendable: number; verified: number; unverified: number;
    unverified_pct: number; free: number; paid: number; hindi: number; missing: Record<string, number>;
    by_mode: Record<string, number>; by_source_file: Record<string, number>; overrides: number;
  };
  taxonomy: { fields: number; roles: number; skills: number; onboarding_skills: number; cities: number };
  demand: { cities: DemandCitySummary[]; total_postings: number; window_start: string | null; window_end: string | null };
  attention: { missing: Record<string, string[]>; unverified_sample: string[] };
  data_loads: { id: number; kind: string; source_file: string; rows_read: number; rows_loaded: number; rows_skipped: number; loaded_at: string; warnings: number }[];
  users: { users: number; users_with_answers: number; progress_rows: number; outcomes: number };
}

export interface CourseRow {
  id: string; title_en: string; title_hi: string; provider: string; url: string; cost_inr: number | null;
  cost_type: string | null; cost_estimate: boolean | null;
  total_hours: number | null; languages: string[] | null; device: string | null; mode: string; recognition: string | null;
  level: number; verified: boolean; active: boolean; fields: string[]; skills: string[]; missing: string[];
  recommendable: boolean; source_file: string; has_override: boolean;
}
export interface CoursePage { total: number; page: number; page_size: number; pages: number; items: CourseRow[]; providers: string[] }

export interface CourseRecord {
  id: string; title_en: string; title_hi: string; provider: string; url: string; cost_inr: number | null;
  cost_note_en: string | null; cost_note_hi: string | null; total_hours: number | null; languages: string[] | null;
  cost_type: string | null; cost_estimate: boolean | null; monthly_inr: number | null; months: number[] | null;
  yearly_inr: number | null; years: number | null; free_trial_days: number | null; financial_aid: boolean | null;
  audit_free: boolean | null;
  device: string | null; mode: string | null; schedule_hours_per_week: number | null; credential_en: string | null;
  credential_hi: string | null; recognition: string | null; free_alternative_id: string | null; why_paid_en: string | null;
  why_paid_hi: string | null; level: number; description: string | null; source: string; origin: string;
  source_url: string | null; verified: boolean; verified_at: string | null; notes: string | null; is_complete: boolean;
  active: boolean; updated_at: string | null; skills: string[]; fields: string[]; prerequisites: string[];
  [key: string]: unknown;
}
export interface AuditRow {
  id: number; at: string; username: string | null; action: string; entity: string | null; entity_id: string | null;
  before: Record<string, unknown> | null; after: Record<string, unknown> | null;
}
export interface CourseDetail {
  course: CourseRecord; recommendable: boolean; missing: string[];
  override: { fields: Record<string, unknown>; updated_by: string | null; updated_at: string } | null;
  audit: AuditRow[]; changed?: string[]; warnings?: string[];
}

export interface Answers {
  qualification?: string; subject?: string; trade?: string; teachingQuals?: string[]; skills?: string[];
  english?: string; device?: string; cityId?: string; relocation?: string; hours?: string; budget?: string; interests?: string[];
}

export interface RoadmapStep {
  course: { id: string; title: Bilingual; provider: string; costInr: number; totalHours: number; languages: string[]; device: string; whyPaid?: Bilingual };
  weeks: number; after: Bilingual[]; freeAlternative?: { id: string; title: Bilingual };
}
export interface Roadmap {
  roles: { roleId: string; title: Bilingual; reason: Bilingual; demand: Bilingual; fit: 'good' | 'stretch' }[];
  selectedRoleId: string | null;
  gap: { have: { id: string; name: Bilingual }[]; need: { id: string; name: Bilingual }[] };
  steps: RoadmapStep[]; totalWeeks: number; totalCostInr: number; weeklyHours: number; notes: Bilingual[];
}
export interface Component { name: string; value: number; weight: number; contribution: number }
export interface PlanCourse {
  id: string; title: string; provider: string; cost_inr: number; total_hours: number; weeks: number; mode: string;
  languages: string[]; device: string; recognition: string | null; topup: boolean; why_paid: string | null;
  free_alternative_id: string | null; after: string[];
}
export interface DebugRole {
  rank: number; role_id: string; title: string; field: string; fit: string; shown: boolean; selected: boolean; score: number;
  components: Component[]; blocked_required: string[]; subject_match: string | null; trade_match: string | null;
  demand: { local: number; total: number; weighted: number; normalised: number; sampled: boolean; home_sampled: boolean; by_city: { city_id: string; postings: number }[]; text: string };
  have: string[]; need: string[];
  plan: {
    courses: PlanCourse[]; total_hours: number; total_weeks: number; total_cost_inr: number; weekly_hours: number;
    max_training_hours: number; readiness_target_hours: number; trimmed: string[]; uncovered: string[];
    schedule_blocked: string[]; constrained: string[]; notes: string[]; trace: string[];
  };
}
export interface DebugResult {
  roadmap: Roadmap;
  debug: {
    answers: Record<string, unknown>;
    held_skills: { ticked: string[]; ignored_ticked: string[]; implied_rules: { rule: string; skills: string[] }[]; all: string[] };
    area: { home: string; cities: number; widened: boolean; has_data: boolean; window_days: number; data_cities: string[]; label: string };
    weekly_hours: number; budget_cap_inr: number | null;
    roles: DebugRole[];
    excluded: { role_id: string; title: string; reason: string; reason_text: string; detail: string }[];
    config: { max_roles: number; blocked_roles_last: boolean; weights: Record<string, number>; penalties: Record<string, number> };
  };
}

export interface DemandRole {
  role_id: string; title: string; field: string; sampled: boolean; coverage_known: boolean; postings: number;
  top_skills: { skill_id: string; name: string; share: number }[];
  portal_counts?: { domain: string; count: number; text: string; fetched_at: string }[];
}
export interface DemandCity {
  city_id: string; name: string; window_start: string | null; window_end: string | null; postings: number;
  sampled: number; not_sampled: number; roles: DemandRole[];
}
export interface DemandResponse { cities: DemandCity[]; portal_counts_available: boolean }

export interface UsersSummary {
  placeholder: boolean; note: string;
  counts: { users: number; users_with_answers: number; progress_rows: number; outcomes: number };
  progress_by_status: Record<string, number>; consent_by_status: Record<string, number>;
  outcomes: { got_interview: number; got_job: number };
}
