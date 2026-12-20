import { useI18n } from '../i18n';
import { useOnline } from '../lib/useOnline';
import { useSession } from '../store/session';
import { useAccount } from '../store/account';
import { navigate } from '../lib/router';
import { prettyCode } from '../lib/orgs';
import { useFlash } from '../store/flash';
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

/** Persistent note for guests (the browser won't save): nothing is saved. */
export function GuestBanner() {
  const { t } = useI18n();
  const { isGuest } = useSession();
  if (!isGuest) return null;
  return (
    <div className="shell">
      <p className="banner banner--guest">
        <strong>{t('guest.title')}</strong> {t('guest.body')}
      </p>
    </div>
  );
}

/** Organisation staff helping a learner on this device: always visible, with the way back. */
export function HelpingBanner() {
  const { t } = useI18n();
  const acc = useAccount();
  if (!acc.helping || !acc.card) return null;
  const finish = async () => {
    await acc.cardSignOut();
    navigate('/org');
  };
  return (
    <div className="shell">
      <div className="banner banner--helping" role="region" aria-label={t('help.region')}>
        <span>
          <strong>{t('help.title', { name: acc.card.firstName })}</strong> {t('help.body', { code: prettyCode(acc.card.cardCode) })}
        </span>
        <button type="button" className="pill pill--dark banner__action" onClick={finish}>{t('help.finish')}</button>
      </div>
    </div>
  );
}

/** One-off status message ("Your data was deleted" etc). The live region is always present so it's announced. */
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
