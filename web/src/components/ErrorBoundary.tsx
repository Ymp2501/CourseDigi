// Catches render crashes (and failed lazy-chunk loads on bad networks) around each route.
import { Component, type ReactNode } from 'react';
import { StateView } from './StateView';
import { Pill } from './PillButton';
import { useI18n } from '../i18n';
import { isChunkError, reloadForNewRelease } from '../lib/lazyRetry';

function Fallback({ error }: { error: unknown }) {
  const { t } = useI18n();
  const detail = error instanceof Error ? `${error.name}: ${error.message}` : String(error);
  return (
    <div className="shell narrow page">
      <StateView
        kind="error"
        title={t('state.crash.title')}
        body={t('state.crash.body')}
        actions={<Pill onClick={() => location.reload()}>{t('common.reload')}</Pill>}
      />
      {/* So a screenshot tells us what broke (no personal data: just the error text and page). */}
      <details className="crash-detail">
        <summary>{t('state.crash.details')}</summary>
        <code>{detail.slice(0, 400)} · {location.hash || '#/'} · {navigator.userAgent.replace(/^Mozilla\/5\.0 /, '').slice(0, 160)}</code>
      </details>
    </div>
  );
}

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean; error?: unknown }> {
  state: { failed: boolean; error?: unknown } = { failed: false };
  static getDerivedStateFromError(error: unknown) {
    return { failed: true, error };
  }
  componentDidCatch(error: unknown) {
    console.error(error);
    // Old tab after a new release: fetch the current version instead of showing an error.
    if (isChunkError(error)) reloadForNewRelease();
  }
  render() {
    return this.state.failed ? <Fallback error={this.state.error} /> : this.props.children;
  }
}
