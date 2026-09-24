import type { ReactNode } from 'react';
import { useSession } from '../store/session';
import { useI18n } from '../i18n';
import { ErrorState, StateView } from './StateView';
import { PillLink } from './PillButton';

/** Renders children only for a logged-in user; otherwise a clear state with a way forward. */
export function AuthGate({ children }: { children: ReactNode }) {
  const { status, error, retryLoad } = useSession();
  const { t } = useI18n();
  if (status === 'loading') return <StateView kind="loading" />;
  if (status === 'error') return <ErrorState error={error} onRetry={retryLoad} />;
  if (status === 'anon')
    return (
      <StateView
        kind="empty"
        title={t('auth.required.title')}
        body={t('auth.required.body')}
        showHome={false}
        actions={
          <>
            <PillLink to="/login" arrow>{t('menu.login')}</PillLink>
            <PillLink to="/start" variant="light">{t('menu.getStarted')}</PillLink>
          </>
        }
      />
    );
  return <>{children}</>;
}
