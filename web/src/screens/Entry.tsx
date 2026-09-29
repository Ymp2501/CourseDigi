import { useI18n } from '../i18n';
import { PageTitle } from '../components/PageTitle';
import { PillLink } from '../components/PillButton';
import { Eyebrow } from '../components/Bits';
import { SkillSwitch } from '../components/FlowSwitch';

/** First question: job-seeker or not. "No" needs no profile. */
export default function Entry() {
  const { t } = useI18n();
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
    </section>
  );
}
