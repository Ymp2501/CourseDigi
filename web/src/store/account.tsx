// The optional online account, as React state (lib/cloud.ts does the talking to Supabase).
// Signed in: the learner's data on this phone is merged with their account's copy (lib/merge-doc.ts), and every
// later save on this phone is copied up a moment later. Signing out removes the data from this phone (it may be
// shared); it stays safe in the account. Nothing here runs, and the Supabase library is never loaded, unless
// accounts are switched on and this browser has signed in before (or the learner opens the account page).
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import * as api from '../api';
import type { LocalData } from '../api';
import { cloud, cloudEnabled, CloudError, type CloudErrorCode, type CloudUser } from '../lib/cloud';
import { mergeDocs } from '../lib/merge-doc';
import { useSession } from './session';

interface AccountValue {
  enabled: boolean;
  /** false until we know whether someone is signed in. */
  ready: boolean;
  user: CloudUser | null;
  syncing: boolean;
  lastSync?: string;
  research: boolean;
  syncError?: CloudErrorCode;
  sendCode(email: string): Promise<void>;
  /** Checks the code, signs in and merges data. `consent`: the learner (or, under 18, their parent) agreed. */
  verify(email: string, code: string, opts: { consent: boolean; research: boolean }): Promise<void>;
  setResearch(on: boolean): Promise<void>;
  signOut(): Promise<void>;
  deleteAccount(): Promise<void>;
  /** Loads the account backend (the account page calls this). */
  wake(): void;
}

const Ctx = createContext<AccountValue | null>(null);
const SEEN_KEYS = ['cd.auth', 'cd.fakecloud'];
const seenBefore = () => {
  try {
    return SEEN_KEYS.some((k) => localStorage.getItem(k));
  } catch {
    return false;
  }
};
const localDoc = (): LocalData | null => {
  const a = api.loadActive();
  return a.kind === 'adult' ? a.data : null;
};

export function AccountProvider({ children }: { children: ReactNode }) {
  const session = useSession();
  const [awake, setAwake] = useState(() => cloudEnabled && seenBefore());
  const [ready, setReady] = useState(() => !cloudEnabled || !seenBefore());
  const [user, setUser] = useState<CloudUser | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [lastSync, setLastSync] = useState<string>();
  const [research, setResearchState] = useState(false);
  const [syncError, setSyncError] = useState<CloudErrorCode>();
  const reload = session.reload;

  /** Pull the account's copy, merge with this phone's, save both. */
  const pullAndMerge = useCallback(async (extra: { research?: boolean; parent_consent?: boolean } = {}) => {
    const c = await cloud()!;
    setSyncing(true);
    try {
      const row = await c.load();
      const merged = mergeDocs(localDoc(), row?.data ?? null);
      if (merged) api.replaceAdultDoc(merged);
      await c.save({ data: merged, ...(extra.research !== undefined ? { research_opt_in: extra.research } : {}), ...(extra.parent_consent ? { parent_consent: true } : {}) });
      setResearchState(extra.research ?? row?.research_opt_in ?? false);
      setLastSync(new Date().toISOString());
      setSyncError(undefined);
      reload();
    } finally {
      setSyncing(false);
    }
  }, [reload]);

  // On start (if signed in before): restore the session and catch up with the account.
  useEffect(() => {
    if (!awake) return;
    let alive = true;
    (async () => {
      try {
        const u = await (await cloud()!).user();
        if (!alive) return;
        setUser(u);
        if (u) await pullAndMerge();
      } catch (e) {
        if (alive) setSyncError(e instanceof CloudError ? e.code : 'server');
      } finally {
        if (alive) setReady(true);
      }
    })();
    return () => {
      alive = false;
    };
  }, [awake, pullAndMerge]);

  // Every save on this phone is copied up shortly after (several quick saves → one upload).
  const timer = useRef<number>();
  useEffect(() => {
    if (!user) return;
    const off = api.onAdultSaved((d) => {
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(async () => {
        setSyncing(true);
        try {
          await (await cloud()!).save({ data: d });
          setLastSync(new Date().toISOString());
          setSyncError(undefined);
        } catch (e) {
          setSyncError(e instanceof CloudError ? e.code : 'server');
        } finally {
          setSyncing(false);
        }
      }, 1500);
    });
    return () => {
      off();
      window.clearTimeout(timer.current);
    };
  }, [user]);

  const wake = useCallback(() => {
    if (!cloudEnabled) return;
    setAwake(true);
  }, []);

  const sendCode = useCallback(async (email: string) => (await cloud()!).sendCode(email), []);

  const verify = useCallback(async (email: string, code: string, opts: { consent: boolean; research: boolean }) => {
    const c = await cloud()!;
    const u = await c.verify(email, code);
    setUser(u);
    await pullAndMerge({ research: opts.research, parent_consent: opts.consent });
  }, [pullAndMerge]);

  const setResearch = useCallback(async (on: boolean) => {
    await (await cloud()!).save({ research_opt_in: on });
    setResearchState(on);
  }, []);

  const signOut = useCallback(async () => {
    const c = await cloud()!;
    window.clearTimeout(timer.current);
    const d = localDoc();
    if (d) await c.save({ data: d }); // last copy up before leaving this phone
    await c.signOut();
    setUser(null);
    session.eraseAll(); // shared phones: nothing of theirs stays behind
  }, [session]);

  const deleteAccount = useCallback(async () => {
    await (await cloud()!).deleteAccount();
    setUser(null);
    setResearchState(false);
  }, []);

  const value = useMemo<AccountValue>(
    () => ({ enabled: cloudEnabled, ready, user, syncing, lastSync, research, syncError, sendCode, verify, setResearch, signOut, deleteAccount, wake }),
    [ready, user, syncing, lastSync, research, syncError, sendCode, verify, setResearch, signOut, deleteAccount, wake],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAccount(): AccountValue {
  const v = useContext(Ctx);
  if (!v) throw new Error('useAccount outside AccountProvider');
  return v;
}
