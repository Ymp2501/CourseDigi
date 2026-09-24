// Safe wrappers for small preferences (language choice, mock debug flag): storage can throw in
// private mode or when disabled, and these must never break the app.
// The learner's own data does NOT go through here: see api/local-store.ts.
export function readStore(kind: 'local' | 'session', key: string): string | null {
  try {
    return (kind === 'local' ? localStorage : sessionStorage).getItem(key);
  } catch {
    return null;
  }
}
export function writeStore(kind: 'local' | 'session', key: string, value: string | null): void {
  try {
    const s = kind === 'local' ? localStorage : sessionStorage;
    if (value === null) s.removeItem(key);
    else s.setItem(key, value);
  } catch {
    /* storage unavailable — the app still works, it just won't remember */
  }
}
