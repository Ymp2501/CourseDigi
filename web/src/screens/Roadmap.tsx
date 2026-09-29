import { useState } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import * as api from '../api';
import type { City, Roadmap, RoadmapStep, RoleMatch } from '../api';
import { firstUnanswered } from '../config/questions';
import { ProfileGate } from '../components/ProfileGate';
import { PageHero } from '../components/PageHero';
import { JobCard, SafetyNote, SearchLinks } from '../components/Jobs';
import { Link } from '../lib/router';
import { Pill, PillLink } from '../components/PillButton';
import { Chip, Spinner } from '../components/Bits';
import { ArrowRight, ArrowUpRight, Check, CircleDot } from '../components/Icons';
import { CourseMeta } from '../components/CourseMeta';
import { AnswerSummary } from '../components/AnswerSummary';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';
import { FieldError } from '../components/Form';

/** Show the best few jobs first; the rest are one tap away (keeps the page short on phones). */
const ROLES_SHOWN = 4;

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
  const [showAllRoles, setShowAllRoles] = useState(false);
  const missing = firstUnanswered(answers);
  const rm = useAsync<Roadmap | null>(
    () => (missing ? Promise.resolve(null) : api.getRoadmap(answers, roleId)),
    [roleId, JSON.stringify(answers)],
  );
  // City name for the job blocks (also when there are no posts to take it from).
  const city = useAsync<City | null>(() => (answers.cityId ? api.getCity(answers.cityId) : Promise.resolve(null)), [answers.cityId]);

  if (missing)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('roadmap.incomplete.title')} body={t('roadmap.incomplete.body')} showHome={false} actions={<PillLink to={`/onboarding/${missing.id}`} arrow>{t('common.continue')}</PillLink>} />
      </div>
    );
  if (!rm.data) {
    if (rm.status === 'error') return <div className="shell narrow page"><ErrorState error={rm.error} onRetry={rm.retry} /></div>;
    return <div className="shell narrow page"><StateView kind="loading" title={t('roadmap.loading')} /></div>;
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

  const selected = r.roles.find((x) => x.roleId === r.selectedRoleId)!;
  // "Total cost": the paid courses added up; "about … (estimate)" when any of them is our estimate
  const anyEstimate = r.steps.some((s) => s.course.costInr > 0 && s.course.costEstimate);
  const totalCost = r.totalCostInr === 0
    ? t('roadmap.totalFree')
    : t(anyEstimate ? 'roadmap.totalAbout' : 'roadmap.total', { cost: num(r.totalCostInr) });
  const choose = (id: string) => {
    setRoleId(id);
    session.selectRole(id).catch(() => undefined); // remembering the choice is nice-to-have
  };

  return (
    <>
    <PageHero
      eyebrow={t('roadmap.eyebrow')}
      title={t('roadmap.title')}
      lead={r.steps.length
        ? `${t('roadmap.summary', { role: pick(selected.title), n: r.steps.length, weeks: r.totalWeeks, hours: r.weeklyHours })} ${totalCost}`
        : t('roadmap.summaryNoCourses', { role: pick(selected.title) })}
    />
    <div className="shell page">
      <header className="page-head">
        <p role="status" className="muted">
          {rm.status === 'loading' && <><Spinner /> {t('roadmap.updating')}</>}
        </p>
        {rm.status === 'error' && <div role="alert"><FieldError>{t(errorMessageKey(rm.error))}</FieldError></div>}
      </header>

      <div className="roadmap">
        <section aria-labelledby="roles-title" className="roadmap__roles">
          <h2 id="roles-title">{t('roadmap.rolesTitle')}</h2>
          <fieldset className="choices">
            <legend className="field__hint">{t('roadmap.rolesHelp')}</legend>
            <div className="role-list">
              {r.roles.filter((role, i) => showAllRoles || i < ROLES_SHOWN || role.roleId === r.selectedRoleId).map((role) => (
                <div key={role.roleId} className="role-item">
                  <label className={`role-card ${role.roleId === r.selectedRoleId ? 'is-checked' : ''}`}>
                    <input type="radio" name="role" value={role.roleId} checked={role.roleId === r.selectedRoleId} onChange={() => choose(role.roleId)} />
                    <span className="role-card__body">
                      <span className="role-card__title">{pick(role.title)}</span>
                      <span className="role-card__reason">{pick(role.reason)}</span>
                      <span className="role-card__demand">{pick(role.demand)}</span>
                      {role.fit === 'stretch' && <Chip tone="warn">{t('roadmap.stretch')}</Chip>}
                    </span>
                  </label>
                  <RoleJobs role={role} city={city.data ?? null} cityId={answers.cityId} open={role.roleId === r.selectedRoleId} />
                </div>
              ))}
            </div>
          </fieldset>
          {!showAllRoles && r.roles.length > ROLES_SHOWN && (
            <Pill variant="light" onClick={() => setShowAllRoles(true)}>
              {t('roadmap.moreRoles', { n: r.roles.length - ROLES_SHOWN })}
            </Pill>
          )}
        </section>

        <div className="roadmap__main">
          <section aria-labelledby="gap-title" className="card card--soft">
            <h2 id="gap-title">{t('roadmap.gapTitle', { role: pick(selected.title) })}</h2>
            <div className="gap">
              <div>
                <h3 className="h4">{t('roadmap.have')}</h3>
                {r.gap.have.length ? (
                  <ul className="ticks">
                    {r.gap.have.map((s) => (
                      <li key={s.id}><Check className="tick tick--yes" /> {pick(s.name)}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">{t('roadmap.haveNone')}</p>
                )}
              </div>
              <div>
                <h3 className="h4">{t('roadmap.need')}</h3>
                {r.gap.need.length ? (
                  <ul className="ticks">
                    {r.gap.need.map((s) => (
                      <li key={s.id}><CircleDot className="tick tick--todo" /> {pick(s.name)}</li>
                    ))}
                  </ul>
                ) : (
                  <p>{t('roadmap.needNone')}</p>
                )}
              </div>
            </div>
          </section>

          {r.notes.length > 0 && (
            <ul className="notes">
              {r.notes.map((n, i) => <li key={i}>{pick(n)}</li>)}
            </ul>
          )}

          <section aria-labelledby="path-title">
            <h2 id="path-title">{t('roadmap.pathTitle')}</h2>
            {r.steps.length ? (
              <>
                <p className="muted">{t('roadmap.pathHelp', { hours: r.weeklyHours })}</p>
                <ol className="path">
                  {r.steps.map((s, i) => <StepCard key={s.course.id} step={s} n={i + 1} />)}
                </ol>
              </>
            ) : (
              <StateView kind="empty" page={false} showHome={false} title={t('roadmap.noCourses.title')} body={t('roadmap.noCourses.body')} />
            )}
          </section>

          <section className="card card--soft stack">
            {isGuest ? (
              <>
                <p>{t('roadmap.guestTrack')}</p>
                <PillLink to="/start-over" variant="light">{t('startOver.cta')}</PillLink>
              </>
            ) : (
              <>
                <h2 className="h3">{t('roadmap.trackTitle')}</h2>
                <p>{t('roadmap.trackBody')}</p>
                <PillLink to="/progress" arrow>{t('roadmap.trackCta')}</PillLink>
              </>
            )}
          </section>

          <section aria-labelledby="answers-title">
            <h2 id="answers-title">{t('roadmap.answersTitle')}</h2>
            <p className="muted">{t('roadmap.answersHelp')}</p>
            <AnswerSummary answers={answers} returnTo="roadmap" />
          </section>
        </div>
      </div>
    </div>
    </>
  );
}

/**
 * Under each suggested role: how many posts we found for it in the learner's city in the last 30 days, any
 * official/employer listings, and "Search on <site>" buttons (we link to the posts; we don't copy them).
 */
function RoleJobs({ role, city, cityId, open }: { role: RoleMatch; city: City | null; cityId?: string; open: boolean }) {
  const { t, pick, num } = useI18n();
  if (role.jobsCount === undefined || !cityId) return null; // the API didn't send job data
  const jobs = role.recentJobs ?? [];
  const n = role.jobsCount;
  const name = city ? pick(city.name) : jobs[0] ? pick(jobs[0].cityName) : '';
  return (
    <details className="role-jobs" open={open}>
      <summary>
        <span>{t('jobs.roadmapTitle', { city: name })}</span>
        <span className="role-jobs__n">{num(n)}</span>
      </summary>
      <p className="role-jobs__count">
        {n ? t('jobs.found', { n: num(n), city: name, days: 30 }) : t('jobs.roadmapNone', { city: name })}
        {n > 0 && <span className="muted"> {t('jobs.sample')}</span>}
      </p>
      <SafetyNote compact />
      {jobs.length > 0 && (
        <ul className="role-jobs__list">
          {jobs.slice(0, 3).map((j) => <li key={j.id}><JobCard job={j} /></li>)}
        </ul>
      )}
      <SearchLinks links={role.searchLinks ?? []} compact />
      <Link className="text-link" to={`/jobs?city=${encodeURIComponent(cityId)}&role=${encodeURIComponent(role.roleId)}`}>
        {t('jobs.openPage')} <ArrowRight />
      </Link>
    </details>
  );
}

function StepCard({ step, n }: { step: RoadmapStep; n: number }) {
  const { t, pick } = useI18n();
  const c = step.course;
  return (
    <li className="step">
      <span className="step__num" aria-hidden="true">{n}</span>
      <article className="step__card">
        <p className="visually-hidden">{t('roadmap.stepN', { n })}</p>
        <h3 className="step__title">{pick(c.title)}</h3>
        <p className="step__provider">{c.provider}</p>
        <CourseMeta course={c} weeks={step.weeks} />
        <dl className="facts">
          <div><dt>{t('roadmap.certificate')}</dt><dd>{pick(c.credential)} <span className="muted">({t(`roadmap.recognition.${c.recognition}`)})</span></dd></div>
          {/* a paid course's cost note is inside "How is this worked out?" (CourseMeta) */}
          {c.costNote && c.costInr === 0 && <div><dt>{t('roadmap.costNote')}</dt><dd>{pick(c.costNote)}</dd></div>}
          {step.after.length > 0 && <div><dt>{t('roadmap.after')}</dt><dd>{step.after.map(pick).join(', ')}</dd></div>}
        </dl>
        {c.costInr > 0 && c.whyPaid && (
          <div className="why-paid">
            <p className="why-paid__title">{t('roadmap.whyPaid')}</p>
            <p>{pick(c.whyPaid)}</p>
            {step.freeAlternative && <p><strong>{t('roadmap.freeOption')}</strong> {pick(step.freeAlternative.title)}</p>}
          </div>
        )}
        <a className="text-link" href={c.url} target="_blank" rel="noopener noreferrer">
          {t('roadmap.open', { provider: c.provider })} <ArrowUpRight />
          <span className="visually-hidden">{t('common.newTab')}</span>
        </a>
      </article>
    </li>
  );
}
