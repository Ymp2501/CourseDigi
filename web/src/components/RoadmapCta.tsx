import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { PillLink } from './PillButton';
import { Spark } from './Icons';

/** "Get my personal roadmap" card used under the course and job lists. */
export function RoadmapCta() {
  const { t } = useI18n();
  const { status } = useSession();
  return (
    <section className="cta-card dark" aria-labelledby="cta-title">
      <Spark className="cta-card__spark" aria-hidden="true" />
      <h2 id="cta-title" className="cta-card__title">{t('cta.title')}</h2>
      <p>{t('cta.body')}</p>
      {status === 'none'
        ? <PillLink to="/start" arrow>{t('cta.start')}</PillLink>
        : <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>}
    </section>
  );
}
