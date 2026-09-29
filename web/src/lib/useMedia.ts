import { useCallback, useMemo, useSyncExternalStore } from 'react';

/** true while the media query matches (re-renders when it changes, e.g. on rotation). */
export function useMedia(query: string): boolean {
  const mq = useMemo(() => (typeof matchMedia === 'function' ? matchMedia(query) : null), [query]);
  const subscribe = useCallback((cb: () => void) => {
    mq?.addEventListener?.('change', cb);
    return () => mq?.removeEventListener?.('change', cb);
  }, [mq]);
  return useSyncExternalStore(subscribe, () => !!mq?.matches, () => false);
}
