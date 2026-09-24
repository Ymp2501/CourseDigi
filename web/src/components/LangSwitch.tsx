import { useState } from 'react';
import { useI18n } from '../i18n';
import { useFlash } from '../store/flash';
import { Globe } from './Icons';

/** Switches between Hindi and English. Label is written in the *target* language. */
export function LangSwitch() {
  const { lang, setLang, t } = useI18n();
  const { notify } = useFlash();
  const [busy, setBusy] = useState(false);
  const next = lang === 'hi' ? 'en' : 'hi';
  const onClick = async () => {
    setBusy(true);
    try {
      await setLang(next);
    } catch {
      notify(t('header.langFailed'));
    } finally {
      setBusy(false);
    }
  };
  return (
    <button type="button" lang={next} className="ctrl" onClick={onClick} aria-busy={busy || undefined} aria-label={t('header.switchLang')}>
      <Globe />
      <span lang={next}>{next === 'en' ? 'English' : 'हिन्दी'}</span>
    </button>
  );
}

