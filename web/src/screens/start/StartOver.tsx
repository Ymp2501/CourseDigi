import { useState } from 'react';
import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { useFlash } from '../../store/flash';
import { navigate } from '../../lib/router';
import { PageTitle } from '../../components/PageTitle';
import { Pill, PillLink } from '../../components/PillButton';
import { FieldError } from '../../components/Form';
import { StateView, errorMessageKey } from '../../components/StateView';

/** Confirmation before erasing everything on this device and going back to the first question. */
export default function StartOver() {
  const { t } = useI18n();
  const session = useSession();
  const { notify } = useFlash();
  const [error, setError] = useState<string>();

  if (session.status === 'none')
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('startOver.nothing.title')} body={t('startOver.nothing.body')} actions={<PillLink to="/start" arrow>{t('menu.getStarted')}</PillLink>} />
      </div>
    );

  const confirm = () => {
    try {
      session.eraseAll();
      notify(t('startOver.done'));
      navigate('/start', { replace: true });
    } catch (e) {
      setError(t(errorMessageKey(e)));
    }
  };

  return (
    <section className="shell narrow page">
      <PageTitle>{t('startOver.title')}</PageTitle>
      <div className="card card--danger stack">
        <p>{t(session.isGuest ? 'startOver.bodyGuest' : 'startOver.body')}</p>
        {error && <div role="alert"><FieldError>{error}</FieldError></div>}
        <div className="actions">
          <Pill variant="danger" onClick={confirm}>{t('startOver.confirm')}</Pill>
          <PillLink to={session.isGuest ? '/roadmap' : '/'} variant="light">{t('common.cancel')}</PillLink>
        </div>
      </div>
    </section>
  );
}
