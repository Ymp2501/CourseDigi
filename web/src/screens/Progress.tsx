import { useCallback, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { Link, navigate } from '../lib/router';
import { usePlanPaths, usePlanTitle, type PlanPath } from '../lib/plans';
import { isHttpUrl } from '../lib/validate';
import * as api from '../api';
import type { CheckinAnswer, CourseProgress, CourseStatus, ProgressData, RoadmapStep, StopReason } from '../api';
import { ProfileGate } from '../components/ProfileGate';
import { PageHero } from '../components/PageHero';
import { Pill, PillLink } from '../components/PillButton';
import { Chip } from '../components/Bits';
import { ChoiceGroup, FieldError, TextField } from '../components/Form';
import { CourseChips, CourseMore } from '../components/CourseMeta';
import { Skeleton } from '../components/Skeleton';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';
import { ArrowRight } from '../components/Icons';
import { BADGE_ICON, BadgeGrid, ClimbArt, CelebrationPop, ReadyMeters, ReminderCard, StreakCard, type Celebration } from '../components/Gamify';
import { emptyLog, qualifyingBadges, readiness, streakInfo } from '../lib/streak';
import { useAccount } from '../store/account';

const STATUSES: CourseStatus[] = ['not_started', 'in_progress', 'finished', 'stopped'];
const STOP_REASONS: StopReason[] = ['too_hard', 'no_time', 'no_device', 'lost_interest', 'got_job'];
const CHECKIN: CheckinAnswer[] = ['finished', 'not_yet', 'stopped'];

export default function ProgressScreen() {
  return (
    <ProfileGate adultOnly>
      <ProgressView />
    </ProfileGate>
  );
}

function ProgressView() {
  const { t } = useI18n();
  const session = useSession();
  const titleOf = usePlanTitle();
  const paths = usePlanPaths(session.plans);
  const prog = useAsync(() => api.getProgress(), []);
  const { t: tr, pick } = useI18n();
  const [celebs, setCelebs] = useState<Celebration[]>([]);
  const [studyBusy, setStudyBusy] = useState(false);
  const [studyErr, setStudyErr] = useState<string>();
  const closeCeleb = useCallback(() => setCelebs((q) => q.slice(1)), []);
  const account = useAccount();

  if (!session.plans.length)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('progress.noPlans.title')} body={t('progress.noPlans.body')} showHome={false} actions={<PillLink to="/onboarding/want" arrow>{t('common.continue')}</PillLink>} />
      </div>
    );
  if (prog.status === 'error' && !prog.data) return <div className="shell narrow page"><ErrorState error={prog.error} onRetry={prog.retry} /></div>;
  if (!paths.data || !prog.data) return <div className="shell narrow page"><Skeleton label={t('state.loading.title')} kind="steps" /></div>;

  const progress = prog.data;
  // Every course once, whichever plans it is in (progress is shared by all plans).
  const unique = new Set(paths.data.flatMap((p) => p.steps.map((s) => s.course.id)));
  if (!unique.size && paths.data.every((p) => p.status !== 'error'))
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('progress.empty.title')} body={t('progress.empty.body')} actions={<PillLink to="/plans" arrow>{t('menu.plans')}</PillLink>} />
      </div>
    );

  const byId = new Map(progress.courses.map((c) => [c.courseId, c]));
  const finished = [...unique].filter((id) => byId.get(id)?.status === 'finished').length;
  const recent = (x: PlanPath) => x.plan.id === session.profile?.lastPlanId ? 0 : 1;
  const groups = [...paths.data].sort((a, b) => recent(a) - recent(b));
  const ready = paths.data.filter((g) => g.status === 'ready' && g.steps.length);
  const jobName = (g: PlanPath) => (g.aim ? pick(g.aim) : titleOf(g.plan));
  const readyRows = (by: Map<string, typeof progress.courses[number]>) =>
    ready.filter((g) => g.plan.kind === 'job').map((g) => ({ id: g.plan.id, job: jobName(g), pct: Math.round(readiness(g.steps, by) * 100) }));
  const info = streakInfo(progress.study ?? emptyLog());

  // After every change: award new badges and line up the celebrations (a finished course, a streak, new badges).
  const update = async (p: ProgressData, studiedNow = false) => {
    prog.setData(p);
    const by = new Map(p.courses.map((c) => [c.courseId, c]));
    const rows = readyRows(by);
    const planDone = ready.some((g) => g.steps.every((st) => by.get(st.course.id)?.status === 'finished'));
    const st = streakInfo(p.study ?? emptyLog());
    const queue: Celebration[] = [];
    const newlyDone = p.courses.find((c) => c.status === 'finished' && byId.get(c.courseId)?.status !== 'finished');
    if (newlyDone) {
      const g = ready.find((x) => x.plan.kind === 'job' && x.steps.some((s) => s.course.id === newlyDone.courseId));
      const pct = g ? Math.round(readiness(g.steps, by) * 100) : 0;
      queue.push({ icon: '🎉', title: tr('gamify.cel.finished'), body: g ? tr('gamify.cel.finishedBody', { pct, job: jobName(g) }) : tr('gamify.cel.finishedPlain') });
    } else if (studiedNow) {
      queue.push({ icon: '🔥', title: tr(st.current === 1 ? 'gamify.cel.streakOne' : 'gamify.cel.streak', { n: st.current }), body: tr('gamify.cel.streakBody') });
    }
    try {
      const { progress: p2, added } = await api.awardBadges(qualifyingBadges(p.courses, st.best, rows.map((r) => r.pct / 100), planDone));
      if (added.length) {
        prog.setData(p2);
        // one pop-up for all new badges, so a single tap never shows a string of them
        const names = added.map((id) => tr(`gamify.badge.${id}.name`));
        queue.push(added.length === 1
          ? { icon: BADGE_ICON[added[0]], title: tr('gamify.cel.badge', { name: names[0] }), body: tr(`gamify.badge.${added[0]}.how`) }
          : { icon: added.map((id) => BADGE_ICON[id]).join(''), title: tr('gamify.cel.badges', { n: added.length }), body: names.join(' · ') });
      }
    } catch {
      /* badges are a bonus: never block the real update */
    }
    if (queue.length) setCelebs((q) => [...q, ...queue]);
  };
  const studiedToday = async () => {
    setStudyBusy(true);
    setStudyErr(undefined);
    try {
      await update(await api.logStudyToday(), true);
    } catch (e) {
      setStudyErr(tr(errorMessageKey(e)));
    } finally {
      setStudyBusy(false);
    }
  };

  return (
    <>
    <PageHero narrow eyebrow={t('progress.eyebrow')} title={t('progress.title')} lead={t('progress.summary', { done: finished, total: unique.size })} art={<ClimbArt />} />
    <div className="pbg">
    <span className="pbg__blob pbg__blob--a" aria-hidden="true" />
    <span className="pbg__blob pbg__blob--b" aria-hidden="true" />
    <span className="pbg__blob pbg__blob--c" aria-hidden="true" />
    <section className="shell narrow page">
      <div className="progress__bar" aria-hidden="true">
        <span style={{ width: `${unique.size ? (finished / unique.size) * 100 : 0}%` }} />
      </div>
      {paths.data.length > 1 && <p className="muted pgroup__help">{t('progress.shared')}</p>}

      <div className="gamify">
        <StreakCard info={info} busy={studyBusy} onStudied={studiedToday} />
        <ReadyMeters rows={readyRows(byId)} />
      </div>
      {studyErr && <div role="alert"><FieldError>{studyErr}</FieldError></div>}
      <BadgeGrid log={progress.study} />
      {account.enabled && !account.user && !account.card && (
        <div className="card card--soft stack save-online">
          <h2 className="h3">☁️ {t('account.cardTitle')}</h2>
          <p>{t('account.cardBody')}</p>
          <PillLink to="/account" arrow>{t('menu.signIn')}</PillLink>
        </div>
      )}

      {unique.size > 0 && finished === unique.size && (
        <div className="card card--accent stack">
          <h2 className="h3">{t('progress.allDone.title')}</h2>
          <p>{t('progress.allDone.body')}</p>
          <PillLink to="/outcome" arrow>{t('progress.outcomeCta')}</PillLink>
        </div>
      )}

      {groups.map((g) => {
        const gid = `pg-${g.plan.id}`;
        const open = `/plans/${encodeURIComponent(g.plan.id)}`;
        return (
          <section key={g.plan.id} className="pgroup" aria-labelledby={gid}>
            <h2 id={gid} className="pgroup__title">{titleOf(g.plan)}</h2>
            <p className="pgroup__meta">
              <span className="muted">{t(`plans.kind.${g.plan.kind}`)}</span>{' '}
              <Link className="text-link" to={open}>{t('progress.openPlan')} <ArrowRight /></Link>
            </p>
            {g.status === 'incomplete' ? (
              <p className="muted">{t('plans.incomplete')}</p>
            ) : g.status === 'error' ? (
              <p>
                <span className="danger-text">{t(errorMessageKey(g.error))}</span>{' '}
                <button type="button" className="text-link" onClick={paths.retry}>{t('common.retry')}</button>
              </p>
            ) : !g.steps.length ? (
              <p className="muted">{t('plans.noCourses')}</p>
            ) : (
              <ol className="plain-list stack">
                {g.steps.map((s, i) => (
                  <CourseProgressCard key={s.course.id} idPrefix={g.plan.id} n={i + 1} step={s} progress={byId.get(s.course.id) ?? { courseId: s.course.id, status: 'not_started' }} onUpdate={update} />
                ))}
              </ol>
            )}
          </section>
        );
      })}

      <ReminderCard />

      <div className="card card--soft stack">
        <p>{t('progress.gotJobAlready')}</p>
        <PillLink to="/outcome" variant="light">{t('progress.outcomeCta')}</PillLink>
      </div>
    </section>
    </div>
    {celebs[0] && <CelebrationPop key={celebs.length + celebs[0].title} c={celebs[0]} onClose={closeCeleb} />}
    </>
  );
}

function CourseProgressCard({ idPrefix, n, step, progress, onUpdate }: { idPrefix: string; n: number; step: RoadmapStep; progress: CourseProgress; onUpdate(p: ProgressData): unknown }) {
  const { t, pick, date } = useI18n();
  const c = step.course;
  const [pendingStop, setPendingStop] = useState(false);
  const [checkin, setCheckin] = useState<CheckinAnswer>();
  const [reason, setReason] = useState<StopReason>();
  const [cert, setCert] = useState(progress.certificateUrl ?? '');
  const [editingCert, setEditingCert] = useState(!progress.certificateUrl);
  const [err, setErr] = useState<string>();
  const [fieldErr, setFieldErr] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState('');
  const idp = `c-${idPrefix}-${c.id}`; // a course can be in several plans on this page

  const run = async (fn: () => Promise<ProgressData>, doneMsg: string) => {
    setBusy(true);
    setErr(undefined);
    setSaved('');
    try {
      onUpdate(await fn());
      setSaved(doneMsg);
      return true;
    } catch (e) {
      setErr(t(errorMessageKey(e)));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const afterStop = (r?: StopReason) => {
    if (r === 'got_job') navigate('/outcome?from=job');
  };

  const onStatus = (s: CourseStatus) => {
    if (s === 'stopped') return setPendingStop(true); // ask why first
    setPendingStop(false);
    run(() => api.updateCourseStatus(c.id, s), t('progress.saved'));
  };

  const saveStop = async (e: FormEvent) => {
    e.preventDefault();
    if (!reason) return setFieldErr(t('onboarding.pickOne'));
    setFieldErr(undefined);
    if (await run(() => api.updateCourseStatus(c.id, 'stopped', reason), t('progress.saved'))) {
      setPendingStop(false);
      afterStop(reason);
    }
  };

  const saveCheckin = async (e: FormEvent) => {
    e.preventDefault();
    if (!checkin) return setFieldErr(t('onboarding.pickOne'));
    if (checkin === 'stopped' && !reason) return setFieldErr(t('progress.whyStopRequired'));
    setFieldErr(undefined);
    if (await run(() => api.submitWeeklyCheckin(c.id, checkin, checkin === 'stopped' ? reason : undefined), t('progress.checkinSaved'))) {
      if (checkin === 'stopped') afterStop(reason);
      setCheckin(undefined);
    }
  };

  const saveCert = async (e: FormEvent) => {
    e.preventDefault();
    if (!isHttpUrl(cert)) return setFieldErr(t('progress.cert.bad'));
    setFieldErr(undefined);
    if (await run(() => api.submitCertificate(c.id, cert), t('progress.cert.saved'))) setEditingCert(false);
  };

  const stopReasons = (
    <ChoiceGroup
      legend={t('progress.whyStop')}
      type="radio"
      name={`${idp}-reason`}
      value={reason}
      onChange={(v) => setReason(v as StopReason)}
      options={STOP_REASONS.map((r) => ({ value: r, label: t(`progress.reason.${r}`) }))}
      error={fieldErr}
    />
  );

  return (
    <li className="card course-progress stack">
      <div>
        <p className="muted">{t('roadmap.stepN', { n })}</p>
        <h2 className="h3">{pick(c.title)}</h2>
        <p className="step__provider">{c.provider}</p>
        <CourseChips course={c} duration={t(step.weeks === 1 ? 'roadmap.weeksOne' : 'roadmap.weeksMany', { n: step.weeks })} />
        <CourseMore course={c} />
      </div>

      <div className="field">
        <label htmlFor={`${idp}-status`} className="field__label">{t('progress.statusLabel')}</label>
        <select id={`${idp}-status`} className="input select" value={pendingStop ? 'stopped' : progress.status} onChange={(e) => onStatus(e.target.value as CourseStatus)} disabled={busy}>
          {STATUSES.map((s) => <option key={s} value={s}>{t(`progress.status.${s}`)}</option>)}
        </select>
      </div>
      {progress.status === 'stopped' && progress.stopReason && !pendingStop && (
        <p><Chip tone="warn">{t('progress.stoppedBecause', { reason: t(`progress.reason.${progress.stopReason}`) })}</Chip></p>
      )}

      {pendingStop && (
        <form noValidate onSubmit={saveStop} className="stack">
          {stopReasons}
          <div className="actions">
            <Pill type="submit" disabled={busy}>{t('common.save')}</Pill>
            <Pill variant="light" onClick={() => setPendingStop(false)}>{t('common.cancel')}</Pill>
          </div>
        </form>
      )}

      {progress.status === 'in_progress' && !pendingStop && (
        <form noValidate onSubmit={saveCheckin} className="stack checkin">
          <ChoiceGroup
            legend={t('progress.checkin.legend')}
            hint={progress.lastCheckinAt ? t('progress.checkin.last', { date: date(progress.lastCheckinAt) }) : undefined}
            type="radio"
            name={`${idp}-checkin`}
            value={checkin}
            onChange={(v) => setCheckin(v as CheckinAnswer)}
            options={CHECKIN.map((a) => ({ value: a, label: t(`progress.checkin.${a}`) }))}
            error={checkin === 'stopped' ? undefined : fieldErr}
          />
          {checkin === 'stopped' && stopReasons}
          <Pill type="submit" disabled={busy}>{t('progress.checkin.save')}</Pill>
        </form>
      )}

      {progress.status === 'finished' && (
        editingCert ? (
          <form noValidate onSubmit={saveCert} className="stack">
            <TextField
              label={t('progress.cert.label')}
              hint={t('progress.cert.hint')}
              type="url"
              inputMode="url"
              autoComplete="off"
              value={cert}
              onChange={(e) => setCert(e.target.value)}
              error={fieldErr}
            />
            <Pill type="submit" disabled={busy}>{t('progress.cert.save')}</Pill>
          </form>
        ) : (
          <p className="row-inline wrap">
            <span>{t('progress.cert.have')}</span>
            <a href={progress.certificateUrl} target="_blank" rel="noopener noreferrer" className="break">{progress.certificateUrl}</a>
            <button type="button" className="text-link" onClick={() => setEditingCert(true)}>{t('common.edit')}</button>
          </p>
        )
      )}

      {err && <div role="alert"><FieldError>{err}</FieldError></div>}
      <p role="status" className="muted">{saved}</p>
    </li>
  );
}
