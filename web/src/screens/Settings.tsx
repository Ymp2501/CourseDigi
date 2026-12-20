import { useMemo, useState } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useFlash } from '../store/flash';
import { useAsync } from '../lib/useAsync';
import { Link, navigate } from '../lib/router';
import * as api from '../api';
import type { Bilingual, LocalData } from '../api';
import { ProfileGate } from '../components/ProfileGate';
import { PageHero } from '../components/PageHero';
import { Pill, PillLink } from '../components/PillButton';

import { FieldError } from '../components/Form';
import { AnswerSummary } from '../components/AnswerSummary';
import { ErrorState, errorMessageKey } from '../components/StateView';
import { useAccount } from '../store/account';

export default function SettingsScreen() {
  return (
    <ProfileGate adultOnly>
      <SettingsView />
    </ProfileGate>
  );
}

/** Saves the JSON as a file. Works offline; no server involved. */
function downloadJson(data: LocalData) {
  const file = { app: 'Raasta', exportedAt: new Date().toISOString(), storageKey: api.PROFILE_KEY, ...data };
  const url = URL.createObjectURL(new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = `raasta-my-data-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function SettingsView() {
  const { t, pick, num, date } = useI18n();
  const account = useAccount();
  const session = useSession();
  const { notify } = useFlash();
  const [confirming, setConfirming] = useState(false);
  const [understood, setUnderstood] = useState(false);
  const [deleteErr, setDeleteErr] = useState<string>();
  const [downloadMsg, setDownloadMsg] = useState('');

  // Everything is on the device, so this is instant; it re-reads when the profile changes.
  const local = useMemo((): { data?: LocalData; error?: unknown } => {
    try {
      return { data: api.getMyData() };
    } catch (error) {
      return { error };
    }
  }, [session.profile]);

  const ids = local.data?.progress.courses.map((c) => c.courseId) ?? [];
  // Names for the chosen job and courses. Nice-to-have: if this fails (offline), ids are shown.
  const names = useAsync(() => Promise.all([api.listRoles(), api.getCourseTitles(ids)]), [ids.join(',')]);

  if (!local.data) return <div className="shell narrow page"><ErrorState error={local.error} /></div>;
  const { profile, progress } = local.data;
  const loadingNames = names.status === 'loading' && !names.data;
  const roleName = (id?: string): string => {
    if (!id) return t('settings.noRole');
    const r = names.data?.[0].find((x) => x.id === id);
    return r ? pick(r.title) : loadingNames ? t('common.loading') : id;
  };
  const courseName = (id: string): string => {
    const title: Bilingual | undefined = names.data?.[1][id];
    return title ? pick(title) : id;
  };

  const download = () => {
    try {
      downloadJson(api.getMyData());
      setDownloadMsg(t('settings.download.done'));
    } catch (e) {
      setDownloadMsg(t(errorMessageKey(e)));
    }
  };

  const doDelete = () => {
    if (!understood) return setDeleteErr(t('settings.delete.mustTick'));
    try {
      session.eraseAll();
      notify(t('settings.delete.done'));
      navigate('/', { replace: true });
    } catch (e) {
      setDeleteErr(t(errorMessageKey(e)));
    }
  };

  const outcome = progress.outcome;
  const yn = (b: boolean) => t(b ? 'common.yes' : 'common.no');

  return (
    <>
    <PageHero narrow eyebrow={t('settings.eyebrow')} title={t('settings.title')} lead={t(account.user || account.card ? 'settings.leadAcct' : 'settings.lead')} />
    <section className="shell narrow page">

      <section className="card card--soft" aria-labelledby="s-details">
        <h2 id="s-details" className="h3">{t('settings.details')}</h2>
        <dl className="summary">
          <div className="summary__row"><dt>{t('settings.yob')}</dt><dd>{profile.yearOfBirth}</dd></div>
          <div className="summary__row"><dt>{t('settings.created')}</dt><dd>{date(profile.createdAt)}</dd></div>
          <div className="summary__row"><dt>{t('settings.role')}</dt><dd>{roleName(session.jobPlan?.selectedRoleId)}</dd></div>
          <div className="summary__row">
            <dt>{t('settings.plans')}</dt>
            <dd><span>{num(profile.plans.length)}</span><Link className="summary__edit" to="/plans">{t('menu.plans')}</Link></dd>
          </div>
        </dl>
      </section>

      <section aria-labelledby="s-answers">
        <h2 id="s-answers">{t('settings.answers')}</h2>
        {session.jobPlan
          ? <AnswerSummary answers={session.jobPlan.answers} returnTo="settings" />
          : <p className="muted">{t('settings.noJobPlan')}</p>}
      </section>

      <section aria-labelledby="s-progress">
        <h2 id="s-progress">{t('settings.progress')}</h2>
        {progress.courses.length ? (
          <dl className="summary">
            {progress.courses.map((c) => (
              <div key={c.courseId} className="summary__row">
                <dt>{courseName(c.courseId)}</dt>
                <dd>
                  {t(`progress.status.${c.status}`)}
                  {c.stopReason && ` — ${t(`progress.reason.${c.stopReason}`)}`}
                  {c.certificateUrl && <span className="block break">{c.certificateUrl}</span>}
                </dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="muted">{t('settings.noProgress')}</p>
        )}
      </section>

      <section aria-labelledby="s-outcome">
        <h2 id="s-outcome">{t('settings.outcomeTitle')}</h2>
        {outcome ? (
          <dl className="summary">
            <div className="summary__row"><dt>{t('outcome.interview')}</dt><dd>{yn(outcome.gotInterview)}</dd></div>
            <div className="summary__row"><dt>{t('outcome.job')}</dt><dd>{yn(outcome.gotJob)}</dd></div>
            {(outcome.roleId || outcome.otherRole) && (
              <div className="summary__row"><dt>{t('outcome.role')}</dt><dd className="break">{outcome.otherRole ?? roleName(outcome.roleId)}</dd></div>
            )}
            {outcome.monthlySalaryInr !== undefined && (
              <div className="summary__row"><dt>{t('outcome.salary')}</dt><dd>₹{num(outcome.monthlySalaryInr)}</dd></div>
            )}
            {outcome.submittedAt && <div className="summary__row"><dt>{t('settings.outcomeDate')}</dt><dd>{date(outcome.submittedAt)}</dd></div>}
          </dl>
        ) : (
          <p className="muted">{t('settings.noOutcome')}</p>
        )}
      </section>

      <section className="card card--soft stack" aria-labelledby="s-download">
        <h2 id="s-download" className="h3">{t('settings.download.title')}</h2>
        <p>{t('settings.download.body')}</p>
        <Pill variant="outline" onClick={download}>{t('settings.download.cta')}</Pill>
        <p role="status" className="muted">{downloadMsg}</p>
      </section>

      <section className="card card--danger stack" aria-labelledby="s-delete">
        <h2 id="s-delete" className="h3">{t('settings.delete.title')}</h2>
        <p>{t('settings.delete.body')}</p>
        {!confirming ? (
          <Pill variant="outline" className="pill--danger-outline" onClick={() => setConfirming(true)}>{t('settings.delete.start')}</Pill>
        ) : (
          <>
            <label className="choice">
              <input type="checkbox" checked={understood} onChange={(e) => { setUnderstood(e.target.checked); setDeleteErr(undefined); }} aria-describedby={deleteErr ? 'delete-err' : undefined} />
              <span className="choice__text"><span className="choice__label">{t('settings.delete.understand')}</span></span>
            </label>
            {deleteErr && <div role="alert"><FieldError id="delete-err">{deleteErr}</FieldError></div>}
            <div className="actions">
              <Pill variant="danger" onClick={doDelete}>{t('settings.delete.confirm')}</Pill>
              <Pill variant="light" onClick={() => { setConfirming(false); setUnderstood(false); }}>{t('common.cancel')}</Pill>
            </div>
          </>
        )}
      </section>

      <p><PillLink to="/privacy" variant="light">{t('menu.privacy')}</PillLink></p>
    </section>
    </>
  );
}
