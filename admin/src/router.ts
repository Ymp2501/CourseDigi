// Tiny hash router ("#/path?query"), same idea as web/src/lib/router.tsx.
import { useSyncExternalStore } from 'react';

export interface Loc {
  path: string;
  query: URLSearchParams;
}

const subscribe = (cb: () => void) => {
  window.addEventListener('hashchange', cb);
  return () => window.removeEventListener('hashchange', cb);
};
const getHash = () => window.location.hash;

export function parseHash(hash: string): Loc {
  const raw = hash.replace(/^#/, '') || '/';
  const [path, qs = ''] = raw.split('?');
  return { path: path || '/', query: new URLSearchParams(qs) };
}

export function useLoc(): Loc {
  return parseHash(useSyncExternalStore(subscribe, getHash, getHash));
}

export function navigate(to: string, replace = false) {
  const hash = `#${to}`;
  if (window.location.hash === hash) return;
  if (replace) {
    history.replaceState(null, '', hash);
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  } else {
    window.location.hash = to;
  }
}

/** Replace some query params of the current route (null removes). */
export function setQuery(patch: Record<string, string | null>, replace = true) {
  const { path, query } = parseHash(window.location.hash);
  for (const [k, v] of Object.entries(patch)) {
    if (v === null || v === '') query.delete(k);
    else query.set(k, v);
  }
  const qs = query.toString();
  navigate(qs ? `${path}?${qs}` : path, replace);
}
