// The course budget (for the next 6 months), chosen on a slider. Stored as rupees in digits ("0", "1500", "7500")
// or "more" (no limit). Older answers used bands ("2000", "5000", "10000", "more", and "1000" before that); they are
// plain amounts too, so they keep working. The recommender (web mock and back end) uses the amount as the exact cap.
import type { Budget } from '../api/types';

/** Slider stops: finer steps where most people are, then bigger ones. The last stop is "no limit". */
export const BUDGET_STOPS: readonly Budget[] = ['0', '500', '1000', '1500', '2000', '3000', '4000', '5000', '7500', '10000', '15000', '20000', 'more'];

/** A valid saved budget: rupees in digits, or "more". */
export const isBudget = (b: unknown): b is string => typeof b === 'string' && (b === 'more' || /^\d{1,7}$/.test(b));

/** The cap in rupees (Infinity for "more"); unknown or empty → 0 (free courses only). */
export function budgetInr(b: string | undefined): number {
  if (b === 'more') return Infinity;
  return b && /^\d{1,7}$/.test(b) ? Number(b) : 0;
}

/** The slider position for a saved answer: the nearest stop not above it. */
export function budgetIndex(b: string | undefined): number {
  const v = budgetInr(b);
  let i = 0;
  BUDGET_STOPS.forEach((s, k) => {
    if (budgetInr(s) <= v) i = k;
  });
  return i;
}
