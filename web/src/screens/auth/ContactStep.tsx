import { useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { navigate, useLocation } from '../../lib/router';
import { normaliseContact } from '../../lib/validate';
import * as api from '../../api';
import type { ContactKind } from '../../api';
import { PageTitle } from '../../components/PageTitle';
import { Pill } from '../../components/PillButton';
import { BackButton, Eyebrow } from '../../components/Bits';
import { ChoiceGroup, FieldError, TextField } from '../../components/Form';
import { errorMessageKey } from '../../components/StateView';

/** Step 1 of sign-up, and the whole first half of log-in: phone OR email. */
export default function ContactStep() {
  const { t } = useI18n();
  const { path } = useLocation();
  const session = useSession();
  const mode = path === '/login' ? 'login' : 'signup';
  const prev = session.flow.contact;
  const [kind, setKind] = useState<ContactKind>(prev?.kind ?? 'phone');
  const [value, setValue] = useState(prev?.value ?? '');
  const [error, setError] = useState<string>();
  const [apiError, setApiError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setApiError(undefined);
    const contact = normaliseContact({ kind, value });
    if (!contact) {
      setError(t(kind === 'phone' ? 'auth.contact.badPhone' : 'auth.contact.badEmail'));
      input.current?.focus();
      return;
    }
    setError(undefined);
    setBusy(true);
    try {
      const { resendAfter } = await api.requestOtp(contact);
      session.setFlow({ mode, contact, resendAfter });
      navigate('/verify');
    } catch (err) {
      setApiError(t(errorMessageKey(err)));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="shell narrow page">
      <BackButton onClick={() => navigate(mode === 'login' ? '/' : '/start')} />
      {mode === 'signup' && <Eyebrow>{t('auth.step', { n: 1, total: 4 })}</Eyebrow>}
      <PageTitle>{t(mode === 'login' ? 'auth.login.title' : 'auth.signup.title')}</PageTitle>
      <p className="lead">{t('auth.contact.lead')}</p>
      <form noValidate onSubmit={submit} className="stack">
        <ChoiceGroup
          legend={t('auth.contact.kindLegend')}
          type="radio"
          name="contact-kind"
          className="choices--segmented"
          value={kind}
          onChange={(v) => {
            setKind(v as ContactKind);
            setValue('');
            setError(undefined);
          }}
          options={[
            { value: 'phone', label: t('auth.contact.phone') },
            { value: 'email', label: t('auth.contact.email') },
          ]}
        />
        {kind === 'phone' ? (
          <TextField
            key="phone"
            ref={input}
            label={t('auth.contact.phoneLabel')}
            hint={t('auth.contact.phoneHint')}
            type="tel"
            inputMode="numeric"
            autoComplete="tel-national"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            error={error}
          />
        ) : (
          <TextField
            key="email"
            ref={input}
            label={t('auth.contact.emailLabel')}
            hint={t('auth.contact.emailHint')}
            type="email"
            autoComplete="email"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            error={error}
          />
        )}
        {apiError && <div role="alert"><FieldError>{apiError}</FieldError></div>}
        <Pill type="submit" arrow block disabled={busy} aria-busy={busy || undefined}>
          {busy ? t('common.wait') : t('auth.contact.send')}
        </Pill>
      </form>
      <p className="muted">
        {mode === 'login' ? (
          <>{t('auth.login.new')} <a href="#/start">{t('menu.getStarted')}</a></>
        ) : (
          <>{t('entry.haveAccount')} <a href="#/login">{t('menu.login')}</a></>
        )}
      </p>
    </section>
  );
}
