import { useCallback, useEffect, useState } from 'react';

export interface AsyncState<T> {
  status: 'loading' | 'success' | 'error';
  data?: T;
  error?: unknown;
  retry(): void;
  setData(d: T): void;
}

/**
 * Runs an async function when deps change. Keeps the previous data while reloading, so a
 * screen can show an inline "updating…" instead of flashing back to a full loading state.
 */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): AsyncState<T> {
  const [state, setState] = useState<{ status: AsyncState<T>['status']; data?: T; error?: unknown }>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setState((s) => ({ status: 'loading', data: s.data }));
    fn().then(
      (data) => alive && setState({ status: 'success', data }),
      (error) => alive && setState((s) => ({ status: 'error', error, data: s.data })),
    );
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, attempt]);

  return {
    ...state,
    retry: useCallback(() => setAttempt((n) => n + 1), []),
    setData: useCallback((data: T) => setState({ status: 'success', data }), []),
  };
}
