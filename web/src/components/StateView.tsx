// One component for every loading / empty / error / offline state, so no screen is ever blank
// and every state offers a way forward.
import type { ReactNode } from 'react';
import { useI18n } from '../i18n';
import { ApiError } from '../api/types';
import { PageTitle } from './PageTitle';
import { Pill, PillLink } from './PillButton';
import { Spinner } from './Bits';
import { NightArt, type Motif } from './NightArt';

export type StateKind = 'loading' | 'empty' | 'error' | 'offline';

interface Props {
  kind: StateKind;
  title?: string;
  body?: ReactNode;
  onRetry?(): void;
  /** Extra buttons/links. */
  actions?: ReactNode;
  /** true when this is the whole screen (renders an h1 that receives focus). */
  page?: boolean;
  showHome?: boolean;
  /** Night-city picture above the heading (empty states: a moon over the skyline). */
  art?: Motif;
}

export function StateView({ kind, title, body, onRetry, actions, page = true, showHome = true, art = kind === 'empty' ? 'moon' : undefined }: Props) {
  const { t } = useI18n();
  const heading = title ?? t(`state.${kind}.title`);
  const text = body ?? t(`state.${kind}.body`);
  const H = page ? PageTitle : ({ children }: { children: ReactNode }) => <h2>{children}</h2>;
  return (
    <section className={`state state--${kind}`} role={kind === 'error' || kind === 'offline' ? 'alert' : kind === 'loading' ? 'status' : undefined} aria-busy={kind === 'loading' || undefined}>
      {kind === 'loading' && <Spinner />}
      {art && <NightArt motif={art} className="state__art" />}
      <H>{heading}</H>
      <p className="state__body">{text}</p>
      {kind !== 'loading' && (
        <div className="actions">
          {onRetry && (
            <Pill variant="dark" onClick={onRetry}>
              {t('common.retry')}
            </Pill>
          )}
          {actions}
          {kind !== 'empty' && (
            <Pill variant="outline" onClick={() => history.back()}>
              {t('common.goBack')}
            </Pill>
          )}
          {showHome && (
            <PillLink variant="light" to="/">
              {t('common.goHome')}
            </PillLink>
          )}
        </div>
      )}
    </section>
  );
}

/** Maps any thrown error to the right StateView kind + message. */
export function errorKind(e: unknown): StateKind {
  return e instanceof ApiError && (e.code === 'offline' || e.code === 'timeout') ? 'offline' : 'error';
}

export function errorMessageKey(e: unknown): string {
  return `errors.${e instanceof ApiError ? e.code : 'server'}`;
}

export function ErrorState({ error, onRetry, page = true, actions }: { error: unknown; onRetry?(): void; page?: boolean; actions?: ReactNode }) {
  const { t } = useI18n();
  const kind = errorKind(error);
  return <StateView kind={kind} body={t(errorMessageKey(error))} onRetry={onRetry} page={page} actions={actions} />;
}
