// A plan's page. #/plans/:planId opens that plan; #/roadmap opens the plan used last (my job plan for most people).
// Job plans: hero (title, one-line summary, total cost) → "Your path" first, drawn as a lit road whose finished
// part glows marigold (progress saved on this phone). Phones (<48rem): three tabs — Path · Jobs · My answers.
// Wider screens: the path as the main column, suggested jobs + the job box in a slim side column, answers folded
// away under "Edit my answers". Skill plans render ./SkillRoadmap (its own chunk) with the same road.
import { Suspense, useEffect, useState } from 'react';
import { lazyRetry } from '../lib/lazyRetry';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { useMedia } from '../lib/useMedia';
import * as api from '../api';
import type { City, JobPlan, ProgressData, Roadmap, RoleMatch } from '../api';
import { firstUnanswered } from '../config/questions';
import { ProfileGate } from '../components/ProfileGate';
import { PageHero } from '../components/PageHero';
import { JobCard, JobCount, SafetyNote, SearchLinks } from '../components/Jobs';
import { Link } from '../lib/router';
import { PillLink } from '../components/PillButton';
import { Chip, Spinner } from '../components/Bits';
import { ArrowRight, Check, CircleDot } from '../components/Icons';
import { AnswerSummary } from '../components/AnswerSummary';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';
import { Skeleton } from '../components/Skeleton';
import { FieldError } from '../components/Form';
import { Road, Tabs, totalCostText } from '../components/RoadParts';
import { SkillVideoList } from '../components/SkillVideo';
import { useAccount } from '../store/account';

const SkillRoadmap = lazyRetry(() => import('./SkillRoadmap'));
const NO_PROGRESS: ProgressData = { courses: [] };

export default function RoadmapScreen({ params }: { params: Record<string, string> }) {
  return (
    <ProfileGate>
      <PlanSwitch planId={params.planId} />
    </ProfileGate>
  );
}

function PlanSwitch({ planId }: { planId?: string }) {
  const { t } = useI18n();
  const session = useSession();
  const plan = planId ? session.plans.find((p) => p.id === planId) : api.latestPlan(session.profile);
  const { openPlan } = session;
  const id = plan?.id;
  useEffect(() => {
    if (id) openPlan(id);
  }, [id, openPlan]);

  if (!plan)
    return (
      <div className="shell narrow page">
        {planId ? (
          <StateView kind="empty" art="lost" title={t('plans.notFound.title')} body={t('plans.notFound.body')} showHome={false} actions={<PillLink to="/plans" arrow>{t('menu.plans')}</PillLink>} />
        ) : (
          <StateView kind="empty" title={t('roadmap.incomplete.title')} body={t('roadmap.incomplete.body')} showHome={false} actions={<PillLink to="/onboarding/want" arrow>{t('common.continue')}</PillLink>} />
        )}
      </div>
    );
  if (plan.kind === 'skill')
    return (
      <Suspense fallback={<div className="shell narrow page"><Skeleton label={t('skillPath.loading')} kind="steps" /></div>}>
        <SkillRoadmap key={plan.id} plan={plan} />
      </Suspense>
    );
  return <RoadmapView key={plan.id} plan={plan} />;
}

function RoadmapView({ plan }: { plan: JobPlan }) {
  const { t, pick, num } = useI18n();
  const account = useAccount();
  const session = useSession();
  const { isGuest } = session;
  const { answers } = plan;
  const [roleId, setRoleId] = useState(plan.selectedRoleId);
  const planQuery = `plan=${encodeURIComponent(plan.id)}`;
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
        <StateView kind="empty" title={t('roadmap.incomplete.title')} body={t('roadmap.incomplete.body')} showHome={false} actions={<PillLink to={`/onboarding/${missing.id}?${planQuery}`} arrow>{t('common.continue')}</PillLink>} />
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
          actions={<PillLink to={`/onboarding/qualification?return=plan&${planQuery}`} arrow>{t('roadmap.editAnswers')}</PillLink>}
        />
      </div>
    );

  // The chosen chip (and its job box) follow a tap at once; the path follows when the new roadmap arrives.
  const currentId = roleId && r.roles.some((x) => x.roleId === roleId) ? roleId : r.selectedRoleId;
  const selected = r.roles.find((x) => x.roleId === currentId)!;
  const pathRole = r.roles.find((x) => x.roleId === r.selectedRoleId) ?? selected;
  const choose = (id: string) => {
    setRoleId(id);
    session.selectRole(id, plan.id).catch(() => undefined); // remembering the choice is nice-to-have
  };
  const totalCost = totalCostText(t, num, r.steps, r.totalCostInr);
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
      <SkillVideoList skills={r.gap.need} />
      <div className="rm-next">
        {isGuest ? (
          <>
            <p>{t('roadmap.guestTrack')}</p>
            <PillLink to="/start-over" variant="light">{t('startOver.cta')}</PillLink>
          </>
        ) : (
          <>
            <p><strong>{t('roadmap.trackTitle')}</strong> {t(account.user || account.card ? 'roadmap.trackBodyAcct' : 'roadmap.trackBody')}</p>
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
          <strong>{pick(selected.title)}.</strong> {pick(selected.reason)}
        </p>
        {selected.fit === 'stretch' && <p className="jobbox__flag"><Chip tone="warn">{t('roadmap.stretch')}</Chip></p>}
        {/* the longer view (the whole collection period, ~90 days) */}
        <p className="jobbox__demand muted">{pick(selected.demand)}</p>
        {/* posts in the last 30 days: the count, then those posts as cards */}
        {hasJobs && <RoleJobs role={selected} city={city.data ?? null} cityId={answers.cityId!} />}
      </div>
      {hasJobs && <SafetyNote />}
    </>
  );

  const answersPanel = (
    <>
      <h2 id="answers-title" className="visually-hidden">{t('roadmap.answersTitle')}</h2>
      <p className="muted">{t('roadmap.answersHelp')}</p>
      <AnswerSummary answers={answers} returnTo="plan" planId={plan.id} />
    </>
  );

  return (
    <>
      <PageHero
        eyebrow={plan.title || t('roadmap.eyebrow')}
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
          <Tabs label={t('roadmap.tabsLabel')} tabs={[['path', t('roadmap.tab.path')], ['jobs', t('roadmap.tab.jobs')], ['answers', t('roadmap.tab.answers')]]} panels={{ path, jobs, answers: answersPanel }} />
        )}
      </div>
    </>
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
      {jobs.length > 0 ? (
        <ul className="jobbox__list">
          {jobs.slice(0, 3).map((j) => <li key={j.id}><JobCard job={j} /></li>)}
        </ul>
      ) : (
        // no post cards to show: say it is a sample and point to the job sites and the Jobs page instead
        <>
          {n > 0 && <p className="muted jobbox__sample">{t('jobs.sample')}</p>}
          <SearchLinks links={role.searchLinks ?? []} />
          <Link className="text-link" to={`/jobs?city=${encodeURIComponent(cityId)}&role=${encodeURIComponent(role.roleId)}`}>
            {t('jobs.openPage')} <ArrowRight />
          </Link>
        </>
      )}
    </>
  );
}
