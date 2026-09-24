import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useFlash } from '../store/flash';
import { useAsync } from '../lib/useAsync';
import { useOnline } from '../lib/useOnline';
import { normalisePhone } from '../lib/validate';
import { firstUnanswered } from '../config/questions';
import { getConsentProvider, type ConsentProvider } from '../consent';
import { AuthGate } from '../components/AuthGate';
import { PageTitle } from '../components/PageTitle';
import { Pill, PillLink } from '../components/PillButton';
import { Eyebrow, Spinner } from '../components/Bits';
import { FieldError, TextField } from '../components/Form';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';

const POLL_MS = 15000;

export default function ConsentScreen() {
  return (
    <AuthGate>
      <ConsentLoader />
    </AuthGate>
  );
}

function ConsentLoader() {
  const provider = useAsync(getConsentProvider, []);
  if (provider.status === 'error') return <ErrorState error={provider.error} onRetry={provider.retry} />;
  if (!provider.data) return <StateView kind="loading" />;
  return <ConsentView provider={provider.data} />;
}

function ConsentView({ provider }: { provider: ConsentProvider }) {
  const { t } = useI18n();
  const session = useSession();
  const { notify } = useFlash();
  const online = useOnline();
  const profile = session.profile!;
  const status = profile.consentStatus;
  const [phone, setPhone] = useState('');
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [checkMsg, setCheckMsg] = useState('');
  const input = useRef<HTMLInputElement>(null);

  const nextQ = firstUnanswered(session.answers);
  const continueTo = nextQ ? `/onboarding/${nextQ.id}` : '/roadmap';

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(undefined);
    try {
      await fn();
      await session.refreshProfile();
    } catch (e) {
      setError(t(errorMessageKey(e)));
    } finally {
      setBusy(false);
    }
  };

  const check = async (silent = false) => {
    try {
      const s = await provider.getStatus();
      if (s !== status) {
        await session.refreshProfile();
        if (s === 'approved') notify(t('consent.approvedFlash'));
      } else if (!silent) setCheckMsg(t('consent.stillWaiting'));
    } catch (e) {
      if (!silent) setCheckMsg(t(errorMessageKey(e)));
    }
  };

  // Poll while waiting — paused when offline or when the tab is hidden, to save data/battery.
  useEffect(() => {
    if (status !== 'pending' || !online) return;
    const id = setInterval(() => {
      if (!document.hidden) check(true);
    }, POLL_MS);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, online]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const p = normalisePhone(phone);
    const own = profile.contact.kind === 'phone' ? profile.contact.value : null;
    if (!p || p === own) {
      setError(t(p ? 'consent.sameNumber' : 'auth.contact.badPhone'));
      input.current?.focus();
      return;
    }
    run(() => provider.requestConsent(p));
  };

  if (status === 'not_needed' || status === 'approved') {
    return (
      <div className="shell narrow page">
        <StateView
          kind="empty"
          title={t(status === 'approved' ? 'consent.approved.title' : 'consent.notNeeded.title')}
          body={t(status === 'approved' ? 'consent.approved.body' : 'consent.notNeeded.body')}
          showHome={false}
          actions={<PillLink to={continueTo} arrow>{t('common.continue')}</PillLink>}
        />
      </div>
    );
  }

  return (
    <section className="shell narrow page">
      <Eyebrow>{t('consent.eyebrow')}</Eyebrow>
      {status === 'pending' ? (
        <>
          <PageTitle>{t('consent.waiting.title')}</PageTitle>
          <div className="card card--soft stack" aria-busy="true">
            <p className="row-inline">
              <Spinner /> <span>{t('consent.waiting.body', { phone: profile.parentPhoneMasked ?? '' })}</span>
            </p>
            <p className="muted">{t('consent.waiting.auto')}</p>
            <div className="actions">
              <Pill variant="outline" onClick={() => check(false)}>{t('consent.checkNow')}</Pill>
              <Pill variant="light" onClick={() => run(() => provider.cancel())} disabled={busy}>{t('consent.changeNumber')}</Pill>
            </div>
            <p role="status" className="muted">{checkMsg}</p>
          </div>
          {provider.simulateApproval && (
            <div className="demo stack">
              <p><strong>{t('demo.label')}</strong> {t('demo.consent')}</p>
              <Pill variant="outline" onClick={() => run(() => provider.simulateApproval!())} disabled={busy}>
                {t('demo.approve')}
              </Pill>
            </div>
          )}
          {error && <div role="alert"><FieldError>{error}</FieldError></div>}
          <h2>{t('consent.meanwhile.title')}</h2>
          <p>{t('consent.meanwhile.body')}</p>
          <PillLink to={continueTo} arrow block>{t('consent.continueGuest')}</PillLink>
        </>
      ) : (
        <>
          <PageTitle>{t('consent.ask.title')}</PageTitle>
          {status === 'declined' && <p className="banner banner--guest">{t('consent.declined')}</p>}
          <p className="lead">{t('consent.ask.lead')}</p>
          <form noValidate onSubmit={submit} className="stack">
            <TextField
              ref={input}
              label={t('consent.phoneLabel')}
              hint={t('auth.contact.phoneHint')}
              type="tel"
              inputMode="numeric"
              autoComplete="off"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              error={error}
            />
            <Pill type="submit" arrow block disabled={busy} aria-busy={busy || undefined}>
              {busy ? t('common.wait') : t('consent.send')}
            </Pill>
          </form>
          <p className="muted">{t('consent.ask.skip')}</p>
          <PillLink to={continueTo} variant="light" block>{t('consent.continueGuest')}</PillLink>
        </>
      )}
    </section>
  );
}
