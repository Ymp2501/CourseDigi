import { useI18n } from '../i18n';
import { Link } from '../lib/router';

/** Light rounded footer with the big faint watermark from the template. */
export function Footer() {
  const { t } = useI18n();
  return (
    <footer className="shell footer-wrap">
      <div className="footer">
        <p className="footer__tagline">{t('footer.tagline')}</p>
        <ul className="footer__links">
          <li><Link to="/start">{t('menu.getStarted')}</Link></li>
          <li><Link to="/login">{t('menu.login')}</Link></li>
          <li><Link to="/privacy">{t('menu.privacy')}</Link></li>
          <li><Link to="/education">{t('footer.education')}</Link></li>
        </ul>
        <p className="footer__small">{t('footer.note')}</p>
        <p className="footer__mark" aria-hidden="true">CourseDigi</p>
      </div>
    </footer>
  );
}
