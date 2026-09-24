import { useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { navigate } from '../lib/router';
import { isHttpUrl } from '../lib/validate';
import * as api from '../api';
import type { CheckinAnswer, CourseProgress, CourseStatus, ProgressData, RoadmapStep, StopReason } from '../api';
import { firstUnanswered } from '../config/questions';
import { AuthGate } from '../components/AuthGate';
import { PageTitle } from '../components/PageTitle';
import { Pill, PillLink } from '../components/PillButton';
import { Chip, Eyebrow } from '../components/Bits';
import { ChoiceGroup, FieldError, TextField } from '../components/Form';
import { CourseMeta } from '../components/CourseMeta';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';

const STATUSES: CourseStatus[] = ['not_started', 'in_progress', 'finished', 'stopped'];
const STOP_REASONS: StopReason[] = ['too_hard', 'no_time', 'no_device', 'lost_interest', 'got_job'];
const CHECKIN: CheckinAnswer[] = ['finished', 'not_yet', 'stopped'];

export default function ProgressScreen() {
  return (
    <AuthGate>
      <ProgressView />
    </AuthGate>
  );
}

function ProgressView() {
  const { t } = useI18n();
  const session = useSession();
  const missing = firstUnanswered(session.answers);
  const blocked = session.isGuest || !!missing;
  const data = useAsync(
    () => (blocked ? Promise.resolve(null) : Promise.all([api.getRoadmap({}), api.getProgress()])),
    [blocked],
  );

  if (session.isGuest)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('progress.guest.title')} body={t('progress.guest.body')} showHome={false}
          actions={<><PillLink to="/consent" arrow>{t('guest.link')}</PillLink><PillLink to="/roadmap" variant="light">{t('menu.roadmap')}</PillLink></>} />
      </div>
    );
  if (missing)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('roadmap.incomplete.title')} body={t('roadmap.incomplete.body')} showHome={false} actions={<PillLink to={`/onboarding/${missing.id}`} arrow>{t('common.continue')}</PillLink>} />
      </div>
    );
  if (data.status === 'error') return <div className="shell narrow page"><ErrorState error={data.error} onRetry={data.retry} /></div>;
  if (!data.data) return <div className="shell narrow page"><StateView kind="loading" /></div>;

  const [roadmap, progress] = data.data;
  const steps = roadmap.steps;
  if (!steps.length)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('progress.empty.title')} body={t('progress.empty.body')} actions={<PillLink to="/roadmap" arrow>{t('menu.roadmap')}</PillLink>} />
      </div>
    );

  const byId = new Map(progress.courses.map((c) => [c.courseId, c]));
  const finished = steps.filter((s) => byId.get(s.course.id)?.status === 'finished').length;
  const update = (p: ProgressData) => data.setData([roadmap, p]);

  return (
    <section className="shell narrow page">
      <Eyebrow>{t('progress.eyebrow')}</Eyebrow>
      <PageTitle>{t('progress.title')}</PageTitle>
      <p className="lead">{t('progress.summary', { done: finished, total: steps.length })}</p>
      <div className="progress__bar" aria-hidden="true">
        <span style={{ width: `${(finished / steps.length) * 100}%` }} />
      </div>

      {finished === steps.length && (
        <div className="card card--accent stack">
          <h2 className="h3">{t('progress.allDone.title')}</h2>
          <p>{t('progress.allDone.body')}</p>
          <PillLink to="/outcome" arrow>{t('progress.outcomeCta')}</PillLink>
        </div>
      )}

      <ol className="plain-list stack">
        {steps.map((s, i) => (
          <CourseProgressCard key={s.course.id} n={i + 1} step={s} progress={byId.get(s.course.id) ?? { courseId: s.course.id, status: 'not_started' }} onUpdate={update} />
        ))}
      </ol>

      <div className="card card--soft stack">
        <p>{t('progress.gotJobAlready')}</p>
        <PillLink to="/outcome" variant="light">{t('progress.outcomeCta')}</PillLink>
      </div>
    </section>
  );
}

function CourseProgressCard({ n, step, progress, onUpdate }: { n: number; step: RoadmapStep; progress: CourseProgress; onUpdate(p: ProgressData): void }) {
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
  const idp = `c-${c.id}`;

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
        <CourseMeta course={c} weeks={step.weeks} />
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
