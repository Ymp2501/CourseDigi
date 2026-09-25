import { useI18n } from '../i18n';
import { Link, useLocation } from '../lib/router';
import { useSession } from '../store/session';
import { useReveal } from '../lib/useReveal';
import { PillLink } from './PillButton';
import { LineReveal } from './Motion';

/** Light footer with rounded top corners, a line-reveal call to action and the big faint watermark. */
export function Footer() {
  const { t } = useI18n();
  const { status } = useSession();
  const { path } = useLocation();
  const [ref, shown] = useReveal<HTMLDivElement>();
  return (
    <footer className="footer">
      <div className="shell">
        <div ref={ref} className={`footer__cta rvp${shown ? ' is-in' : ''}`}>
          <h2 className="footer__title"><LineReveal text={t('footer.cta')} /></h2>
          <p className="footer__tagline">{t('footer.tagline')}</p>
          {path !== '/start' && (
            status === 'none'
              ? <PillLink to="/start" arrow>{t('menu.getStarted')}</PillLink>
              : <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>
          )}
        </div>
        <div className="footer__cols">
          <div>
            <p className="footer__head">{t('footer.colStart')}</p>
            <ul className="footer__links">
              <li><Link to="/start">{t('menu.getStarted')}</Link></li>
              <li><Link to="/education">{t('footer.education')}</Link></li>
            </ul>
          </div>
          <div>
            <p className="footer__head">{t('footer.colData')}</p>
            <ul className="footer__links">
              <li><Link to="/privacy">{t('menu.privacy')}</Link></li>
            </ul>
          </div>
          <p className="footer__small">{t('footer.note')}</p>
        </div>
      </div>
      <p className="footer__mark" aria-hidden="true">CourseDigi</p>
    </footer>
  );
}
