// Merging the learner's data on this phone with the copy saved in their online account (lib/cloud.ts).
// Used when someone signs in on a phone that already has a profile, or comes back to a phone after using another.
// Nothing is ever thrown away: plans are combined, a course keeps its furthest status, study days and badges are
// combined, and the newer job-search outcome wins. Pure function, tested in scripts/test-merge.mjs.
import type { CourseProgress, CourseStatus, LocalData, Plan, StudyLog } from '../api/types';

const RANK: Record<CourseStatus, number> = { not_started: 0, stopped: 1, in_progress: 2, finished: 3 };
const stamp = (p: Plan) => p.updatedAt ?? p.createdAt;

function mergePlans(a: Plan[], b: Plan[]): Plan[] {
  const out = new Map<string, Plan>();
  for (const p of [...a, ...b]) {
    const have = out.get(p.id);
    out.set(p.id, !have || stamp(p) > stamp(have) ? p : have);
  }
  return [...out.values()].sort((x, y) => (x.createdAt < y.createdAt ? -1 : 1));
}

function mergeCourse(a: CourseProgress, b: CourseProgress): CourseProgress {
  const [hi, lo] = RANK[b.status] > RANK[a.status] ? [b, a] : [a, b];
  const check = [a.lastCheckinAt, b.lastCheckinAt].filter(Boolean).sort().pop();
  return { ...lo, ...hi, certificateUrl: hi.certificateUrl ?? lo.certificateUrl, ...(check ? { lastCheckinAt: check } : {}) };
}

function mergeStudy(a?: StudyLog, b?: StudyLog): StudyLog | undefined {
  if (!a || !b) return a ?? b;
  const uniq = (x: string[]) => [...new Set(x)].sort();
  const badges = new Map<string, StudyLog['badges'][number]>();
  for (const x of [...a.badges, ...b.badges]) {
    const have = badges.get(x.id);
    if (!have || x.at < have.at) badges.set(x.id, x);
  }
  const days = uniq([...a.days, ...b.days]);
  // a day studied on one phone is no longer a "frozen" day
  const frozen = uniq([...a.frozen, ...b.frozen]).filter((d) => !days.includes(d));
  return { days, frozen, badges: [...badges.values()] };
}

/** Combines this phone's data with the account's. `here` decides which plan stays open on this phone. */
export function mergeDocs(here: LocalData | null, cloud: LocalData | null): LocalData | null {
  if (!here || !cloud) return here ?? cloud;
  const courses = new Map<string, CourseProgress>();
  for (const c of [...cloud.progress.courses, ...here.progress.courses]) {
    const have = courses.get(c.courseId);
    courses.set(c.courseId, have ? mergeCourse(have, c) : c);
  }
  const outcomes = [here.progress.outcome, cloud.progress.outcome].filter(Boolean);
  const outcome = outcomes.sort((x, y) => ((x!.submittedAt ?? '') < (y!.submittedAt ?? '') ? 1 : -1))[0];
  const plans = mergePlans(cloud.profile.plans, here.profile.plans);
  const lastPlanId = [here.profile.lastPlanId, cloud.profile.lastPlanId].find((id) => id && plans.some((p) => p.id === id));
  const study = mergeStudy(here.progress.study, cloud.progress.study);
  return {
    profile: {
      ...cloud.profile,
      schemaVersion: Math.max(here.profile.schemaVersion, cloud.profile.schemaVersion),
      isGuest: false,
      plans,
      lastPlanId,
      createdAt: here.profile.createdAt < cloud.profile.createdAt ? here.profile.createdAt : cloud.profile.createdAt,
    },
    progress: { courses: [...courses.values()], ...(outcome ? { outcome } : {}), ...(study ? { study } : {}) },
  };
}
