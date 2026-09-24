// Onboarding questions as data. Order, conditions and options live here, so product
// changes don't need screen code changes. All visible text lives in the locale files:
//   q.<id>.title, q.<id>.help, q.<id>.short (label in answer summaries),
//   q.<id>.opt.<option>, and q.<id>.desc.<option> when `described` is true.
import type { Answers } from '../api/types';

export type QuestionId = keyof Answers;
export type QuestionKind = 'single' | 'multi' | 'skills' | 'city';

export interface Question {
  id: QuestionId;
  kind: QuestionKind;
  options?: readonly string[];
  /** Options have a second line of plain-language description. */
  described?: boolean;
  /** Multi-select option that clears the others (e.g. "none"). */
  exclusive?: string;
  /** Shows a "Skip" button that saves an empty answer. */
  skippable?: boolean;
  showIf?: (a: Answers) => boolean;
}

const hasDegree = (a: Answers) => a.qualification === 'graduate' || a.qualification === 'postgraduate';

export const QUESTIONS: readonly Question[] = [
  { id: 'qualification', kind: 'single', options: ['class12', 'iti', 'diploma', 'graduate', 'engineering', 'postgraduate', 'other'] },
  // ASSUMPTION (see DEVIATIONS.md): subject is only asked for general Graduate / Postgraduate.
  // Engineering already implies the subject; Class 12 / ITI / Diploma have no degree subject.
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
  { id: 'budget', kind: 'single', options: ['0', '1000', '5000', 'more'] },
  { id: 'interests', kind: 'multi', options: ['computers', 'people', 'numbers', 'teaching', 'field'], skippable: true },
];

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

/** Drops answers to questions that are now hidden (e.g. subject after changing to Class 12). */
export function sanitizeAnswers(a: Answers): Answers {
  const out: Answers = { ...a };
  for (const q of QUESTIONS) if (q.showIf && !q.showIf(a)) delete out[q.id];
  return out;
}
