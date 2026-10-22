// Onboarding questions as data. Order, conditions and options live here, so product
// changes don't need screen code changes. All visible text lives in the locale files:
//   q.<id>.title, q.<id>.help, q.<id>.short (label in answer summaries),
//   q.<id>.opt.<option>, and q.<id>.desc.<option> when `described` is true (or the option is in `hints`).
// A question with `variant` uses q.<id>.title_<variant> / q.<id>.help_<variant> instead.
import type { Answers } from '../api/types';
import { isBudget } from '../lib/budget';

export type QuestionId = keyof Answers;
export type QuestionKind = 'single' | 'multi' | 'skills' | 'city' | 'budget';

export interface Question {
  id: QuestionId;
  kind: QuestionKind;
  options?: readonly string[];
  /** Options that depend on earlier answers (wins over `options`). */
  optionsFor?: (a: Answers) => readonly string[];
  /** Only these options have a second line (q.<id>.desc.<option>). */
  hints?: readonly string[];
  /** Picks a title/help text variant from earlier answers (e.g. ITI vs diploma wording). */
  variant?: (a: Answers) => string | undefined;
  /** Options have a second line of plain-language description. */
  described?: boolean;
  /** Multi-select option that clears the others (e.g. "none"). */
  exclusive?: string;
  /** Shows a "Skip" button that saves an empty answer. */
  skippable?: boolean;
  showIf?: (a: Answers) => boolean;
}

const hasDegree = (a: Answers) => a.qualification === 'graduate' || a.qualification === 'postgraduate';
const hasTrade = (a: Answers) => a.qualification === 'iti' || a.qualification === 'diploma';

// Ids: shared/CONTRACT.md §2 (the back end ignores values that don't match the qualification).
export const ITI_TRADES = [
  'electrician', 'wireman', 'fitter', 'turner', 'machinist', 'welder', 'mechanic_motor_vehicle', 'mechanic_diesel',
  'mechanic_two_wheeler', 'electronics_mechanic', 'refrigeration_ac', 'copa', 'plumber', 'carpenter',
  'draughtsman_civil', 'draughtsman_mechanical', 'sewing_technology', 'cosmetology', 'other',
] as const;
export const DIPLOMA_BRANCHES = [
  'mechanical', 'civil', 'electrical', 'electronics', 'computer_it', 'automobile', 'chemical', 'pharmacy', 'textile', 'other',
] as const;
const tradeOptions = (a: Answers): readonly string[] =>
  a.qualification === 'iti' ? ITI_TRADES : a.qualification === 'diploma' ? DIPLOMA_BRANCHES : [];

export const QUESTIONS: readonly Question[] = [
  { id: 'qualification', kind: 'single', options: ['class12', 'iti', 'diploma', 'graduate', 'engineering', 'postgraduate', 'other'] },
  // ASSUMPTION (see DEVIATIONS.md): subject is only asked for general Graduate / Postgraduate.
  // Engineering already implies the subject; Class 12 / ITI / Diploma have no degree subject.
  // ITI trade / diploma branch: only for ITI and Diploma; the list depends on which.
  {
    id: 'trade', kind: 'single', optionsFor: tradeOptions, showIf: hasTrade,
    variant: (a) => (a.qualification === 'diploma' ? 'diploma' : 'iti'),
    hints: ['mechanic_motor_vehicle', 'refrigeration_ac', 'copa', 'draughtsman_civil', 'draughtsman_mechanical', 'sewing_technology', 'cosmetology', 'electronics', 'computer_it', 'pharmacy', 'other'],
  },
  { id: 'subject', kind: 'single', options: ['commerce', 'arts', 'science', 'computer', 'education', 'other'], showIf: hasDegree },
  {
    id: 'teachingQuals', kind: 'multi', options: ['bed', 'deled', 'ctet', 'stet', 'none'], exclusive: 'none',
    showIf: (a) => hasDegree(a) && a.subject === 'education',
  },
  { id: 'skills', kind: 'skills' },
  { id: 'english', kind: 'single', options: ['low', 'medium', 'high'], described: true },
  { id: 'device', kind: 'single', options: ['phone', 'shared_computer', 'own_computer'] },
  { id: 'cityId', kind: 'city' },
  { id: 'relocation', kind: 'single', options: ['city', 'state', 'india'] },
  { id: 'hours', kind: 'single', options: ['lt5', '5to10', '10to20', '20plus'] },
  // a slider of amounts (lib/budget.ts), not a list of options
  { id: 'budget', kind: 'budget' },
  { id: 'interests', kind: 'multi', options: ['computers', 'people', 'numbers', 'teaching', 'field'], skippable: true },
];

export const questionOptions = (q: Question, a: Answers): readonly string[] => (q.optionsFor ? q.optionsFor(a) : q.options ?? []);

export const visibleQuestions = (a: Answers) => QUESTIONS.filter((q) => !q.showIf || q.showIf(a));

export function isAnswered(q: Question, a: Answers): boolean {
  const v = a[q.id];
  if (v === undefined || v === '') return false;
  // Teaching qualifications need at least one tick ("none" is an option); other lists may be empty.
  if (q.id === 'teachingQuals') return Array.isArray(v) && v.length > 0;
  return true;
}

export const firstUnanswered = (a: Answers) => visibleQuestions(a).find((q) => !isAnswered(q, a));
export const isComplete = (a: Answers) => !firstUnanswered(a);

/** Drops answers to questions that are now hidden (e.g. subject after changing to Class 12), and
 *  answers that are no longer one of the options (e.g. an ITI trade after switching to Diploma). */
export function sanitizeAnswers(a: Answers): Answers {
  const out: Answers = { ...a };
  for (const q of QUESTIONS) {
    if (q.showIf && !q.showIf(a)) delete out[q.id];
    else if (q.kind === 'budget' && out[q.id] !== undefined && !isBudget(out[q.id])) delete out[q.id];
    else if (q.optionsFor && typeof out[q.id] === 'string' && !q.optionsFor(a).includes(out[q.id] as string)) delete out[q.id];
  }
  return out;
}
