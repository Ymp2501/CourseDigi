// The roadmap: hero (title, one-line summary, total cost) → "Your path" first, drawn as a lit road whose finished
// part glows marigold (progress saved on this phone). Phones (<48rem): three tabs — Path · Jobs · My answers.
// Wider screens: the path as the main column, suggested jobs + the job box in a slim side column, answers folded
// away under "Edit my answers".
import { useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { useMedia } from '../lib/useMedia';
import * as api from '../api';
import type { City, CourseStatus, ProgressData, Roadmap, RoadmapStep, RoleMatch } from '../api';
import { firstUnanswered } from '../config/questions';
import { ProfileGate } from '../components/ProfileGate';
import { PageHero } from '../components/PageHero';
import { JobCard, JobCount, SafetyNote, SearchLinks } from '../components/Jobs';
import { Link } from '../lib/router';
import { PillLink } from '../components/PillButton';
import { Chip, Spinner } from '../components/Bits';
import { ArrowRight, Check, CircleDot } from '../components/Icons';
import { CourseChips, CourseMore, OpenCourse } from '../components/CourseMeta';
import { AnswerSummary } from '../components/AnswerSummary';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';
import { Skeleton } from '../components/Skeleton';
import { FieldError } from '../components/Form';

const TABS = ['path', 'jobs', 'answers'] as const;
type Tab = (typeof TABS)[number];
const NO_PROGRESS: ProgressData = { courses: [] };

export default function RoadmapScreen() {
  return (
    <ProfileGate>
      <RoadmapView />
    </ProfileGate>
  );
}

function RoadmapView() {
  const { t, pick, num } = useI18n();
  const session = useSession();
  const { answers, isGuest } = session;
  const [roleId, setRoleId] = useState(session.selectedRoleId);
  const wide = useMedia('(min-width: 48rem)');
  const missing = firstUnanswered(answers);
  const rm = useAsync<Roadmap | null>(
    () => (missing ? Promise.resolve(null) : api.getRoadmap(answers, roleId)),
    [roleId, JSON.stringify(answers)],
  );
  // City name for the job box (also when there are no posts to take it from).
  const city = useAsync<City | null>(() => (answers.cityId ? api.getCity(answers.cityId) : Promise.resolve(null)), [answers.cityId]);
  // Lights the road up to where the learner is (guests have no saved progress).
  const progress = useAsync<ProgressData>(() => (isGuest ? Promise.resolve(NO_PROGRESS) : api.getProgress().catch(() => NO_PROGRESS)), [isGuest]);

  if (missing)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('roadmap.incomplete.title')} body={t('roadmap.incomplete.body')} showHome={false} actions={<PillLink to={`/onboarding/${missing.id}`} arrow>{t('common.continue')}</PillLink>} />
      </div>
    );
  if (!rm.data) {
    if (rm.status === 'error') return <div className="shell narrow page"><ErrorState error={rm.error} onRetry={rm.retry} /></div>;
    return <div className="shell narrow page"><Skeleton label={t('roadmap.loading')} kind="steps" /></div>;
  }

  const r = rm.data;
  if (!r.roles.length)
    return (
      <div className="shell narrow page">
        <StateView
          kind="empty"
          title={t('roadmap.noRoles.title')}
          body={t('roadmap.noRoles.body')}
          actions={<PillLink to="/onboarding/qualification?return=roadmap" arrow>{t('roadmap.editAnswers')}</PillLink>}
        />
      </div>
    );

  // The chosen chip (and its job box) follow a tap at once; the path follows when the new roadmap arrives.
  const currentId = roleId && r.roles.some((x) => x.roleId === roleId) ? roleId : r.selectedRoleId;
  const selected = r.roles.find((x) => x.roleId === currentId)!;
  const pathRole = r.roles.find((x) => x.roleId === r.selectedRoleId) ?? selected;
  // "Total cost": the paid courses added up; "about … (estimate)" when any of them is our estimate
  const anyEstimate = r.steps.some((s) => s.course.costInr > 0 && s.course.costEstimate);
  const totalCost = r.totalCostInr === 0
    ? t('roadmap.totalFree')
    : t(anyEstimate ? 'roadmap.totalAbout' : 'roadmap.total', { cost: num(r.totalCostInr) });
  const choose = (id: string) => {
    setRoleId(id);
    session.selectRole(id).catch(() => undefined); // remembering the choice is nice-to-have
  };
  const status = new Map((progress.data ?? NO_PROGRESS).courses.map((c) => [c.courseId, c.status]));
  const hasJobs = selected.jobsCount !== undefined && !!answers.cityId;

  const path = (
    <>
      <h2 id="path-title" className="rm-h">{t('roadmap.pathTitle')}</h2>
      {r.steps.length ? (
        <>
          <p className="muted rm-help">{t('roadmap.pathHelp', { hours: r.weeklyHours })}</p>
          <Road steps={r.steps} status={status} />
        </>
      ) : (
        <StateView kind="empty" page={false} showHome={false} title={t('roadmap.noCourses.title')} body={t('roadmap.noCourses.body')} />
      )}
      {r.notes.length > 0 && (
        <ul className="notes">
          {r.notes.map((n, i) => <li key={i}>{pick(n)}</li>)}
        </ul>
      )}
      <details className="more more--block">
        <summary>{t('roadmap.gapTitle', { role: pick(pathRole.title) })}</summary>
        <div className="gap">
          <div>
            <h3 className="h4">{t('roadmap.have')}</h3>
            {r.gap.have.length ? (
              <ul className="ticks">{r.gap.have.map((s) => <li key={s.id}><Check className="tick tick--yes" /> {pick(s.name)}</li>)}</ul>
            ) : (
              <p className="muted">{t('roadmap.haveNone')}</p>
            )}
          </div>
          <div>
            <h3 className="h4">{t('roadmap.need')}</h3>
            {r.gap.need.length ? (
              <ul className="ticks">{r.gap.need.map((s) => <li key={s.id}><CircleDot className="tick tick--todo" /> {pick(s.name)}</li>)}</ul>
            ) : (
              <p>{t('roadmap.needNone')}</p>
            )}
          </div>
        </div>
      </details>
      <div className="rm-next">
        {isGuest ? (
          <>
            <p>{t('roadmap.guestTrack')}</p>
            <PillLink to="/start-over" variant="light">{t('startOver.cta')}</PillLink>
          </>
        ) : (
          <>
            <p><strong>{t('roadmap.trackTitle')}</strong> {t('roadmap.trackBody')}</p>
            <PillLink to="/progress" arrow>{t('roadmap.trackCta')}</PillLink>
          </>
        )}
      </div>
    </>
  );

  const jobs = (
    <>
      <h2 id="roles-title" className="rm-h">{t('roadmap.rolesTitle')}</h2>
      <fieldset className="jchips">
        <legend className="field__hint">{t('roadmap.rolesHelp')}</legend>
        <div className="jchips__row">
          {r.roles.map((role) => {
            const on = role.roleId === currentId;
            return (
              <label key={role.roleId} className={`jchip${on ? ' is-checked' : ''}`}>
                <input type="radio" name="role" value={role.roleId} checked={on} onChange={() => choose(role.roleId)} />
                {on && <Check className="jchip__tick" />}
                <span>{pick(role.title)}</span>
                {role.fit === 'stretch' && <span className="visually-hidden"> ({t('roadmap.stretch')})</span>}
              </label>
            );
          })}
        </div>
      </fieldset>
      <div className="jobbox">
        <p className="jobbox__why">
          <strong>{pick(selected.title)}.</strong> {pick(selected.reason)} <span className="muted">{pick(selected.demand)}</span>
        </p>
        {selected.fit === 'stretch' && <p className="jobbox__flag"><Chip tone="warn">{t('roadmap.stretch')}</Chip></p>}
        {hasJobs && <RoleJobs role={selected} city={city.data ?? null} cityId={answers.cityId!} />}
      </div>
      {hasJobs && <SafetyNote />}
    </>
  );

  const answersPanel = (
    <>
      <h2 id="answers-title" className="visually-hidden">{t('roadmap.answersTitle')}</h2>
      <p className="muted">{t('roadmap.answersHelp')}</p>
      <AnswerSummary answers={answers} returnTo="roadmap" />
    </>
  );

  return (
    <>
      <PageHero
        eyebrow={t('roadmap.eyebrow')}
        title={t('roadmap.title')}
        lead={
          <>
            <span>{r.steps.length
              ? t('roadmap.summary', { role: pick(pathRole.title), n: r.steps.length, weeks: r.totalWeeks, hours: r.weeklyHours })
              : t('roadmap.summaryNoCourses', { role: pick(pathRole.title) })}</span>
            {r.steps.length > 0 && <span className="phero__cost">{totalCost}</span>}
          </>
        }
      />
      <div className="shell page">
        <header className="page-head">
          <p role="status" className="muted">
            {rm.status === 'loading' && <><Spinner /> {t('roadmap.updating')}</>}
          </p>
          {rm.status === 'error' && <div role="alert"><FieldError>{t(errorMessageKey(rm.error))}</FieldError></div>}
        </header>
        {wide ? (
          <div className="rm">
            <section className="rm__main" aria-labelledby="path-title">{path}</section>
            <section className="rm__side" aria-labelledby="roles-title">{jobs}</section>
            <details className="more more--block rm__answers">
              <summary>{t('roadmap.editMine')}</summary>
              {answersPanel}
            </details>
          </div>
        ) : (
          <Tabs panels={{ path, jobs, answers: answersPanel }} />
        )}
      </div>
    </>
  );
}

/** Phone tabs: role=tablist, arrow keys / Home / End move between tabs (automatic activation). */
function Tabs({ panels }: { panels: Record<Tab, ReactNode> }) {
  const { t } = useI18n();
  const [tab, setTab] = useState<Tab>('path');
  const refs = useRef<Partial<Record<Tab, HTMLButtonElement | null>>>({});
  const onKey = (e: KeyboardEvent) => {
    const i = TABS.indexOf(tab);
    const to = e.key === 'ArrowRight' ? (i + 1) % TABS.length : e.key === 'ArrowLeft' ? (i + TABS.length - 1) % TABS.length
      : e.key === 'Home' ? 0 : e.key === 'End' ? TABS.length - 1 : -1;
    if (to < 0) return;
    e.preventDefault();
    setTab(TABS[to]);
    refs.current[TABS[to]]?.focus();
  };
  return (
    <div className="rm rm--tabs">
      <div className="tabs" role="tablist" aria-label={t('roadmap.tabsLabel')}>
        {TABS.map((k) => (
          <button
            key={k} ref={(el) => (refs.current[k] = el)} type="button" role="tab" id={`tab-${k}`}
            aria-selected={tab === k} aria-controls={`panel-${k}`} tabIndex={tab === k ? 0 : -1}
            className="tabs__tab" onClick={() => setTab(k)} onKeyDown={onKey}
          >
            {t(`roadmap.tab.${k}`)}
          </button>
        ))}
      </div>
      {TABS.map((k) => (
        <section key={k} role="tabpanel" id={`panel-${k}`} aria-labelledby={`tab-${k}`} tabIndex={0} hidden={tab !== k} className="tabs__panel">
          {panels[k]}
        </section>
      ))}
    </div>
  );
}

/** The selected job only: the count (number shown once), any listings, one line of search links, the Jobs page. */
function RoleJobs({ role, city, cityId }: { role: RoleMatch; city: City | null; cityId: string }) {
  const { t, pick } = useI18n();
  const jobs = role.recentJobs ?? [];
  const n = role.jobsCount ?? 0;
  const name = city ? pick(city.name) : jobs[0] ? pick(jobs[0].cityName) : '';
  return (
    <>
      <JobCount as="h3" n={n} city={name} days={30} />
      {n > 0 && <p className="muted jobbox__sample">{t('jobs.sample')}</p>}
      {jobs.length > 0 && (
        <ul className="jobbox__list">
          {jobs.slice(0, 3).map((j) => <li key={j.id}><JobCard job={j} /></li>)}
        </ul>
      )}
      <SearchLinks links={role.searchLinks ?? []} />
      <Link className="text-link" to={`/jobs?city=${encodeURIComponent(cityId)}&role=${encodeURIComponent(role.roleId)}`}>
        {t('jobs.openPage')} <ArrowRight />
      </Link>
    </>
  );
}

type StepState = 'done' | 'started' | 'todo';
const stateOf = (s?: CourseStatus): StepState => (s === 'finished' ? 'done' : s === 'in_progress' ? 'started' : 'todo');

/**
 * The course steps as a lit road: each step is a small glowing gate; the road between gates is blue with marigold
 * dashes, and fills marigold up to the learner's progress (finished steps light their stretch, a started one half).
 */
function Road({ steps, status }: { steps: RoadmapStep[]; status: Map<string, CourseStatus> }) {
  const states = steps.map((s) => stateOf(status.get(s.course.id)));
  const next = states.findIndex((s) => s !== 'done');
  return (
    <ol className="road">
      {steps.map((s, i) => <StepCard key={s.course.id} step={s} n={i + 1} state={states[i]} next={i === next} />)}
    </ol>
  );
}

function StepCard({ step, n, state, next }: { step: RoadmapStep; n: number; state: StepState; next: boolean }) {
  const { t, pick } = useI18n();
  const c = step.course;
  return (
    <li className={`road__step is-${state}${next ? ' is-next' : ''}`}>
      <span className="gate" aria-hidden="true">{state === 'done' ? <Check /> : n}</span>
      <article className="step__card">
        <p className="visually-hidden">{t('roadmap.stepN', { n })}</p>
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
