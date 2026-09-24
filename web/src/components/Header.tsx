import { useCallback, useRef, useState } from 'react';
import { useI18n } from '../i18n';
import { Link } from '../lib/router';
import { Menu as MenuIcon, Spark } from './Icons';
import { Menu } from './Menu';
import { LangSwitch } from './LangSwitch';

export function Header() {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const menuBtn = useRef<HTMLButtonElement>(null);
  const close = useCallback(() => {
    setOpen(false);
    menuBtn.current?.focus();
  }, []);
  return (
    <header className="header">
      <div className="shell header__row">
        <Link to="/" className="brand" aria-label={t('header.home')}>
          <Spark className="brand__mark" />
          <span className="brand__name">CourseDigi</span>
        </Link>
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
      {open && (
<Menu onClose={close} />
      )}
    </header>
  );
}
