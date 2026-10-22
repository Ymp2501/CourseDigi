// Read-only list of every answer, each with an "Edit" link that opens that one question
// and comes back here after saving.
import { useI18n } from '../i18n';
import { useAsync } from '../lib/useAsync';
import * as api from '../api';
import type { Answers } from '../api';
import { visibleQuestions, type Question } from '../config/questions';
import { useBudgetLabel } from './BudgetSlider';

/** returnTo 'plan': edits that job plan (planId) and comes back to #/plans/:planId; 'settings': "my job plan". */
export function AnswerSummary({ answers, returnTo, planId }: { answers: Answers; returnTo: 'plan' | 'settings'; planId?: string }) {
  const { t, pick } = useI18n();
  const budgetLabel = useBudgetLabel();
  // Names for skill ids and the city id. If these fail we still show something readable.
  const extra = useAsync(
    () => Promise.all([api.getSkillsConfig(), answers.cityId ? api.getCity(answers.cityId) : Promise.resolve(null)]),
    [answers.cityId],
  );

  const format = (q: Question): string => {
    const v = answers[q.id];
    if (v === undefined) return t('common.notAnswered');
    const needsNames = q.kind === 'city' || (q.kind === 'skills' && Array.isArray(v) && v.length > 0);
    if (needsNames && !extra.data && extra.status === 'loading') return t('common.loading');
    if (q.kind === 'city') {
      const c = extra.data?.[1];
      return c ? `${pick(c.name)}, ${pick(c.state)}` : String(v);
    }
    if (Array.isArray(v)) {
      if (!v.length) return t('common.none');
      if (q.kind === 'skills') {
        const byId = new Map(extra.data?.[0].skills.map((s) => [s.id, pick(s.label)]));
        return v.map((id) => byId.get(id) ?? id).join(', ');
      }
      return v.map((o) => t(`q.${q.id}.opt.${o}`)).join(', ');
    }
    if (q.kind === 'budget') return budgetLabel(v);
    return t(`q.${q.id}.opt.${v}`);
  };

  return (
    <dl className="summary">
      {visibleQuestions(answers).map((q) => (
        <div key={q.id} className="summary__row">
          <dt>{t(`q.${q.id}.short`)}</dt>
          <dd>
            <span>{format(q)}</span>
            <a className="summary__edit" href={`#/onboarding/${q.id}?return=${returnTo}${planId ? `&plan=${encodeURIComponent(planId)}` : ''}`} aria-label={t('common.editThis', { what: t(`q.${q.id}.short`) })}>
              {t('common.edit')}
            </a>
          </dd>
        </div>
      ))}
    </dl>
  );
}
