import { useState } from 'react';
import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { navigate } from '../../lib/router';
import { isMinor } from '../../lib/age';
import * as api from '../../api';
import { PageTitle } from '../../components/PageTitle';
import { Pill, PillLink } from '../../components/PillButton';
import { BackButton, Eyebrow } from '../../components/Bits';
import { FieldError } from '../../components/Form';
import { StateView, errorMessageKey } from '../../components/StateView';
import { cloudEnabled } from '../../lib/cloud';

/**
 * Plain-language notice for the device-only account model. During "Get started" it ends with ONE
 * button that saves a profile on this device. Under 18, a parent or guardian must agree first (India's
 * DPDP Act 2023: consent for a child's data comes from the parent); without that, guest mode (nothing saved). Opened from the menu/footer it is read-only.
 */
export default function Privacy() {
  const { t } = useI18n();
  const session = useSession();
  const year = session.pendingYear;
  const creating = !!year && session.status !== 'adult';
  const minor = !!year && isMinor(year);
  const [parentOk, setParentOk] = useState(false);
  const [error, setError] = useState<string>();
  const [blocked, setBlocked] = useState(false);

  const sections = ['what', 'where', api.isMockApi ? 'internetOff' : 'internetOn', 'who', 'delete', 'lost'] as const;

  const agree = () => {
    setError(undefined);
    if (minor && !parentOk) {
      setError(t('privacy.parentRequired'));
      return;
    }
    try {
      session.createAccount(year!);
      goOn();
    } catch (e) {
      if (e instanceof api.ApiError && e.code === 'storage') setBlocked(true);
      else setError(t(errorMessageKey(e)));
    }
  };

  // Next: back to what they picked before "Get started" (e.g. a skill), else the first question (job or skill).
  const goOn = () => {
    navigate(session.intent ?? '/onboarding/want', { replace: true });
    session.setIntent(undefined);
  };

  const asGuest = () => {
    session.startGuest(year!);
    goOn();
  };

  if (creating && blocked)
    return (
      <div className="shell narrow page">
        <StateView
          kind="error"
          title={t('storage.title')}
          body={t('storage.body')}
          onRetry={agree}
          actions={<Pill variant="light" onClick={asGuest}>{t('guestNotice.continue')}</Pill>}
        />
      </div>
    );

  return (
    <section className="shell narrow page">
      {creating && (
        <>
          <BackButton onClick={() => navigate('/birth-year')} />
          <Eyebrow>{t('start.step', { n: 2, total: 2 })}</Eyebrow>
        </>
      )}
      <PageTitle>{t('privacy.title')}</PageTitle>
      <p className="lead">{t(creating ? (minor ? 'privacy.leadMinor' : 'privacy.lead') : 'privacy.leadReadOnly') + (cloudEnabled && creating ? ` ${t('privacy.leadAcct')}` : '')}</p>
      <div className="cards">
        {sections.map((s) => (
          <section key={s} className="card card--soft">
            <h2 className="h3">{t(`privacy.${s}.title`)}</h2>
            <p>{t(cloudEnabled && s === 'where' ? 'privacy.where.bodyAcct' : `privacy.${s}.body`)}</p>
          </section>
        ))}
        {cloudEnabled && (
          <section className="card card--soft">
            <h2 className="h3">{t('privacy.accountTitle')}</h2>
            <p>{t('privacy.accountBody')}</p>
          </section>
        )}
      </div>
      {creating ? (
        <div className="stack">
          {minor && (
            <label className="choice">
              <input type="checkbox" checked={parentOk} onChange={(e) => { setParentOk(e.target.checked); setError(undefined); }} aria-describedby={error ? 'privacy-err' : undefined} />
              <span className="choice__text"><span className="choice__label">{t('privacy.parentConsent')}</span></span>
            </label>
          )}
          {error && <div role="alert"><FieldError id="privacy-err">{error}</FieldError></div>}
          <Pill arrow block onClick={agree}>{t(minor ? 'privacy.agreeParent' : 'privacy.agree')}</Pill>
          {minor && (
            <>
              <p className="muted">{t('privacy.guestHint')}</p>
              <Pill variant="light" block onClick={asGuest}>{t('guestNotice.continue')}</Pill>
            </>
          )}
        </div>
      ) : (
        session.status === 'none' && <p><PillLink to="/start" arrow>{t('menu.getStarted')}</PillLink></p>
      )}
    </section>
  );
}
