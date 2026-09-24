// One visible status message ("Account deleted", "Logged out"…) that survives exactly one
// navigation, so it can be set right before navigate(). Announced via role="status".
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';

interface Flash {
  text: string;
  fresh: boolean;
}
interface FlashValue {
  flash: Flash | null;
  notify(text: string): void;
  clear(): void;
  onRouteChange(): void;
}

const FlashContext = createContext<FlashValue | null>(null);

export function FlashProvider({ children }: { children: ReactNode }) {
  const [flash, setFlash] = useState<Flash | null>(null);
  const notify = useCallback((text: string) => setFlash({ text, fresh: true }), []);
  const clear = useCallback(() => setFlash(null), []);
  const onRouteChange = useCallback(() => setFlash((f) => (f?.fresh ? { ...f, fresh: false } : null)), []);
  const value = useMemo(() => ({ flash, notify, clear, onRouteChange }), [flash, notify, clear, onRouteChange]);
  return <FlashContext.Provider value={value}>{children}</FlashContext.Provider>;
}

export function useFlash(): FlashValue {
  const v = useContext(FlashContext);
  if (!v) throw new Error('useFlash outside FlashProvider');
  return v;
}
