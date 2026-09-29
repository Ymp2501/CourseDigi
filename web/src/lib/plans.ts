// Plan helpers for the screens: a plan's display name, and the course path of every plan (for "My plans"
// and "My progress"). Paths come from the same API calls as the plan pages, one per plan, in parallel;
// one failing plan doesn't hide the others.
import { useI18n } from '../i18n';
import { useAsync } from './useAsync';
import * as api from '../api';
import type { Bilingual, Plan, RoadmapStep } from '../api';
import { isComplete } from '../config/questions';
import { isSkillComplete } from '../config/skill-questions';

/** The learner's own name for the plan, else "My job plan" / the skill's name. */
export function usePlanTitle(): (p: Plan) => string {
  const { t, pick } = useI18n();
  return (p) => p.title || (p.kind === 'job' ? t('plans.defaultJob') : p.skillLabel ? t('plans.defaultSkill', { skill: pick(p.skillLabel) }) : t('plans.kind.skill'));
}

export interface PlanPath {
  plan: Plan;
  status: 'ready' | 'incomplete' | 'error';
  steps: RoadmapStep[];
  /** Job plans: the job the path is for. Skill plans: the skill. */
  aim?: Bilingual;
  error?: unknown;
}

async function loadPath(plan: Plan): Promise<PlanPath> {
  try {
    if (plan.kind === 'job') {
      if (!isComplete(plan.answers)) return { plan, status: 'incomplete', steps: [] };
      const r = await api.getRoadmap(plan.answers, plan.selectedRoleId);
      return { plan, status: 'ready', steps: r.steps, aim: r.roles.find((x) => x.roleId === r.selectedRoleId)?.title };
    }
    if (!isSkillComplete(plan.answers)) return { plan, status: 'incomplete', steps: [] };
    const r = await api.getSkillRoadmap(plan.skillId, plan.answers);
    return { plan, status: 'ready', steps: r.steps, aim: r.skill.label };
  } catch (error) {
    return { plan, status: 'error', steps: [], error };
  }
}

/** The path of every plan. Reloads when a plan's answers change (not when it is only renamed). */
export function usePlanPaths(plans: Plan[]) {
  const key = JSON.stringify(plans.map((p) => [p.id, p.answers, p.kind === 'job' ? p.selectedRoleId : p.skillId]));
  return useAsync(() => Promise.all(plans.map(loadPath)), [key]);
}
