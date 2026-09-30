// Catches render crashes (and failed lazy-chunk loads on bad networks) around each route.
import { Component, type ReactNode } from 'react';
import { StateView } from './StateView';
import { Pill } from './PillButton';
import { useI18n } from '../i18n';
import { isChunkError, reloadForNewRelease } from '../lib/lazyRetry';

function Fallback() {
  const { t } = useI18n();
  return (
    <StateView
      kind="error"
      title={t('state.crash.title')}
      body={t('state.crash.body')}
      actions={<Pill onClick={() => location.reload()}>{t('common.reload')}</Pill>}
    />
  );
}

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(error: unknown) {
    console.error(error);
    // Old tab after a new release: fetch the current version instead of showing an error.
    if (isChunkError(error)) reloadForNewRelease();
  }
  render() {
    return this.state.failed ? <Fallback /> : this.props.children;
  }
}
