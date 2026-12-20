// The optional online copy of the learner's data, as React state. Three ways to have one:
//  1. Email account (lib/cloud.ts): sign in with email + 6-digit code.
//  2. Raasta card (lib/orgs.ts): a card code + 4-digit PIN, for people without a phone or email; can belong to an
//     organisation (NGO, skill centre...), which then sees the learner's plans and progress.
//  3. Helping (organisation staff, signed in with email): staff open one of their learners on this device to fill in
//     questions or update progress with them. The staff member's own data on this device is put aside first and
//     put back when they finish; while helping, every save goes to the learner's card, never to the staff account.
// Signed in: this device's data is merged with the online copy, and every later save is copied up a moment later.
// Signing out removes the data from this device (it may be shared); it stays safe online. Nothing here runs, and
// the Supabase library is never loaded, unless accounts are switched on and this browser has signed in before (or
// the learner opens an account page).
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import * as api from '../api';
import type { LocalData } from '../api';
import { cloud, cloudEnabled, CloudError, type CloudErrorCode, type CloudUser } from '../lib/cloud';
import { orgs, OrgError, type CardLearner, type CardSession, type NewCard } from '../lib/orgs';
import { mergeDocs } from '../lib/merge-doc';
import { useSession } from './session';

interface AccountValue {
  enabled: boolean;
  /** false until we know whether someone is signed in. */
  ready: boolean;
  user: CloudUser | null;
  /** Signed in with a Raasta card (or staff helping this learner). */
  card: CardLearner | null;
  /** Staff are helping `card` on this device. */
  helping: boolean;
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
  /** Makes a Raasta card holding this device's profile (optionally joining an organisation) and signs in with it. */
  cardRegister(c: Omit<NewCard, 'data'>): Promise<CardSession>;
  /** Signs in with a card. keepLocal: add this device's profile to the card (else it is removed first). */
  cardSignIn(code: string, pin: string, opts: { keepLocal: boolean }): Promise<void>;
  cardJoinOrg(orgId: string): Promise<void>;
  cardLeaveOrg(): Promise<void>;
  /** Signs out of the card (or ends helping) and removes the learner's data from this device. */
  cardSignOut(): Promise<void>;
  cardDelete(): Promise<void>;
  /** Staff: work on this learner on this device (from orgs().addLearner / openLearner). */
  startHelping(s: CardSession): Promise<void>;
  /** Wakes the account backend (account pages call this). */
  wake(): void;
}

const Ctx = createContext<AccountValue | null>(null);
const CARD_KEY = 'cd.card';
const SEEN_KEYS = ['cd.auth', 'cd.fakecloud', CARD_KEY];
const seenBefore = () => {
  try {
    return SEEN_KEYS.some((k) => localStorage.getItem(k));
  } catch {
    return false;
  }
};
/** What this device remembers about the card: its session token; when helping, the staff member's own data put aside. */
interface CardMeta {
  token: string;
  helping?: boolean;
  stash?: LocalData | null;
}
const readMeta = (): CardMeta | null => {
  try {
    return JSON.parse(localStorage.getItem(CARD_KEY) ?? 'null') as CardMeta | null;
  } catch {
    return null;
  }
};
const writeMeta = (m: CardMeta | null) => {
  try {
    if (m) localStorage.setItem(CARD_KEY, JSON.stringify(m));
    else localStorage.removeItem(CARD_KEY);
  } catch {
    /* the card then lasts only until the page is closed */
  }
};
const localDoc = (): LocalData | null => {
  const a = api.loadActive();
  return a.kind === 'adult' ? a.data : null;
};
const asCloudError = (e: unknown): CloudErrorCode => (e instanceof CloudError ? e.code : e instanceof OrgError && (e.code === 'offline' || e.code === 'too_many') ? e.code : 'server');

export function AccountProvider({ children }: { children: ReactNode }) {
  const session = useSession();
  const [awake, setAwake] = useState(() => cloudEnabled && seenBefore());
  const [ready, setReady] = useState(() => !cloudEnabled || !seenBefore());
  const [user, setUser] = useState<CloudUser | null>(null);
  const [card, setCard] = useState<CardLearner | null>(null);
  const [helping, setHelping] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [lastSync, setLastSync] = useState<string>();
  const [research, setResearchState] = useState(false);
  const [syncError, setSyncError] = useState<CloudErrorCode>();
  const reload = session.reload;
  const eraseLocal = session.eraseAll;

  const timer = useRef<number>();
  const synced = useCallback(() => {
    setLastSync(new Date().toISOString());
    setSyncError(undefined);
  }, []);

  /** Email account: pull the account's copy, merge with this device's, save both. */
  const pullAndMerge = useCallback(async (extra: { research?: boolean; parent_consent?: boolean } = {}) => {
    const c = await cloud()!;
    setSyncing(true);
    try {
      const row = await c.load();
      const merged = mergeDocs(localDoc(), row?.data ?? null);
      if (merged) api.replaceAdultDoc(merged);
      await c.save({ data: merged, ...(extra.research !== undefined ? { research_opt_in: extra.research } : {}), ...(extra.parent_consent ? { parent_consent: true } : {}) });
      setResearchState(extra.research ?? row?.research_opt_in ?? false);
      synced();
      reload();
    } finally {
      setSyncing(false);
    }
  }, [reload, synced]);

  /** Card: merge this device's profile with the card's copy, save both. */
  const pullCard = useCallback(async (token: string, remote: LocalData | null) => {
    setSyncing(true);
    try {
      const merged = mergeDocs(localDoc(), remote);
      if (merged) {
        api.replaceAdultDoc(merged);
        await orgs()!.save(token, merged);
      }
      synced();
      reload();
    } finally {
      setSyncing(false);
    }
  }, [reload, synced]);

  /** Ends a card or helping session on this device; when helping, puts the staff member's own data back. */
  const dropCard = useCallback((meta: CardMeta | null) => {
    window.clearTimeout(timer.current); // a learner's unsent save must never go to anyone else
    writeMeta(null);
    setCard(null);
    setHelping(false);
    if (meta?.helping) {
      eraseLocal();
      if (meta.stash) api.replaceAdultDoc(meta.stash);
      reload();
    } else {
      eraseLocal();
    }
  }, [eraseLocal, reload]);

  // On start (if signed in before): restore the card / helping session and the email account, catch up.
  useEffect(() => {
    if (!awake) return;
    let alive = true;
    (async () => {
      const meta = readMeta();
      let cardOn = false;
      try {
        if (meta && orgs()) {
          try {
            const l = await orgs()!.me(meta.token);
            if (!alive) return;
            setCard(l);
            setHelping(!!meta.helping);
            cardOn = true;
            if (!meta.helping) await pullCard(meta.token, l.data);
          } catch (e) {
            if (e instanceof OrgError && e.code === 'bad_session') dropCard(meta); // expired, PIN reset, or left the organisation
            else throw e;
          }
        }
        if (SEEN_KEYS.slice(0, 2).some((k) => localStorage.getItem(k))) {
          const u = await (await cloud()!).user();
          if (!alive) return;
          setUser(u);
          if (u && !cardOn) await pullAndMerge();
        }
      } catch (e) {
        if (alive) setSyncError(asCloudError(e));
      } finally {
        if (alive) setReady(true);
      }
    })();
    return () => {
      alive = false;
    };
  }, [awake, pullAndMerge, pullCard, dropCard]);

  // Every save on this device is copied up shortly after (several quick saves → one upload): to the card when one
  // is signed in (or being helped), else to the email account.
  useEffect(() => {
    if (!user && !card) return;
    const off = api.onAdultSaved((d) => {
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(async () => {
        setSyncing(true);
        try {
          // Decided now, not when the save happened: a card or helping session started since then takes over.
          const meta = readMeta();
          if (meta) await orgs()!.save(meta.token, d);
          else if (user) await (await cloud()!).save({ data: d });
          synced();
        } catch (e) {
          setSyncError(asCloudError(e));
        } finally {
          setSyncing(false);
        }
      }, 1500);
    });
    return () => {
      off();
      window.clearTimeout(timer.current);
    };
  }, [user, card, synced]);

  const wake = useCallback(() => {
    if (!cloudEnabled) return;
    setAwake(true);
  }, []);

  // ---- email account ----
  const sendCode = useCallback(async (email: string) => (await cloud()!).sendCode(email), []);

  const verify = useCallback(async (email: string, code: string, opts: { consent: boolean; research: boolean }) => {
    const c = await cloud()!;
    const u = await c.verify(email, code);
    setUser(u);
    if (!readMeta()) await pullAndMerge({ research: opts.research, parent_consent: opts.consent });
  }, [pullAndMerge]);

  const setResearch = useCallback(async (on: boolean) => {
    await (await cloud()!).save({ research_opt_in: on });
    setResearchState(on);
  }, []);

  const signOut = useCallback(async () => {
    const c = await cloud()!;
    window.clearTimeout(timer.current);
    const meta = readMeta();
    if (meta?.helping) {
      await orgs()!.logout(meta.token).catch(() => undefined);
      dropCard(meta);
    }
    const d = localDoc();
    if (d && !meta) await c.save({ data: d }); // last copy up before leaving this device
    await c.signOut();
    setUser(null);
    if (!meta || meta.helping) eraseLocal(); // shared devices: nothing of theirs stays behind
  }, [eraseLocal, dropCard]);

  const deleteAccount = useCallback(async () => {
    await (await cloud()!).deleteAccount();
    setUser(null);
    setResearchState(false);
  }, []);

  // ---- Raasta card ----
  const cardRegister = useCallback(async (c: Omit<NewCard, 'data'>) => {
    const s = await orgs()!.register({ ...c, data: localDoc() });
    writeMeta({ token: s.token });
    setCard(s);
    setHelping(false);
    synced();
    return s;
  }, [synced]);

  const cardSignIn = useCallback(async (code: string, pin: string, opts: { keepLocal: boolean }) => {
    const s = await orgs()!.login(code, pin);
    if (!opts.keepLocal) eraseLocal();
    writeMeta({ token: s.token });
    setCard(s);
    setHelping(false);
    await pullCard(s.token, s.data);
  }, [eraseLocal, pullCard]);

  const cardJoinOrg = useCallback(async (orgId: string) => {
    const meta = readMeta();
    if (!meta) throw new OrgError('bad_session');
    setCard(await orgs()!.joinOrg(meta.token, orgId));
  }, []);

  const cardLeaveOrg = useCallback(async () => {
    const meta = readMeta();
    if (!meta) throw new OrgError('bad_session');
    setCard(await orgs()!.leaveOrg(meta.token));
  }, []);

  const cardSignOut = useCallback(async () => {
    window.clearTimeout(timer.current);
    const meta = readMeta();
    if (meta) {
      const d = localDoc();
      if (d) await orgs()!.save(meta.token, d).catch(() => undefined); // last copy up
      await orgs()!.logout(meta.token).catch(() => undefined);
    }
    dropCard(meta);
  }, [dropCard]);

  const cardDelete = useCallback(async () => {
    const meta = readMeta();
    if (!meta) return;
    await orgs()!.deleteCard(meta.token);
    dropCard(meta);
  }, [dropCard]);

  const startHelping = useCallback(async (s: CardSession) => {
    const old = readMeta();
    if (old?.helping) {
      await orgs()!.logout(old.token).catch(() => undefined);
      dropCard(old); // finish the learner before: their data leaves this device, the staff member's comes back
    }
    writeMeta({ token: s.token, helping: true, stash: localDoc() });
    eraseLocal();
    if (s.data) api.replaceAdultDoc(s.data);
    else api.createProfile(s.birthYear);
    setCard(s);
    setHelping(true);
    reload();
  }, [dropCard, eraseLocal, reload]);

  const value = useMemo<AccountValue>(
    () => ({
      enabled: cloudEnabled, ready, user, card, helping, syncing, lastSync, research, syncError,
      sendCode, verify, setResearch, signOut, deleteAccount,
      cardRegister, cardSignIn, cardJoinOrg, cardLeaveOrg, cardSignOut, cardDelete, startHelping, wake,
    }),
    [ready, user, card, helping, syncing, lastSync, research, syncError, sendCode, verify, setResearch, signOut, deleteAccount,
      cardRegister, cardSignIn, cardJoinOrg, cardLeaveOrg, cardSignOut, cardDelete, startHelping, wake],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAccount(): AccountValue {
  const v = useContext(Ctx);
  if (!v) throw new Error('useAccount outside AccountProvider');
  return v;
}
