import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { useFlash } from '../../store/flash';
import { navigate } from '../../lib/router';
import { maskContact } from '../../lib/validate';
import { nextStepFor } from '../../lib/nextStep';
import * as api from '../../api';
import { PageTitle } from '../../components/PageTitle';
import { Pill, PillLink } from '../../components/PillButton';
import { BackButton, Eyebrow } from '../../components/Bits';
import { FieldError, TextField } from '../../components/Form';
import { StateView, errorMessageKey } from '../../components/StateView';

export default function OtpStep() {
  const { t } = useI18n();
  const session = useSession();
  const { notify } = useFlash();
  const { flow } = session;
  const [code, setCode] = useState('');
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(flow.resendAfter ?? 30);
  const [status, setStatus] = useState('');
  const input = useRef<HTMLInputElement>(null);

  // Resend countdown.
  useEffect(() => {
    if (wait <= 0) return;
    const id = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(id);
  }, [wait]);

  if (!flow.contact) {
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('auth.otp.noContact')} body={t('auth.otp.noContactBody')} actions={<PillLink to="/signup" arrow>{t('common.startAgain')}</PillLink>} />
      </div>
    );
  }
  const contact = flow.contact;

  const fail = (msg: string) => {
    setError(msg);
    input.current?.focus();
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const c = code.replace(/\s/g, '');
    if (!/^\d{6}$/.test(c)) return fail(t('auth.otp.badFormat'));
    setError(undefined);
    setBusy(true);
    try {
      const res = await api.verifyOtp(contact, c);
      if (res.existingAccount && res.sessionToken) {
        const profile = await session.startSession(res.sessionToken);
        session.setFlow({ mode: 'signup' });
        notify(t('auth.welcomeBack'));
        navigate(nextStepFor(profile, profile.answers), { replace: true });
      } else {
        if (flow.mode === 'login') notify(t('auth.noAccount'));
        session.setFlow({ ...flow, verificationToken: res.verificationToken });
        navigate('/birth-year');
      }
    } catch (err) {
      setBusy(false);
      fail(err instanceof api.ApiError && err.code === 'invalid_otp' ? t('auth.otp.wrong') : t(errorMessageKey(err)));
    }
  };

  const resend = async () => {
    setStatus('');
    try {
      const r = await api.requestOtp(contact);
      setWait(r.resendAfter);
      setStatus(t('auth.otp.resent'));
    } catch (err) {
      setStatus(t(errorMessageKey(err)));
    }
  };

  return (
    <section className="shell narrow page">
      <BackButton onClick={() => navigate(flow.mode === 'login' ? '/login' : '/signup')} label={t('auth.otp.change')} />
      {flow.mode === 'signup' && <Eyebrow>{t('auth.step', { n: 2, total: 4 })}</Eyebrow>}
      <PageTitle>{t('auth.otp.title')}</PageTitle>
      <p className="lead">{t('auth.otp.lead', { contact: maskContact(contact) })}</p>
      <p className="muted">{t('auth.otp.whatIs')}</p>
      {api.isMockApi && (
        <p className="demo" role="note">
          <strong>{t('demo.label')}</strong> {t('demo.otp')}
        </p>
      )}
      <form noValidate onSubmit={submit} className="stack">
        <TextField
          ref={input}
          label={t('auth.otp.label')}
          hint={t('auth.otp.hint')}
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={7}
          className="field--otp"
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/[^\d ]/g, ''))}
          error={error}
        />
        <Pill type="submit" arrow block disabled={busy} aria-busy={busy || undefined}>
          {busy ? t('common.wait') : t('auth.otp.verify')}
        </Pill>
      </form>
      <div className="resend">
        {wait > 0 ? (
          <p className="muted">{t('auth.otp.wait', { s: wait })}</p>
        ) : (
          <Pill variant="outline" onClick={resend}>{t('auth.otp.resend')}</Pill>
        )}
        <p role="status" className="muted">{status}</p>
      </div>
    </section>
  );
}
