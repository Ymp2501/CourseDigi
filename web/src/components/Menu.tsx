// Full-screen midnight menu overlay (template's nav overlay) with the static aurora. Modal dialog:
// focus moves in, Tab is trapped, Esc closes, focus returns to the menu button.
import { useEffect, useRef } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAccount } from '../store/account';
import { ArrowUpRight, X } from './Icons';
import { LangSwitch } from './LangSwitch';
import { Aurora } from './Aurora';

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

  // No sign-in, so no log out. Adults: their pages. Guests: plans + start over. Nobody: get started.
  // Everyone also gets the browse pages (learn a skill, courses by field, recent jobs).
  const browse: Array<[string, string]> = [['/skills', 'menu.skills'], ['/fields', 'menu.courses'], ['/jobs', 'menu.jobs']];
  const account = useAccount();
  // Online copy: email account, or a Raasta card (people without email). Organisations have their own page.
  const accountLink: Array<[string, string]> = !account.enabled
    ? []
    : account.helping
      ? [['/org', 'menu.org']]
      : account.card
        ? [['/card', 'menu.card']]
        : account.user
          ? [['/account', 'menu.account'], ['/org', 'menu.org']]
          : [['/account', 'menu.signIn'], ['/card', 'menu.cardSignIn'], ['/org', 'menu.org']];
  const links: Array<[string, string]> =
    session.status === 'adult'
      ? [['/plans', 'menu.plans'], ['/progress', 'menu.progress'], ...browse, ['/settings', 'menu.settings'], ['/privacy', 'menu.privacy'], ['/founder', 'footer.founder']]
      : session.status === 'guest'
        ? [['/plans', 'menu.plans'], ...browse, ['/start-over', 'startOver.cta'], ['/privacy', 'menu.privacy'], ['/founder', 'footer.founder']]
        : [['/', 'menu.home'], ['/start', 'menu.getStarted'], ...browse, ['/privacy', 'menu.privacy'], ['/founder', 'footer.founder']];
  links.splice(1, 0, ...accountLink);

  return (
    <div id="site-menu" className="menu dark" role="dialog" aria-modal="true" aria-labelledby="menu-title" ref={ref}>
      <Aurora kind="band" follow={false} />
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
