// Minimal hash router: "#/path?query". Hash routing works on any static host with no
// server config, and keeps the whole app one small HTML file + chunks.
import { useSyncExternalStore, type AnchorHTMLAttributes } from 'react';
import { reducedMotion } from './useReveal';

export interface Location {
  path: string;
  query: URLSearchParams;
}

// One hashchange listener for the whole app. When the *path* changes (not just the query), the switch is wrapped in
// a View Transition (a short cross-fade) where the browser has one; App adds a CSS fade elsewhere. Neither happens
// under reduced motion.
const listeners = new Set<() => void>();
let hash = typeof location === 'undefined' ? '' : location.hash;
type VT = { ready?: Promise<void>; finished?: Promise<void> };
type VTDoc = Document & { startViewTransition?: (cb: () => Promise<void>) => VT | undefined };
export const hasViewTransitions = typeof document !== 'undefined' && !!(document as VTDoc).startViewTransition;

function onHash() {
  const next = window.location.hash;
  if (next === hash) return;
  const pathChanged = parseHash(next).path !== parseHash(hash).path;
  const commit = () => {
    hash = next;
    listeners.forEach((l) => l());
  };
  const d = document as VTDoc;
  if (pathChanged && d.startViewTransition && !reducedMotion() && document.visibilityState === 'visible') {
    // resolve after React has rendered the new screen (sync store update → microtask render)
    const vt = d.startViewTransition(() => {
      commit();
      return new Promise((r) => setTimeout(r, 30));
    });
    // A second page change during the fade skips this one; the browser then rejects these promises. Harmless.
    vt?.ready?.catch(() => undefined);
    vt?.finished?.catch(() => undefined);
  } else commit();
}
if (typeof window !== 'undefined') window.addEventListener('hashchange', onHash);

const subscribe = (cb: () => void) => {
  listeners.add(cb);
  return () => {
    listeners.delete(cb);
  };
};
const getHash = () => hash;

export function parseHash(hash: string): Location {
  const raw = hash.replace(/^#/, '') || '/';
  const [path, qs = ''] = raw.split('?');
  return { path: path || '/', query: new URLSearchParams(qs) };
}

export function useLocation(): Location {
  const hash = useSyncExternalStore(subscribe, getHash, getHash);
  return parseHash(hash);
}

export function navigate(to: string, opts: { replace?: boolean } = {}) {
  const hash = `#${to}`;
  if (window.location.hash === hash) return;
  if (opts.replace) {
    history.replaceState(null, '', hash);
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  } else {
    window.location.hash = to;
  }
}

/** Matches "/onboarding/:qid" against "/onboarding/city". Returns params or null. */
export function matchPath(pattern: string, path: string): Record<string, string> | null {
  const p = pattern.split('/');
  const a = path.split('/');
  if (p.length !== a.length) return null;
  const params: Record<string, string> = {};
  for (let i = 0; i < p.length; i++) {
    if (p[i].startsWith(':')) params[p[i].slice(1)] = decodeURIComponent(a[i]);
    else if (p[i] !== a[i]) return null;
  }
  return params;
}

type LinkProps = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, 'href'> & { to: string };
export function Link({ to, ...rest }: LinkProps) {
  return <a href={`#${to}`} {...rest} />;
}
