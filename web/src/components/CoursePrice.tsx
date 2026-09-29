import { useI18n } from '../i18n';
import type { Course } from '../api';
import { Chip } from './Bits';

type Priced = Pick<Course, 'costInr' | 'costType' | 'costEstimate' | 'monthlyInr' | 'months' | 'yearlyInr' | 'years' | 'freeTrialDays' | 'financialAid' | 'auditFree' | 'costNote'>;

/** The cost chip: FREE (green), or the TOTAL cost — "₹12,000 total", "about ₹12,000 total" when it is our estimate. */
export function PriceChip({ course: c }: { course: Priced }) {
  const { t, num } = useI18n();
  if (c.costInr === 0) return <Chip tone="free">{t('roadmap.free')}</Chip>;
  return <Chip tone="paid">{t(c.costEstimate ? 'cost.totalAbout' : 'cost.total', { amount: num(c.costInr) })}</Chip>;
}

/** Sentences that explain how a paid course's total is made up (monthly × months, exam fee, per year, …). */
export function useCostLines(c: Priced): string[] {
  const { t, pick, num } = useI18n();
  if (!(c.costInr > 0)) return [];
  const out: string[] = [];
  const type = c.costType ?? 'one_time';
  if (type === 'subscription') {
    const m = c.months && c.months.length === 2 ? c.months : null;
    if (c.monthlyInr && m) {
      const months = m[0] === m[1] ? `${m[0]}` : `${m[0]}–${m[1]}`;
      out.push(t(c.costEstimate ? 'cost.sub.rate' : 'cost.sub.rateExact', { monthly: num(c.monthlyInr), months }));
      const counted = Math.round(c.costInr / c.monthlyInr);
      if (counted >= 1) out.push(t('cost.sub.counted', { n: counted }));
    }
    out.push(c.freeTrialDays ? t('cost.sub.trial', { days: c.freeTrialDays }) : t('cost.sub.monthly'));
  } else if (type === 'per_exam') {
    out.push(t('cost.perExam'));
  } else if (type === 'per_year') {
    if (c.yearlyInr && c.years) out.push(t(c.years === 1 ? 'cost.perYearOne' : 'cost.perYear', { yearly: num(c.yearlyInr), years: c.years }));
    else out.push(t('cost.perYearPlain'));
  } else {
    out.push(t('cost.oneTime'));
  }
  if (c.costEstimate && type !== 'subscription') out.push(t('cost.estimate'));
  if (c.financialAid) out.push(t('cost.aid'));
  if (c.auditFree) out.push(t('cost.audit'));
  if (c.costNote) out.push(pick(c.costNote));
  return out;
}

/**
 * "How is this worked out?" — a small closed disclosure under a paid course's chips, so cards stay short.
 * Renders nothing for free courses.
 */
export function CostHow({ course }: { course: Priced }) {
  const { t, lang } = useI18n();
  const lines = useCostLines(course);
  const end = lang === 'hi' ? '।' : '.';
  if (!lines.length) return null;
  return (
    <details className="cost-how">
      <summary>{t('cost.how')}</summary>
      <p>{lines.map((l) => (/[.!?।]$/.test(l.trim()) ? l.trim() : `${l.trim()}${end}`)).join(' ')}</p>
    </details>
  );
}
