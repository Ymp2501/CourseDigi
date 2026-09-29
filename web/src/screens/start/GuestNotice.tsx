import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { navigate } from '../../lib/router';
import { PageTitle } from '../../components/PageTitle';
import { Pill, PillLink } from '../../components/PillButton';
import { BackButton, Eyebrow } from '../../components/Bits';
import { StateView } from '../../components/StateView';

/** Under 18: nothing is saved. A short, friendly screen, then onboarding as a guest. */
export default function GuestNotice() {
  const { t } = useI18n();
  const session = useSession();
  const year = session.pendingYear;

  if (!year && session.status !== 'guest')
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('start.missing.title')} body={t('start.missing.body')} actions={<PillLink to="/birth-year" arrow>{t('common.startAgain')}</PillLink>} />
      </div>
    );

  const go = () => {
    if (year) session.startGuest(year);
    // New guest: back to what they picked before (e.g. a skill), else the first question (job or skill).
    const to = year ? session.intent ?? '/onboarding/want' : session.plans.length ? '/roadmap' : '/onboarding/want';
    session.setIntent(undefined);
    navigate(to, { replace: true });
  };

  return (
    <section className="shell narrow page">
      <BackButton onClick={() => navigate('/birth-year')} />
      <Eyebrow>{t('start.step', { n: 2, total: 2 })}</Eyebrow>
      <PageTitle>{t('guestNotice.title')}</PageTitle>
      <p className="lead">{t('guestNotice.body')}</p>
      <div className="card card--soft">
        <p>{t('guestNotice.more')}</p>
      </div>
      <Pill arrow block onClick={go}>{t('guestNotice.continue')}</Pill>
    </section>
  );
}
