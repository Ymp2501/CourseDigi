// What an organisation's staff see about one learner, worked out from the learner's saved data (the same data the
// learner's own phone keeps). Also builds the CSV report for funders. No new data is collected for this.
import type { LocalData } from '../api/types';
import { currentJobPlan } from '../api/plan-utils';
import type { OrgLearner } from './orgs';

export interface LearnerSummary {
  plans: number;
  goalRoleId?: string;
  started: number;
  finished: number;
  stopped: number;
  gotInterview: boolean;
  gotJob: boolean;
  jobRoleId?: string;
  jobOther?: string;
  salary?: number;
  studyDays: number;
}

export function summarise(d: LocalData | null): LearnerSummary {
  const courses = d?.progress?.courses ?? [];
  const o = d?.progress?.outcome;
  return {
    plans: d?.profile?.plans?.length ?? 0,
    goalRoleId: d ? currentJobPlan(d.profile)?.selectedRoleId : undefined,
    started: courses.filter((c) => c.status === 'in_progress').length,
    finished: courses.filter((c) => c.status === 'finished').length,
    stopped: courses.filter((c) => c.status === 'stopped').length,
    gotInterview: !!o?.gotInterview,
    gotJob: !!o?.gotJob,
    jobRoleId: o?.roleId,
    jobOther: o?.otherRole,
    salary: o?.monthlySalaryInr,
    studyDays: d?.progress?.study?.days?.length ?? 0,
  };
}

const cell = (v: unknown) => {
  const s = v === undefined || v === null ? '' : String(v);
  // Quote everything; stop spreadsheet formulas (a cell starting with = + - @ is shown as text).
  return `"${(/^[=+\-@]/.test(s) ? `'${s}` : s).replace(/"/g, '""')}"`;
};

/** CSV of every learner (opens in Excel / Google Sheets). `role` turns a role id into its name. */
export function reportCsv(rows: OrgLearner[], role: (id?: string) => string, head: string[]): string {
  const year = new Date().getFullYear();
  const lines = rows.map((l) => {
    const s = summarise(l.data);
    return [
      l.firstName, l.cardCode, l.birthYear, year - l.birthYear, l.joinedAt?.slice(0, 10), l.selfJoined ? 'self' : l.addedByEmail ?? 'staff',
      role(s.goalRoleId), s.plans, s.started, s.finished, s.stopped, s.studyDays,
      s.gotInterview ? 'yes' : 'no', s.gotJob ? 'yes' : 'no', s.jobOther || role(s.jobRoleId), s.salary, l.updatedAt?.slice(0, 10),
    ].map(cell).join(',');
  });
  return '\uFEFF' + [head.map(cell).join(','), ...lines].join('\r\n');
}
