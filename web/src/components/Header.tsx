import { useCallback, useEffect, useRef, useState } from 'react';
import { useI18n } from '../i18n';
import { Link, useLocation } from '../lib/router';
import { Menu as MenuIcon, Spark } from './Icons';
import { Menu } from './Menu';
import { LangSwitch } from './LangSwitch';
import { useSession } from '../store/session';
import { getProgress } from '../api';
import { emptyLog, streakInfo } from '../lib/streak';

/** Short links shown in the header from 48rem up (on phones they are in the menu). "My plans" once there is a profile. */
const NAV: Array<[string, string]> = [['/fields', 'nav.courses'], ['/jobs', 'nav.jobs'], ['/founder', 'nav.founder']];
const NAV_PLANS: [string, string] = ['/plans', 'nav.plans'];

/** Dark midnight band with a faint aurora glow — the one element every page shares. */
export function Header() {
  const { t } = useI18n();
  const { path } = useLocation();
  const { status } = useSession();
  const nav = status === 'none' ? NAV : [NAV_PLANS, ...NAV];
  // The study streak link, with today's count for a saved profile (re-read on every page change).
  const [streak, setStreak] = useState<number | null>(null);
  useEffect(() => {
    if (status !== 'adult') return setStreak(null);
    let alive = true;
    getProgress().then((p) => alive && setStreak(streakInfo(p.study ?? emptyLog()).current), () => undefined);
    return () => {
      alive = false;
    };
  }, [status, path]);
  const [open, setOpen] = useState(false);
  const menuBtn = useRef<HTMLButtonElement>(null);
  const close = useCallback(() => {
    setOpen(false);
    menuBtn.current?.focus();
  }, []);
  return (
    <header className="header dark">
      <div className="shell header__row">
        <Link to="/" className="brand" aria-label={t('header.home')}>
          <Spark className="brand__mark" />
          <span className="brand__name">CourseDigi</span>
        </Link>
        <nav className="header__nav" aria-label={t('nav.label')}>
          {nav.map(([to, key]) => (
            <Link key={to} to={to} className="header__link" aria-current={path === to || path.startsWith(`${to}/`) ? 'page' : undefined}>
              {t(key)}
            </Link>
          ))}
          <Link to="/progress" className="header__link header__streak" aria-current={path === '/progress' ? 'page' : undefined} aria-label={streak ? t('nav.streakN', { n: streak }) : undefined}>
            <span aria-hidden="true">🔥</span> {t('nav.streak')}
            {!!streak && <span className="header__count" aria-hidden="true">{streak}</span>}
          </Link>
        </nav>
        <div className="header__tools">
          <LangSwitch />
          <button
            ref={menuBtn}
            type="button"
            className="ctrl"
            aria-expanded={open}
            aria-controls="site-menu"
            onClick={() => setOpen(true)}
          >
            <MenuIcon />
            <span>{t('header.menu')}</span>
          </button>
        </div>
      </div>
      {open && <Menu onClose={close} />}
    </header>
  );
}
