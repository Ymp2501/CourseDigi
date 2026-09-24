import { useI18n } from '../i18n';
import { useOnline } from '../lib/useOnline';
import { useSession } from '../store/session';
import { useFlash } from '../store/flash';
import { Link } from '../lib/router';
import { X } from './Icons';

/** App-wide offline notice (online/offline events). */
export function OfflineBanner() {
  const { t } = useI18n();
  const online = useOnline();
  return (
    <div role="status" className="shell">
      {!online && (
        <p className="banner banner--offline">
          <strong>{t('offline.title')}</strong> {t('offline.body')}
        </p>
      )}
    </div>
  );
}

/** Persistent guest-mode note for students waiting for a parent's approval. */
export function GuestBanner() {
  const { t } = useI18n();
  const { isGuest } = useSession();
  if (!isGuest) return null;
  return (
    <div className="shell">
      <p className="banner banner--guest">
        <strong>{t('guest.title')}</strong> {t('guest.body')} <Link to="/consent">{t('guest.link')}</Link>
      </p>
    </div>
  );
}

/** One-off status message ("Logged out" etc). The live region is always present so it's announced. */
export function FlashBanner() {
  const { t } = useI18n();
  const { flash, clear } = useFlash();
  return (
    <div role="status" aria-live="polite" className="shell">
      {flash && (
        <p className="banner banner--flash">
          <span>{flash.text}</span>
          <button type="button" className="banner__close" onClick={clear} aria-label={t('common.dismiss')}>
            <X />
          </button>
        </p>
      )}
    </div>
  );
}
