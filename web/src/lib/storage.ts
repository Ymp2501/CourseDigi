// Safe wrappers: storage can throw in private mode or when disabled.
// Rule: localStorage ONLY holds the language choice. Everything else is sessionStorage
// (cleared when the tab closes) and never includes data the user did not just type in this tab.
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
