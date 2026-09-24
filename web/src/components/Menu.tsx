// Full-screen LIGHT menu overlay (template's nav overlay, recoloured). Modal dialog:
// focus moves in, Tab is trapped, Esc closes, focus returns to the menu button.
import { useEffect, useRef } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { ArrowUpRight, X } from './Icons';
import { LangSwitch } from './LangSwitch';

export function Menu({ onClose }: { onClose(): void }) {
  const { t } = useI18n();
  const session = useSession();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current!;
    el.querySelector<HTMLElement>('a, button')?.focus();
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      if (e.key !== 'Tab') return;
      const items = [...el.querySelectorAll<HTMLElement>('a, button')];
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKey);
    // Close when the route changes (a link inside was followed).
    window.addEventListener('hashchange', onClose);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener('keydown', onKey);
      window.removeEventListener('hashchange', onClose);
    };
  }, [onClose]);

  // No sign-in, so no log out. Adults: their pages. Guests: roadmap + start over. Nobody: get started.
  const links: Array<[string, string]> =
    session.status === 'adult'
      ? [['/roadmap', 'menu.roadmap'], ['/progress', 'menu.progress'], ['/settings', 'menu.settings'], ['/privacy', 'menu.privacy']]
      : session.status === 'guest'
        ? [['/roadmap', 'menu.roadmap'], ['/start-over', 'startOver.cta'], ['/privacy', 'menu.privacy']]
        : [['/', 'menu.home'], ['/start', 'menu.getStarted'], ['/privacy', 'menu.privacy']];

  return (
    <div id="site-menu" className="menu" role="dialog" aria-modal="true" aria-labelledby="menu-title" ref={ref}>
      <div className="shell menu__top">
        <h2 id="menu-title" className="menu__title">
          {t('header.menu')}
        </h2>
        <div className="header__tools">
          <LangSwitch />
          <button type="button" className="ctrl" onClick={onClose}>
            <X />
            <span>{t('common.close')}</span>
          </button>
        </div>
      </div>
      <nav className="shell" aria-label={t('menu.navLabel')}>
        <ul className="menu__list">
          {links.map(([to, key]) => (
            <li key={to}>
              <a className="row-link" href={`#${to}`} onClick={onClose}>
                <span>{t(key)}</span>
                <ArrowUpRight />
              </a>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
