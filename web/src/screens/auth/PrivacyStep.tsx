import { useState } from 'react';
import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { navigate } from '../../lib/router';
import { isMinor } from '../../lib/age';
import * as api from '../../api';
import { PageTitle } from '../../components/PageTitle';
import { Pill } from '../../components/PillButton';
import { BackButton, Eyebrow } from '../../components/Bits';
import { FieldError } from '../../components/Form';
import { errorMessageKey } from '../../components/StateView';

const SECTIONS = ['what', 'why', 'who', 'delete'] as const;

/**
 * Plain-language privacy notice. During sign-up it ends with ONE "I agree" button that creates
 * the account. Opened from the menu/footer it is read-only.
 */
export default function PrivacyStep() {
  const { t } = useI18n();
  const session = useSession();
  const { flow } = session;
  const signingUp = !!(flow.verificationToken && flow.yearOfBirth);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  const agree = async () => {
    setBusy(true);
    setError(undefined);
    try {
      const res = await api.createAccount({ verificationToken: flow.verificationToken!, yearOfBirth: flow.yearOfBirth!, privacyAccepted: true });
      await session.startSession(res.sessionToken);
      session.setFlow({ mode: 'signup' });
      navigate(isMinor(flow.yearOfBirth!) ? '/consent' : '/onboarding/qualification', { replace: true });
    } catch (err) {
      setError(t(errorMessageKey(err)));
      setBusy(false);
    }
  };

  return (
    <section className="shell narrow page">
      {signingUp && (
        <>
          <BackButton onClick={() => navigate('/birth-year')} />
          <Eyebrow>{t('auth.step', { n: 4, total: 4 })}</Eyebrow>
        </>
      )}
      <PageTitle>{t('privacy.title')}</PageTitle>
      <p className="lead">{t('privacy.lead')}</p>
      <div className="cards">
        {SECTIONS.map((s) => (
          <section key={s} className="card card--soft">
            <h2 className="h3">{t(`privacy.${s}.title`)}</h2>
            <p>{t(`privacy.${s}.body`)}</p>
          </section>
        ))}
        {signingUp && isMinor(flow.yearOfBirth!) && (
          <section className="card card--accent">
            <h2 className="h3">{t('privacy.minor.title')}</h2>
            <p>{t('privacy.minor.body')}</p>
          </section>
        )}
      </div>
      {signingUp && (
        <div className="stack">
          {error && <div role="alert"><FieldError>{error}</FieldError></div>}
          <Pill arrow block onClick={agree} disabled={busy} aria-busy={busy || undefined}>
            {busy ? t('common.wait') : t('privacy.agree')}
          </Pill>
        </div>
      )}
    </section>
  );
}
