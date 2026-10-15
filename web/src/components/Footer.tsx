import { useI18n } from '../i18n';
import { Link } from '../lib/router';
import { useSession } from '../store/session';
import { PillLink } from './PillButton';
import { WordReveal } from './Motion';
import { Aurora } from './Aurora';
import { cloudEnabled } from '../lib/cloud';

/** Landing: the midnight footer with the word-reveal call to action, link columns and the giant watermark.
 *  Every other page: a slim row of links (the page's own button is its one call to action). */
export function Footer({ full }: { full?: boolean }) {
  const { t } = useI18n();
  const { status } = useSession();
  if (!full)
    return (
      <footer className="footer footer--slim dark">
        <div className="shell footer__slim">
          <ul className="footer__row">
            <li><Link to="/start">{t('menu.getStarted')}</Link></li>
            <li><Link to="/skills">{t('menu.skills')}</Link></li>
            <li><Link to="/education">{t('footer.education')}</Link></li>
            <li><Link to="/fields">{t('menu.courses')}</Link></li>
            <li><Link to="/jobs">{t('menu.jobs')}</Link></li>
            <li><Link to="/privacy">{t('menu.privacy')}</Link></li>
            <li><Link to="/founder">{t('footer.founder')}</Link></li>
          </ul>
          <p className="footer__small">{t(cloudEnabled ? 'footer.noteAcct' : 'footer.note')}</p>
        </div>
      </footer>
    );
  return (
    <footer className="footer dark">
      <Aurora kind="band" />
      <div className="shell">
        <div className="footer__cta">
          <div data-rv="words">
            <h2 className="footer__title"><WordReveal text={t('footer.cta')} /></h2>
          </div>
          <p className="footer__tagline" data-rv="">{t('footer.tagline')}</p>
          <div data-rv="">
            {status === 'none'
              ? <PillLink to="/start" arrow>{t('menu.getStarted')}</PillLink>
              : <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>}
          </div>
        </div>
        <div className="footer__cols">
          <div>
            <p className="footer__head">{t('footer.colStart')}</p>
            <ul className="footer__links">
              <li><Link to="/start">{t('menu.getStarted')}</Link></li>
              <li><Link to="/skills">{t('menu.skills')}</Link></li>
            <li><Link to="/education">{t('footer.education')}</Link></li>
            </ul>
          </div>
          <div>
            <p className="footer__head">{t('footer.colExplore')}</p>
            <ul className="footer__links">
              <li><Link to="/fields">{t('menu.courses')}</Link></li>
              <li><Link to="/jobs">{t('menu.jobs')}</Link></li>
              <li><Link to="/founder">{t('footer.founder')}</Link></li>
            </ul>
          </div>
          <div>
            <p className="footer__head">{t('footer.colData')}</p>
            <ul className="footer__links">
              <li><Link to="/privacy">{t('menu.privacy')}</Link></li>
            </ul>
          </div>
          <p className="footer__small">{t(cloudEnabled ? 'footer.noteAcct' : 'footer.note')}</p>
        </div>
      </div>
      <p className="footer__mark" aria-hidden="true" data-px="">CourseDigi</p>
    </footer>
  );
}
