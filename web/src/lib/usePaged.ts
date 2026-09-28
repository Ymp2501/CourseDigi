import { useCallback, useEffect, useRef, useState } from 'react';
import { useAsync } from './useAsync';

/**
 * A list loaded page by page ("Show more"). The first page reloads when `deps` change (keeping the old list on
 * screen meanwhile, like useAsync); `more()` appends the next page. After a "Show more", focus moves to the first
 * new item (`focusFirstNew` gets its index) so keyboard and screen-reader users continue where the new items start.
 */
export function usePaged<P extends { total: number }, T>(
  load: (offset: number) => Promise<P>,
  itemsOf: (p: P) => T[],
  deps: unknown[],
  focusFirstNew?: (index: number) => void,
) {
  const first = useAsync<P>(() => load(0), deps);
  const [extra, setExtra] = useState<T[]>([]);
  const [moreState, setMoreState] = useState<{ status: 'idle' | 'loading' | 'error'; error?: unknown }>({ status: 'idle' });
  const pending = useRef<number | null>(null);
  const key = JSON.stringify(deps);

  useEffect(() => {
    setExtra([]);
    setMoreState({ status: 'idle' });
  }, [key]);

  const items = first.data ? [...itemsOf(first.data), ...extra] : [];

  useEffect(() => {
    if (pending.current !== null && items.length > pending.current) {
      focusFirstNew?.(pending.current);
      pending.current = null;
    }
  });

  const more = useCallback(() => {
    const offset = items.length;
    setMoreState({ status: 'loading' });
    load(offset).then(
      (p) => {
        pending.current = offset;
        setExtra((e) => [...e, ...itemsOf(p)]);
        setMoreState({ status: 'idle' });
      },
      (error) => setMoreState({ status: 'error', error }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items.length, key]);

  return { first, items, total: first.data?.total ?? 0, more, moreState };
}
