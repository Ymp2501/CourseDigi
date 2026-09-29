// Pieces shared by the job roadmap and the skill roadmap: the lit road of course steps, the phone tab bar,
// and the hero's total-cost line.
import { useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { useI18n } from '../i18n';
import type { CourseStatus, RoadmapStep, SkillDepth } from '../api';
import { Check } from './Icons';
import { CourseChips, CourseMore, OpenCourse } from './CourseMeta';

type T = (key: string, vars?: Record<string, string | number>) => string;

/** "Total cost: ₹0 — every course is free" / "Total cost: (about) ₹X (estimate)": the paid courses added up. */
export function totalCostText(t: T, num: (n: number) => string, steps: RoadmapStep[], total: number): string {
  const anyEstimate = steps.some((s) => s.course.costInr > 0 && s.course.costEstimate);
  return total === 0 ? t('roadmap.totalFree') : t(anyEstimate ? 'roadmap.totalAbout' : 'roadmap.total', { cost: num(total) });
}

/** Phone tabs: role=tablist, arrow keys / Home / End move between tabs (automatic activation). */
export function Tabs<K extends string>({ tabs, label, panels }: { tabs: ReadonlyArray<readonly [K, string]>; label: string; panels: Record<K, ReactNode> }) {
  const keys = tabs.map(([k]) => k);
  const [tab, setTab] = useState<K>(keys[0]);
  const refs = useRef<Partial<Record<K, HTMLButtonElement | null>>>({});
  const onKey = (e: KeyboardEvent) => {
    const i = keys.indexOf(tab);
    const n = keys.length;
    const to = e.key === 'ArrowRight' ? (i + 1) % n : e.key === 'ArrowLeft' ? (i + n - 1) % n : e.key === 'Home' ? 0 : e.key === 'End' ? n - 1 : -1;
    if (to < 0) return;
    e.preventDefault();
    setTab(keys[to]);
    refs.current[keys[to]]?.focus();
  };
  return (
    <div className="rm rm--tabs">
      <div className="tabs" role="tablist" aria-label={label}>
        {tabs.map(([k, text]) => (
          <button
            key={k} ref={(el) => (refs.current[k] = el)} type="button" role="tab" id={`tab-${k}`}
            aria-selected={tab === k} aria-controls={`panel-${k}`} tabIndex={tab === k ? 0 : -1}
            className="tabs__tab" onClick={() => setTab(k)} onKeyDown={onKey}
          >
            {text}
          </button>
        ))}
      </div>
      {keys.map((k) => (
        <section key={k} role="tabpanel" id={`panel-${k}`} aria-labelledby={`tab-${k}`} tabIndex={0} hidden={tab !== k} className="tabs__panel">
          {panels[k]}
        </section>
      ))}
    </div>
  );
}

type StepState = 'done' | 'started' | 'todo';
const stateOf = (s?: CourseStatus): StepState => (s === 'finished' ? 'done' : s === 'in_progress' ? 'started' : 'todo');
type Step = RoadmapStep & { depth?: SkillDepth };

/**
 * The course steps as a lit road: each step is a small glowing gate; the road between gates is blue with marigold
 * dashes, and fills marigold up to the learner's progress (finished steps light their stretch, a started one half).
 */
export function Road({ steps, status }: { steps: Step[]; status: Map<string, CourseStatus> }) {
  const states = steps.map((s) => stateOf(status.get(s.course.id)));
  const next = states.findIndex((s) => s !== 'done');
  return (
    <ol className="road">
      {steps.map((s, i) => <StepCard key={s.course.id} step={s} n={i + 1} state={states[i]} next={i === next} />)}
    </ol>
  );
}

function StepCard({ step, n, state, next }: { step: Step; n: number; state: StepState; next: boolean }) {
  const { t, pick } = useI18n();
  const c = step.course;
  return (
    <li className={`road__step is-${state}${next ? ' is-next' : ''}`}>
      <span className="gate" aria-hidden="true">{state === 'done' ? <Check /> : n}</span>
      <article className="step__card">
        <p className="visually-hidden">{t('roadmap.stepN', { n })}</p>
        {step.depth && <p className={`depth depth--${step.depth}`}>{t(`skillPath.depth.${step.depth}`)}</p>}
        <h3 className="step__title">{pick(c.title)}</h3>
        <p className="step__provider">
          {c.provider}
          {state !== 'todo' && <span className={`state-tag state-tag--${state}`}>{t(`progress.status.${state === 'done' ? 'finished' : 'in_progress'}`)}</span>}
        </p>
        <CourseChips course={c} duration={t(step.weeks === 1 ? 'roadmap.weeksOne' : 'roadmap.weeksMany', { n: step.weeks })} />
        <div className="cfoot">
          <CourseMore course={c}>
            {step.after.length > 0 && <div><dt>{t('roadmap.after')}</dt><dd>{step.after.map(pick).join(', ')}</dd></div>}
            {c.costInr > 0 && c.whyPaid && (
              <div>
                <dt>{t('roadmap.whyPaid')}</dt>
                <dd>
                  {pick(c.whyPaid)}
                  {step.freeAlternative && <> <strong>{t('roadmap.freeOption')}</strong> {pick(step.freeAlternative.title)}</>}
                </dd>
              </div>
            )}
          </CourseMore>
          <OpenCourse url={c.url} provider={c.provider} />
        </div>
      </article>
    </li>
  );
}
