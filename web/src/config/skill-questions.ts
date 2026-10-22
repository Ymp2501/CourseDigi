// "Learn a skill" questions as data: five short steps in the onboarding style. The last step asks two things
// (time and money). Visible text: skillQ.<key>.title / .help / .short / .opt.<option>; device, hours and budget
// reuse the job flow's q.<key>.* texts and values, so both flows ask them the same way.
import type { SkillAnswers } from '../api/types';
import { isBudget } from '../lib/budget';

export type SkillKey = keyof SkillAnswers;

export interface SkillField {
  key: SkillKey;
  options: readonly string[];
  /** Locale namespace for the texts: 'skillQ' (own) or 'q' (shared with the job questions). */
  ns: 'skillQ' | 'q';
  /** Options have a second line (skillQ.<key>.desc.<option>). */
  described?: boolean;
}
export interface SkillStep {
  id: 'level' | 'goal' | 'device' | 'language' | 'time';
  fields: readonly SkillField[];
}

export const SKILL_STEPS: readonly SkillStep[] = [
  { id: 'level', fields: [{ key: 'level', ns: 'skillQ', described: true, options: ['none', 'some', 'confident'] }] },
  { id: 'goal', fields: [{ key: 'goal', ns: 'skillQ', described: true, options: ['basics', 'confident', 'certificate'] }] },
  { id: 'device', fields: [{ key: 'device', ns: 'q', options: ['phone', 'shared_computer', 'own_computer'] }] },
  { id: 'language', fields: [{ key: 'language', ns: 'skillQ', options: ['hi', 'en', 'any'] }] },
  {
    id: 'time',
    fields: [
      { key: 'hours', ns: 'q', options: ['lt5', '5to10', '10to20', '20plus'] },
      { key: 'budget', ns: 'q', options: [] }, // a slider of amounts (lib/budget.ts)
    ],
  },
];

export const SKILL_FIELDS: readonly SkillField[] = SKILL_STEPS.flatMap((s) => s.fields);

const valid = (f: SkillField, a: SkillAnswers) => {
  const v = a[f.key];
  return typeof v === 'string' && (f.key === 'budget' ? isBudget(v) : f.options.includes(v));
};

/** Index of the first step with a missing answer, or -1 when every step is answered. */
export const firstOpenStep = (a: SkillAnswers) => SKILL_STEPS.findIndex((s) => s.fields.some((f) => !valid(f, a)));
export const isSkillComplete = (a: SkillAnswers) => firstOpenStep(a) === -1;

/** Keeps only the known answers with known values (what is sent to POST /skill-roadmap/preview). */
export function sanitizeSkillAnswers(a: SkillAnswers): SkillAnswers {
  const out: Record<string, string> = {};
  for (const f of SKILL_FIELDS) if (valid(f, a)) out[f.key] = a[f.key] as string;
  return out as SkillAnswers;
}

/** Locale key for a field's text, e.g. skillText(f, 'title') → "skillQ.level.title" or "q.device.title". */
export const skillText = (f: SkillField, rest: string) => (f.ns === 'q' ? `q.${f.key}.${rest}` : `skillQ.${f.key}.${rest}`);
