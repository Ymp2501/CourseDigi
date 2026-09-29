import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { PillLink } from './PillButton';

/** The page's one primary button on browse pages (in the hero): make a roadmap, or go back to yours. */
export function RoadmapCta() {
  const { t } = useI18n();
  const { status } = useSession();
  return (
    <div className="phero__cta" data-rv="">
      {status === 'none'
        ? <PillLink to="/start" arrow>{t('cta.start')}</PillLink>
        : <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>}
    </div>
  );
}
