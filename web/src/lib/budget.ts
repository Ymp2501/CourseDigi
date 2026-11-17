// The course budget (for the next 6 months), chosen on a slider. Stored as rupees in digits ("0", "1500", "7500")
// or "more" (no limit). Older answers used bands ("2000", "5000", "10000", "more", and "1000" before that); they are
// plain amounts too, so they keep working. The recommender (web mock and back end) uses the amount as the exact cap.
import type { Budget } from '../api/types';

/** Slider step in rupees: every ₹500, so any amount like ₹6,000 or ₹12,500 can be chosen. */
export const BUDGET_STEP = 500;
/** The highest amount on the slider; the stop after it is "no limit" ("more"). */
export const BUDGET_MAX = 20000;
/** Slider stops: ₹0, ₹500, ₹1,000 … ₹20,000, then "no limit". */
export const BUDGET_STOPS: readonly Budget[] = [
  ...Array.from({ length: BUDGET_MAX / BUDGET_STEP + 1 }, (_, i) => String(i * BUDGET_STEP)),
  'more',
];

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
