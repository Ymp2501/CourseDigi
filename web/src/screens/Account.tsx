// #/account: the optional online account. Signed out: email → 6-digit code (with agreement, and parent/guardian
// agreement under 18, plus an optional research opt-in). Signed in: what is saved, the research choice, sign out
// (removes the data from this phone; it stays in the account) and delete account. See store/account.tsx.
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAccount } from '../store/account';
import { CloudError, isEmail } from '../lib/cloud';
import { isMinor } from '../lib/age';
import { navigate } from '../lib/router';
import { PageTitle } from '../components/PageTitle';
import { Eyebrow } from '../components/Bits';
import { Pill, PillLink } from '../components/PillButton';
import { FieldError, TextField } from '../components/Form';
import { StateView } from '../components/StateView';

export default function Account() {
  const { t } = useI18n();
  const acc = useAccount();
  useEffect(() => acc.wake(), [acc]);
  if (!acc.enabled)
    return <div className="shell narrow page"><StateView kind="empty" title={t('account.offTitle')} body={t('account.offBody')} /></div>;
  return (
    <section className="shell narrow page account">
      <Eyebrow>{t('account.eyebrow')}</Eyebrow>
      <PageTitle>{t(acc.user ? 'account.titleIn' : 'account.title')}</PageTitle>
      {!acc.ready ? (
        <p className="muted">{t('state.loading.title')}</p>
      ) : acc.helping ? (
        <div className="card stack"><p>{t('card.helpingNote', { name: acc.card!.firstName })}</p><PillLink to="/org" arrow>{t('help.backToOrg')}</PillLink></div>
      ) : acc.card ? (
        <div className="card stack"><p>{t('account.cardUser')}</p><PillLink to="/card" arrow>{t('menu.card')}</PillLink></div>
      ) : acc.user ? (
        <SignedIn />
      ) : (
        <EmailSignIn />
      )}
    </section>
  );
}

/** Email + 6-digit code. `staff`: organisation staff signing in to the organisation page (their own consent, no
 * research question, no parent agreement: staff are adults working for the organisation). */
export function EmailSignIn({ staff = false }: { staff?: boolean }) {
  const { t } = useI18n();
  const acc = useAccount();
  const session = useSession();
  const minor = !staff && !!session.profile && isMinor(session.profile.yearOfBirth);
  const [step, setStep] = useState<'email' | 'code'>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [consent, setConsent] = useState(false);
  const [research, setResearch] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  const [wait, setWait] = useState(0);
  const codeRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (wait <= 0) return;
    const id = window.setTimeout(() => setWait((w) => w - 1), 1000);
    return () => window.clearTimeout(id);
  }, [wait]);
  useEffect(() => {
    if (step === 'code') codeRef.current?.focus();
  }, [step]);

  const why = (e: unknown) => t(`account.err.${e instanceof CloudError ? e.code : 'server'}`);
  const send = async (e?: FormEvent) => {
    e?.preventDefault();
    setErr(undefined);
    if (!isEmail(email)) return setErr(t('account.err.bad_email'));
    if (!consent) return setErr(t(minor ? 'account.needParent' : 'account.needConsent'));
    setBusy(true);
    try {
      await acc.sendCode(email);
      setStep('code');
      setCode('');
      setWait(60);
    } catch (x) {
      setErr(why(x));
    } finally {
      setBusy(false);
    }
  };
  const check = async (e: FormEvent) => {
    e.preventDefault();
    setErr(undefined);
    if (!/^\d{6}$/.test(code.trim())) return setErr(t('account.err.bad_code'));
    setBusy(true);
    try {
      await acc.verify(email, code, { consent, research: staff ? false : research });
    } catch (x) {
      setErr(why(x));
    } finally {
      setBusy(false);
    }
  };

  if (step === 'code')
    return (
      <form className="card stack account__card" noValidate onSubmit={check}>
        <p className="lead">{t('account.codeSent', { email: email.trim() })}</p>
        <TextField
          ref={codeRef}
          label={t('account.codeLabel')}
          hint={t('account.codeHint')}
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]*"
          maxLength={6}
          className="account__code"
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
          error={err}
        />
        <Pill type="submit" arrow block disabled={busy}>{t('account.verify')}</Pill>
        <p className="row-inline wrap">
          <button type="button" className="text-link" disabled={wait > 0 || busy} onClick={() => send()}>
            {wait > 0 ? t('account.resendIn', { n: wait }) : t('account.resend')}
          </button>
          <button type="button" className="text-link" onClick={() => { setStep('email'); setErr(undefined); }}>{t('account.otherEmail')}</button>
        </p>
      </form>
    );

  return (
    <>
      {!staff && (
        <>
          <p className="lead">{t('account.lead')}</p>
          <ul className="account__why">
            {(['w1', 'w2', 'w3'] as const).map((k) => <li key={k}>{t(`account.${k}`)}</li>)}
          </ul>
        </>
      )}
      <form className="card stack account__card" noValidate onSubmit={send}>
        <TextField label={t('account.emailLabel')} hint={t('account.emailHint')} type="email" inputMode="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <label className="choice">
          <input type="checkbox" checked={consent} onChange={(e) => { setConsent(e.target.checked); setErr(undefined); }} />
          <span className="choice__text"><span className="choice__label">{t(staff ? 'org.staffConsent' : minor ? 'account.consentParent' : 'account.consent')}</span></span>
        </label>
        {!staff && (
          <label className="choice">
            <input type="checkbox" checked={research} onChange={(e) => setResearch(e.target.checked)} />
            <span className="choice__text">
              <span className="choice__label">{t('account.research')}</span>
              <span className="choice__hint">{t('account.researchHint')}</span>
            </span>
          </label>
        )}
        {err && <div role="alert"><FieldError>{err}</FieldError></div>}
        <Pill type="submit" arrow block disabled={busy}>{t('account.sendCode')}</Pill>
        <p className="muted">{t('account.noPassword')}</p>
      </form>
    </>
  );
}

function SignedIn() {
  const { t, date } = useI18n();
  const acc = useAccount();
  const session = useSession();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  const [confirm, setConfirm] = useState<'out' | 'delete'>();
  const run = async (fn: () => Promise<void>, then?: () => void) => {
    setBusy(true);
    setErr(undefined);
    try {
      await fn();
      then?.();
    } catch (x) {
      setErr(t(`account.err.${x instanceof CloudError ? x.code : 'server'}`));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="stack">
      <div className="card stack account__card">
        <p className="account__email">✉️ <b>{acc.user!.email}</b></p>
        <p className={acc.syncError ? 'danger-text' : 'account__ok'}>
          {acc.syncError ? t('account.syncFailed') : acc.syncing ? t('account.syncing') : acc.lastSync ? t('account.synced', { date: date(acc.lastSync) }) : t('account.syncReady')}
        </p>
        {session.status === 'none' && (
          <>
            <p>{t('account.noProfileYet')}</p>
            <PillLink to="/start" arrow>{t('menu.getStarted')}</PillLink>
          </>
        )}
      </div>
      <div className="card stack account__card">
        <label className="choice">
          <input type="checkbox" checked={acc.research} disabled={busy} onChange={(e) => run(() => acc.setResearch(e.target.checked))} />
          <span className="choice__text">
            <span className="choice__label">{t('account.research')}</span>
            <span className="choice__hint">{t('account.researchHint')}</span>
          </span>
        </label>
      </div>
      {err && <div role="alert"><FieldError>{err}</FieldError></div>}
      {confirm ? (
        <div className="card card--accent stack">
          <p><b>{t(confirm === 'out' ? 'account.outConfirm' : 'account.deleteConfirm')}</b></p>
          <div className="actions">
            <Pill variant={confirm === 'delete' ? 'danger' : 'dark'} disabled={busy}
              onClick={() => run(confirm === 'out' ? acc.signOut : acc.deleteAccount, () => { setConfirm(undefined); if (confirm === 'out') navigate('/'); })}>
              {t(confirm === 'out' ? 'account.signOut' : 'account.deleteYes')}
            </Pill>
            <Pill variant="light" onClick={() => setConfirm(undefined)}>{t('common.cancel')}</Pill>
          </div>
        </div>
      ) : (
        <div className="actions">
          <Pill variant="outline" onClick={() => setConfirm('out')}>{t('account.signOut')}</Pill>
          <Pill variant="danger" onClick={() => setConfirm('delete')}>{t('account.delete')}</Pill>
        </div>
      )}
    </div>
  );
}
