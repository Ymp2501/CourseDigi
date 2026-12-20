import { useI18n } from '../i18n';
import { PageTitle } from '../components/PageTitle';
import { PillLink } from '../components/PillButton';
import { Eyebrow } from '../components/Bits';
import { SkillSwitch } from '../components/FlowSwitch';
import { useAccount } from '../store/account';

/** First question: job-seeker or not. "No" needs no profile. */
export default function Entry() {
  const { t } = useI18n();
  const acc = useAccount();
  return (
    <section className="shell narrow page">
      <Eyebrow>{t('entry.eyebrow')}</Eyebrow>
      <PageTitle>{t('entry.title')}</PageTitle>
      <p className="lead">{t('entry.help')}</p>
      <div className="stack">
        <PillLink to="/birth-year" arrow block>{t('entry.yes')}</PillLink>
        <PillLink to="/education" variant="light" block>{t('entry.no')}</PillLink>
      </div>
      <SkillSwitch />
      {acc.enabled && !acc.card && !acc.user && (
        <div className="card card--soft stack entry__card">
          <p>{t('entry.cardLead')}</p>
          <div className="actions">
            <PillLink to="/card/new" variant="light">{t('entry.withOrg')}</PillLink>
            <PillLink to="/card" variant="outline">{t('menu.cardSignIn')}</PillLink>
          </div>
        </div>
      )}
    </section>
  );
}
