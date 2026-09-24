import { useState } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useFlash } from '../store/flash';
import { useAsync } from '../lib/useAsync';
import { navigate } from '../lib/router';
import * as api from '../api';
import { AuthGate } from '../components/AuthGate';
import { PageTitle } from '../components/PageTitle';
import { Pill, PillLink } from '../components/PillButton';
import { Eyebrow } from '../components/Bits';
import { FieldError } from '../components/Form';
import { AnswerSummary } from '../components/AnswerSummary';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';

export default function SettingsScreen() {
  return (
    <AuthGate>
      <SettingsView />
    </AuthGate>
  );
}

function SettingsView() {
  const { t, pick, num, date } = useI18n();
  const session = useSession();
  const { notify } = useFlash();
  const data = useAsync(() => api.getAccountData(), []);
  const [reminderBusy, setReminderBusy] = useState(false);
  // Optimistic: the switch moves at once; we put it back if saving fails.
  const [remindersOn, setRemindersOn] = useState<boolean | null>(null);
  const [reminderMsg, setReminderMsg] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [understood, setUnderstood] = useState(false);
  const [deleteErr, setDeleteErr] = useState<string>();
  const [deleting, setDeleting] = useState(false);

  if (data.status === 'error' && !data.data) return <div className="shell narrow page"><ErrorState error={data.error} onRetry={data.retry} /></div>;
  if (!data.data) return <div className="shell narrow page"><StateView kind="loading" /></div>;
  const { profile, progress, courseTitles } = data.data;

  const toggleReminders = async (on: boolean) => {
    setRemindersOn(on);
    setReminderBusy(true);
    setReminderMsg('');
    try {
      const p = await api.setReminders(on);
      session.setProfile(p);
      data.setData({ ...data.data!, profile: p });
      setReminderMsg(t(on ? 'settings.reminders.on' : 'settings.reminders.off'));
    } catch (e) {
      setRemindersOn(!on);
      setReminderMsg(t(errorMessageKey(e)));
    } finally {
      setReminderBusy(false);
    }
  };

  const doDelete = async () => {
    if (!understood) return setDeleteErr(t('settings.delete.mustTick'));
    setDeleting(true);
    setDeleteErr(undefined);
    try {
      await api.deleteAccount();
      session.endSession();
      notify(t('settings.delete.done'));
      navigate('/', { replace: true });
    } catch (e) {
      setDeleteErr(t(errorMessageKey(e)));
      setDeleting(false);
    }
  };

  const logout = async () => {
    await api.logout().catch(() => api.setToken(null));
    session.endSession();
    notify(t('menu.loggedOut'));
    navigate('/');
  };

  const outcome = progress.outcome;

  return (
    <section className="shell narrow page">
      <Eyebrow>{t('settings.eyebrow')}</Eyebrow>
      <PageTitle>{t('settings.title')}</PageTitle>
      <p className="lead">{t('settings.lead')}</p>

      <section className="card card--soft" aria-labelledby="s-details">
        <h2 id="s-details" className="h3">{t('settings.details')}</h2>
        <dl className="summary">
          <div className="summary__row"><dt>{t(profile.contact.kind === 'phone' ? 'auth.contact.phone' : 'auth.contact.email')}</dt><dd className="break">{profile.contact.value}</dd></div>
          <div className="summary__row"><dt>{t('settings.yob')}</dt><dd>{profile.yearOfBirth}</dd></div>
          <div className="summary__row"><dt>{t('settings.consent')}</dt><dd>{t(`consent.status.${profile.consentStatus}`)}{profile.parentPhoneMasked ? ` (${profile.parentPhoneMasked})` : ''}</dd></div>
          <div className="summary__row"><dt>{t('settings.created')}</dt><dd>{date(profile.createdAt)}</dd></div>
        </dl>
      </section>

      <section aria-labelledby="s-answers">
        <h2 id="s-answers">{t('settings.answers')}</h2>
        {session.isGuest && <p className="muted">{t('settings.guestAnswers')}</p>}
        <AnswerSummary answers={session.answers} returnTo="settings" />
      </section>

      <section aria-labelledby="s-progress">
        <h2 id="s-progress">{t('settings.progress')}</h2>
        {progress.courses.length ? (
          <dl className="summary">
            {progress.courses.map((c) => (
              <div key={c.courseId} className="summary__row">
                <dt>{pick(courseTitles[c.courseId] ?? { hi: c.courseId, en: c.courseId })}</dt>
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
        {outcome && (
          <p>
            {t('settings.outcome', {
              interview: t(outcome.gotInterview ? 'common.yes' : 'common.no'),
              job: t(outcome.gotJob ? 'common.yes' : 'common.no'),
            })}
            {outcome.monthlySalaryInr ? ` ${t('settings.salary', { amount: num(outcome.monthlySalaryInr) })}` : ''}
          </p>
        )}
      </section>

      <section className="card card--soft stack" aria-labelledby="s-reminders">
        <h2 id="s-reminders" className="h3">{t('settings.reminders.title')}</h2>
        <label className="choice switch">
          <input type="checkbox" role="switch" checked={remindersOn ?? profile.remindersOn} aria-busy={reminderBusy || undefined} onChange={(e) => toggleReminders(e.target.checked)} />
          <span className="choice__text">
            <span className="choice__label">{t('settings.reminders.label')}</span>
            <span className="choice__desc">{t('settings.reminders.note')}</span>
          </span>
        </label>
        <p role="status" className="muted">{reminderMsg}</p>
      </section>

      <section className="stack" aria-labelledby="s-logout">
        <h2 id="s-logout" className="h3">{t('menu.logout')}</h2>
        <Pill variant="outline" onClick={logout}>{t('menu.logout')}</Pill>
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
              <Pill variant="danger" onClick={doDelete} disabled={deleting} aria-busy={deleting || undefined}>
                {deleting ? t('common.wait') : t('settings.delete.confirm')}
              </Pill>
              <Pill variant="light" onClick={() => { setConfirming(false); setUnderstood(false); }}>{t('common.cancel')}</Pill>
            </div>
          </>
        )}
      </section>

      <p><PillLink to="/privacy" variant="light">{t('menu.privacy')}</PillLink></p>
    </section>
  );
}
