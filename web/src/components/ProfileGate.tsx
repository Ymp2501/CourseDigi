import type { ReactNode } from 'react';
import { useSession } from '../store/session';
import { useI18n } from '../i18n';
import { StateView } from './StateView';
import { PillLink } from './PillButton';

/**
 * Renders children only when there is a profile on this device (adult) or in this tab (guest).
 * adultOnly: guests get a plain explainer instead (nothing is saved for under-18s) — never a dead end.
 */
export function ProfileGate({ children, adultOnly = false }: { children: ReactNode; adultOnly?: boolean }) {
  const { status } = useSession();
  const { t } = useI18n();
  if (status === 'none')
    return (
      <div className="shell narrow page">
        <StateView
          kind="empty"
          title={t('gate.title')}
          body={t('gate.body')}
          actions={<PillLink to="/start" arrow>{t('menu.getStarted')}</PillLink>}
        />
      </div>
    );
  if (adultOnly && status === 'guest')
    return (
      <div className="shell narrow page">
        <StateView
          kind="empty"
          title={t('gate.guest.title')}
          body={t('gate.guest.body')}
          showHome={false}
          actions={<PillLink to="/roadmap" arrow>{t('menu.roadmap')}</PillLink>}
        />
      </div>
    );
  return <>{children}</>;
}
