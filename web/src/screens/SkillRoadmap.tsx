// A "learn a skill" plan (opened from #/plans/:planId by ./Roadmap). The same hero, lit road and course cards as
// the job roadmap, plus a small level chip per step (Basic / Intermediate / Advanced), "Added first because you
// need it", "What you'll be able to do" and "Where this skill is used" (links to job posts — never a promise of a
// job). Phones: tabs Path · About this skill · My answers. Wider: the path, "About" at the side, answers folded.
// Below the path: "Learn just one part of <skill>" (components/TopicBox) for one smaller topic, like Pandas.
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { useMedia } from '../lib/useMedia';
import { Link } from '../lib/router';
import * as api from '../api';
import type { ProgressData, SkillPlan, SkillRoadmap } from '../api';
import { SKILL_STEPS, firstOpenStep, skillText } from '../config/skill-questions';
import { PageHero } from '../components/PageHero';
import { PillLink } from '../components/PillButton';
import { Spinner } from '../components/Bits';
import { ArrowRight, Check } from '../components/Icons';
import { ErrorState, StateView } from '../components/StateView';
import { Skeleton } from '../components/Skeleton';
import { Road, Tabs, totalCostText } from '../components/RoadParts';
import { useAccount } from '../store/account';
import { useBudgetLabel } from '../components/BudgetSlider';
import { SkillVideo } from '../components/SkillVideo';
import { TopicBox } from '../components/TopicBox';

const NO_PROGRESS: ProgressData = { courses: [] };

export default function SkillRoadmapView({ plan }: { plan: SkillPlan }) {
  const { t, pick, num } = useI18n();
  const budgetLabel = useBudgetLabel();
  const account = useAccount();
  const session = useSession();
  const { isGuest } = session;
  const wide = useMedia('(min-width: 48rem)');
  const open = firstOpenStep(plan.answers);
  const startUrl = (step: number, ret = false) =>
    `/skills/${encodeURIComponent(plan.skillId)}/start?plan=${encodeURIComponent(plan.id)}&step=${step}${ret ? '&return=plan' : ''}`;
  const rm = useAsync<SkillRoadmap | null>(
    () => (open >= 0 ? Promise.resolve(null) : api.getSkillRoadmap(plan.skillId, plan.answers)),
    [plan.skillId, JSON.stringify(plan.answers)],
  );
  const progress = useAsync<ProgressData>(() => (isGuest ? Promise.resolve(NO_PROGRESS) : api.getProgress().catch(() => NO_PROGRESS)), [isGuest]);

  if (open >= 0)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('roadmap.incomplete.title')} body={t('skillPath.incomplete')} showHome={false} actions={<PillLink to={startUrl(open + 1)} arrow>{t('common.continue')}</PillLink>} />
      </div>
    );
  if (!rm.data) {
    if (rm.status === 'error' && rm.error instanceof api.ApiError && rm.error.code === 'not_found')
      return (
        <div className="shell narrow page">
          <StateView kind="empty" art="lost" title={t('skillPath.unknown.title')} body={t('skillPath.unknown.body')} showHome={false} actions={<PillLink to="/skills" arrow>{t('skills.pickAnother')}</PillLink>} />
        </div>
      );
    if (rm.status === 'error') return <div className="shell narrow page"><ErrorState error={rm.error} onRetry={rm.retry} /></div>;
    return <div className="shell narrow page"><Skeleton label={t('skillPath.loading')} kind="steps" /></div>;
  }

  const r = rm.data;
  const skill = pick(r.skill.label);
  const status = new Map((progress.data ?? NO_PROGRESS).courses.map((c) => [c.courseId, c.status]));
  const jobPlan = session.jobPlan;

  const path = (
    <>
      <h2 id="path-title" className="rm-h">{t('roadmap.pathTitle')}</h2>
      {r.steps.length ? (
        <>
          <p className="muted rm-help">{t('roadmap.pathHelp', { hours: r.weeklyHours })}</p>
          {r.prereqsAdded.length > 0 && (
            <p className="callout">
              <strong>{t('skillPath.prereqsTitle')}</strong> {r.prereqsAdded.map(pick).join(', ')}
            </p>
          )}
          <Road steps={r.steps} status={status} />
        </>
      ) : (
        <StateView kind="empty" page={false} showHome={false} title={t('skillPath.noCourses.title')} body={t('skillPath.noCourses.body')} actions={<PillLink to={startUrl(2, true)} variant="light">{t('skillPath.changeGoal')}</PillLink>} />
      )}
      {!r.goalReached && r.steps.length > 0 && <p className="callout callout--warn">{t('skillPath.notReached')}</p>}
      {r.notes.length > 0 && (
        <ul className="notes">
          {r.notes.map((n, i) => <li key={i}>{pick(n)}</li>)}
        </ul>
      )}
      <div className="rm-next">
        {isGuest ? (
          <p>{t('roadmap.guestTrack')}</p>
        ) : (
          <>
            <p><strong>{t('roadmap.trackTitle')}</strong> {t(account.user || account.card ? 'skillPath.trackBodyAcct' : 'skillPath.trackBody')}</p>
            <PillLink to="/progress" arrow>{t('roadmap.trackCta')}</PillLink>
          </>
        )}
      </div>
      <TopicBox skill={{ id: r.skill.id, name: r.skill.label }} />
    </>
  );

  const about = (
    <>
      <h2 id="about-title" className="rm-h">{t('skillPath.aboutTitle', { skill })}</h2>
      <div className="about">
        <h3 className="h4">{t('skillPath.canDo')}</h3>
        {r.canDo.length ? (
          <ul className="ticks">{r.canDo.map((c, i) => <li key={i}><Check className="tick tick--yes" /> {pick(c)}</li>)}</ul>
        ) : (
          <p className="muted">{t('skillPath.canDoNone')}</p>
        )}
        <h3 className="h4">{t('skillPath.usedTitle')}</h3>
        {r.usedInRoles.length > 0 ? (
          <>
            <p className="muted">{t('skillPath.usedHelp')}</p>
            <ul className="linklist">
              {r.usedInRoles.map((role) => (
                <li key={role.roleId}>
                  <Link className="text-link" to={`/jobs?role=${encodeURIComponent(role.roleId)}${jobPlan?.answers.cityId ? `&city=${encodeURIComponent(jobPlan.answers.cityId)}` : ''}`}>
                    {pick(role.title)} <ArrowRight />
                  </Link>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className="muted">{t('skillPath.usedNone', { area: pick(r.skill.group.title) })}</p>
        )}
        <SkillVideo skillId={r.skill.id} />
        <p className="muted">{t('skillPath.noPromise')}</p>
        <Link className="text-link" to={jobPlan ? `/plans/${encodeURIComponent(jobPlan.id)}` : '/onboarding/qualification?new=1'}>
          {t(jobPlan ? 'skillPath.openJobPlan' : 'skillPath.makeJobPlan')} <ArrowRight />
        </Link>
      </div>
    </>
  );

  const answersPanel = (
    <>
      <h2 id="answers-title" className="visually-hidden">{t('roadmap.answersTitle')}</h2>
      <p className="muted">{t('roadmap.answersHelp')}</p>
      <dl className="summary">
        {SKILL_STEPS.flatMap((step, i) =>
          step.fields.map((f) => {
            const v = plan.answers[f.key];
            const label = t(skillText(f, 'short'));
            return (
              <div key={f.key} className="summary__row">
                <dt>{label}</dt>
                <dd>
                  <span>{!v ? t('common.notAnswered') : f.key === 'budget' ? budgetLabel(v) : t(skillText(f, `opt.${v}`))}</span>
                  <a className="summary__edit" href={`#${startUrl(i + 1, true)}`} aria-label={t('common.editThis', { what: label })}>{t('common.edit')}</a>
                </dd>
              </div>
            );
          }),
        )}
      </dl>
    </>
  );

  return (
    <>
      <PageHero
        eyebrow={plan.title || t('skillPath.eyebrow')}
        title={t('skillPath.title', { skill })}
        lead={
          <>
            <span>{r.steps.length
              ? t(r.steps.length === 1 ? 'skillPath.summaryOne' : 'skillPath.summary', { n: r.steps.length, weeks: r.totalWeeks, hours: r.weeklyHours })
              : t('skillPath.noCourses.title')}</span>
            {r.steps.length > 0 && <span className="phero__cost">{totalCostText(t, num, r.steps, r.totalCostInr)}</span>}
          </>
        }
      />
      <div className="shell page">
        <header className="page-head">
          <p role="status" className="muted">
            {rm.status === 'loading' && <><Spinner /> {t('roadmap.updating')}</>}
          </p>
        </header>
        {wide ? (
          <div className="rm">
            <section className="rm__main" aria-labelledby="path-title">{path}</section>
            <section className="rm__side" aria-labelledby="about-title">{about}</section>
            <details className="more more--block rm__answers">
              <summary>{t('roadmap.editMine')}</summary>
              {answersPanel}
            </details>
          </div>
        ) : (
          <Tabs
            label={t('skillPath.tabsLabel')}
            tabs={[['path', t('roadmap.tab.path')], ['about', t('skillPath.tab.about')], ['answers', t('roadmap.tab.answers')]]}
            panels={{ path, about, answers: answersPanel }}
          />
        )}
      </div>
    </>
  );
}
