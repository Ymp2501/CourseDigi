import { useI18n } from '../i18n';
import { Link, useLocation } from '../lib/router';
import { useSession } from '../store/session';
import { PillLink } from './PillButton';
import { WordReveal } from './Motion';
import { Aurora } from './Aurora';

/** Midnight footer with rounded top corners, aurora + rays + grain, a word-reveal call to action and the
 *  giant watermark (drifts slightly with scroll). */
export function Footer() {
  const { t } = useI18n();
  const { status } = useSession();
  const { path } = useLocation();
  return (
    <footer className="footer dark">
      <Aurora kind="band" />
      <div className="shell">
        <div className="footer__cta">
          <div data-rv="words">
            <h2 className="footer__title"><WordReveal text={t('footer.cta')} /></h2>
          </div>
          <p className="footer__tagline" data-rv="">{t('footer.tagline')}</p>
          {path !== '/start' && (
            <div data-rv="">
              {status === 'none'
                ? <PillLink to="/start" arrow>{t('menu.getStarted')}</PillLink>
                : <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>}
            </div>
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
            <p className="footer__head">{t('footer.colExplore')}</p>
            <ul className="footer__links">
              <li><Link to="/fields">{t('menu.courses')}</Link></li>
              <li><Link to="/jobs">{t('menu.jobs')}</Link></li>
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
      <p className="footer__mark" aria-hidden="true" data-px="">CourseDigi</p>
    </footer>
  );
}
