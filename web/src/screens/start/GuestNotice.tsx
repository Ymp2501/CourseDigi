import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { navigate } from '../../lib/router';
import { firstUnanswered } from '../../config/questions';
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
    const q = firstUnanswered(year ? {} : session.answers);
    navigate(q ? `/onboarding/${q.id}` : '/roadmap', { replace: true });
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
