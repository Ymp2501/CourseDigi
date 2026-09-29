// #/plans — "My plans": every saved plan (job plans and "learn a skill" plans) with how far along it is, and ways to
// open, rename or delete it (delete asks first). "+ New plan" (the page's one main button) asks "a job or a skill?".
// Course progress is shared by all plans, so a finished course counts in every plan that has it.
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { Link } from '../lib/router';
import { usePlanPaths, usePlanTitle, type PlanPath } from '../lib/plans';
import * as api from '../api';
import type { Plan, ProgressData } from '../api';
import { ProfileGate } from '../components/ProfileGate';
import { PageHero } from '../components/PageHero';
import { Pill, PillLink } from '../components/PillButton';
import { Chip } from '../components/Bits';
import { ArrowRight } from '../components/Icons';
import { FieldError, TextField } from '../components/Form';
import { StateView, errorMessageKey } from '../components/StateView';

const NO_PROGRESS: ProgressData = { courses: [] };
const stamp = (p: Plan) => p.updatedAt ?? p.createdAt;

export default function PlansScreen() {
  return (
    <ProfileGate>
      <PlansView />
    </ProfileGate>
  );
}

function PlansView() {
  const { t } = useI18n();
  const session = useSession();
  const paths = usePlanPaths(session.plans);
  const progress = useAsync(() => (session.isGuest ? Promise.resolve(NO_PROGRESS) : api.getProgress().catch(() => NO_PROGRESS)), [session.isGuest]);
  const [msg, setMsg] = useState('');
  const statusRef = useRef<HTMLParagraphElement>(null);
  const finished = new Set((progress.data ?? NO_PROGRESS).courses.filter((c) => c.status === 'finished').map((c) => c.courseId));
  const byId = new Map((paths.data ?? []).map((p) => [p.plan.id, p]));
  const plans = [...session.plans].sort((a, b) => stamp(b).localeCompare(stamp(a)));

  const announce = (text: string, focus = false) => {
    setMsg(text);
    if (focus) statusRef.current?.focus();
  };

  return (
    <>
      <PageHero eyebrow={t('plans.eyebrow')} title={t('plans.title')} lead={t('plans.lead')}>
        <div className="phero__cta" data-rv="">
          <PillLink to="/onboarding/want?new=1" arrow>{t('plans.new')}</PillLink>
        </div>
      </PageHero>
      <section className="shell narrow page">
        <p ref={statusRef} tabIndex={-1} role="status" className="muted list-status">{msg}</p>
        {plans.length ? (
          <ul className="plain-list plans">
            {plans.map((p) => (
              <PlanCard
                key={p.id} plan={p} path={byId.get(p.id)} loading={!paths.data} finished={finished} isGuest={session.isGuest}
                current={p.id === session.profile?.lastPlanId} onRetry={paths.retry} announce={announce}
              />
            ))}
          </ul>
        ) : (
          <StateView kind="empty" page={false} showHome={false} title={t('plans.empty.title')} body={t('plans.empty.body')} />
        )}
      </section>
    </>
  );
}

interface CardProps {
  plan: Plan;
  path?: PlanPath;
  loading: boolean;
  finished: Set<string>;
  isGuest: boolean;
  current: boolean;
  onRetry(): void;
  announce(text: string, focus?: boolean): void;
}

function PlanCard({ plan, path, loading, finished, isGuest, current, onRetry, announce }: CardProps) {
  const { t, pick, num, date } = useI18n();
  const session = useSession();
  const titleOf = usePlanTitle();
  const title = titleOf(plan);
  const [mode, setMode] = useState<'view' | 'rename' | 'delete'>('view');
  const [name, setName] = useState(plan.title);
  const [err, setErr] = useState<string>();
  const [busy, setBusy] = useState(false);
  const renameBtn = useRef<HTMLButtonElement>(null);
  const deleteBtn = useRef<HTMLButtonElement>(null);
  const question = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (mode === 'delete') question.current?.focus(); // the question is read out first
  }, [mode]);
  const to = `/plans/${encodeURIComponent(plan.id)}`;
  const hid = `plan-${plan.id}`;

  const steps = path?.steps ?? [];
  const done = steps.filter((s) => finished.has(s.course.id)).length;
  const pct = steps.length ? Math.round((done / steps.length) * 100) : 0;
  const continueTo = plan.kind === 'job' ? to : `/skills/${encodeURIComponent(plan.skillId)}/start?plan=${encodeURIComponent(plan.id)}`;

  let state;
  if (!path) state = <p className="muted">{loading ? t('common.loading') : ''}</p>;
  else if (path.status === 'incomplete')
    state = <p>{t('plans.incomplete')} <Link className="text-link" to={continueTo}>{t('common.continue')} <ArrowRight /></Link></p>;
  else if (path.status === 'error')
    state = (
      <p>
        <span className="danger-text">{t(errorMessageKey(path.error))}</span>{' '}
        <button type="button" className="text-link" onClick={onRetry}>{t('common.retry')}</button>
      </p>
    );
  else if (!steps.length) state = <p className="muted">{t('plans.noCourses')}</p>;
  else if (isGuest) state = <p className="muted">{t('plans.courses', { n: num(steps.length) })}</p>;
  else
    state = (
      <div className="plan__progress">
        <p>{t('plans.done', { done: num(done), total: num(steps.length), pct })}</p>
        <div className="progress__bar" aria-hidden="true"><span style={{ width: `${pct}%` }} /></div>
      </div>
    );

  const saveName = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(undefined);
    try {
      await session.renamePlan(plan.id, name);
      setMode('view');
      announce(t('plans.renamed'));
      setTimeout(() => renameBtn.current?.focus(), 0);
    } catch (e2) {
      setErr(t(errorMessageKey(e2)));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    setErr(undefined);
    try {
      await session.deletePlan(plan.id);
      announce(t('plans.deleted', { name: title }), true);
    } catch (e2) {
      setErr(t(errorMessageKey(e2)));
      setBusy(false);
    }
  };

  const aim = path?.aim && (plan.kind === 'job' ? t('plans.aimJob', { role: pick(path.aim) }) : plan.title ? t('plans.aimSkill', { skill: pick(path.aim) }) : '');

  return (
    <li className="card plan" aria-labelledby={hid}>
      <p className="plan__top">
        <Chip tone={plan.kind === 'job' ? 'accent' : 'plain'}>{t(`plans.kind.${plan.kind}`)}</Chip>
        {current && <span className="muted plan__current">{t('plans.current')}</span>}
      </p>
      <h2 id={hid} className="h3 plan__title"><Link to={to}>{title}</Link></h2>
      {aim && <p className="muted plan__aim">{aim}</p>}
      {state}
      <p className="muted plan__date">{t('plans.made', { date: date(plan.createdAt) })}</p>

      {mode === 'rename' && (
        <form noValidate onSubmit={saveName} className="stack plan__form">
          <TextField label={t('plans.nameLabel')} hint={t('plans.nameHint')} value={name} maxLength={60} autoComplete="off" onChange={(e) => setName(e.target.value)} autoFocus />
          <div className="actions">
            <Pill type="submit" disabled={busy}>{t('common.save')}</Pill>
            <Pill variant="light" onClick={() => { setMode('view'); setName(plan.title); setTimeout(() => renameBtn.current?.focus(), 0); }}>{t('common.cancel')}</Pill>
          </div>
        </form>
      )}
      {mode === 'delete' && (
        <div className="plan__confirm" role="group" aria-labelledby={`${hid}-q`}>
          <p id={`${hid}-q`} ref={question} tabIndex={-1}><strong>{t('plans.deleteQ', { name: title })}</strong> {t('plans.deleteKeeps')}</p>
          <div className="actions">
            <Pill variant="danger" disabled={busy} onClick={remove}>{t('plans.deleteYes')}</Pill>
            <Pill variant="light" onClick={() => { setMode('view'); setTimeout(() => deleteBtn.current?.focus(), 0); }}>{t('common.cancel')}</Pill>
          </div>
        </div>
      )}
      {err && <div role="alert"><FieldError>{err}</FieldError></div>}
      {mode === 'view' && (
        <div className="plan__actions">
          <Link className="text-link" to={to} aria-label={`${t('plans.open')}: ${title}`}>{t('plans.open')} <ArrowRight /></Link>
          <button ref={renameBtn} type="button" className="text-link" onClick={() => setMode('rename')} aria-label={`${t('plans.rename')}: ${title}`}>
            {t('plans.rename')}
          </button>
          <button ref={deleteBtn} type="button" className="text-link text-link--danger" onClick={() => setMode('delete')} aria-label={`${t('plans.delete')}: ${title}`}>
            {t('plans.delete')}
          </button>
        </div>
      )}
    </li>
  );
}
