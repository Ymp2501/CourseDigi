// The course budget as a slider (lib/budget.ts has the stops). Shows the amount in big text and, under it, what
// that amount changes in the plan. Used by the job questions and the "learn a skill" questions.
import { useEffect, useId, type ReactNode } from 'react';
import { useI18n } from '../i18n';
import { BUDGET_STOPS, budgetIndex, budgetInr, isBudget } from '../lib/budget';
import { FieldError } from './Form';

// Labels under the slider: Free · ₹2,000 · ₹5,000 · ₹10,000 · ₹15,000 · ₹20,000+ (no limit). Tapping one jumps there.
const stopAt = (inr: number) => BUDGET_STOPS.indexOf(String(inr));
const TICKS = [0, stopAt(2000), stopAt(5000), stopAt(10000), stopAt(15000), BUDGET_STOPS.length - 1];
const WIDE_ONLY = new Set([stopAt(2000), stopAt(15000)]); // hidden on narrow phones so labels don't overlap

/** "₹0: free courses only", "Up to ₹5,000", "No limit (…)": also used in the answer summaries. */
export function useBudgetLabel() {
  const { t, num } = useI18n();
  return (b: string | undefined) => {
    const v = budgetInr(b);
    return v === 0 ? t('q.budget.free') : v === Infinity ? t('q.budget.any') : t('q.budget.upTo', { amount: num(v) });
  };
}

export function BudgetSlider({ legend, hint, name, value, onChange, error }: {
  legend: ReactNode;
  hint?: ReactNode;
  name: string;
  value: string | undefined;
  onChange(v: string): void;
  error?: string;
}) {
  const { t, num } = useI18n();
  const label = useBudgetLabel();
  const id = useId();
  const valid = isBudget(value);
  // Nothing chosen yet: the slider starts at ₹0, and that counts as the answer.
  useEffect(() => {
    if (!valid) onChange('0');
  }, [valid]); // eslint-disable-line react-hooks/exhaustive-deps

  const idx = budgetIndex(value);
  const last = BUDGET_STOPS.length - 1;
  const v = budgetInr(value);
  const tip = v === 0 ? t('q.budget.hintFree') : v === Infinity ? t('q.budget.hintAny') : t('q.budget.hintSome', { amount: num(v) });
  const tick = (i: number) => (i === 0 ? t('q.budget.tickFree') : i === last ? `₹${num(budgetInr(BUDGET_STOPS[last - 1]))}+` : `₹${num(budgetInr(BUDGET_STOPS[i]))}`);
  const describedBy = [hint ? `${id}-hint` : '', `${id}-tip`, error ? `${id}-err` : ''].filter(Boolean).join(' ');

  return (
    <fieldset className="choices budget" aria-describedby={describedBy}>
      <legend className="choices__legend">{legend}</legend>
      {hint && <p id={`${id}-hint`} className="field__hint">{hint}</p>}
      <div className={`budget__box ${v === 0 ? 'is-free' : ''}`}>
        <p className="budget__amount" aria-hidden="true">{label(value)}</p>
        <div className="budget__track" style={{ ['--p' as string]: idx / last }}>
          <input
            type="range"
            className="budget__range"
            name={name}
            min={0}
            max={last}
            step={1}
            value={idx}
            aria-label={typeof legend === 'string' ? legend : t('q.budget.short')}
            aria-valuetext={label(value)}
            onChange={(e) => onChange(BUDGET_STOPS[Number(e.target.value)])}
          />
          <div className="budget__ticks" aria-hidden="true">
            {TICKS.map((i) => (
              <button key={i} type="button" tabIndex={-1} className={`budget__tick ${i === idx ? 'is-on' : ''} ${WIDE_ONLY.has(i) ? 'budget__tick--wide' : ''}`} style={{ ['--t' as string]: i / last }} onClick={() => onChange(BUDGET_STOPS[i])}>
                {tick(i)}
              </button>
            ))}
          </div>
        </div>
        <p id={`${id}-tip`} className="budget__tip">{tip}</p>
      </div>
      {error && <FieldError id={`${id}-err`}>{error}</FieldError>}
    </fieldset>
  );
}
