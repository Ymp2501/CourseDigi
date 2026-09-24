// Who is logged in, their profile, their answers, and the in-progress sign-up flow.
//
// Storage rules (privacy):
//  - session token: sessionStorage "cd.session" (see api/token.ts)
//  - guest-mode draft (answers of a minor waiting for parent approval): sessionStorage "cd.draft".
//    It is NOT sent to the server until the parent approves, then it is saved and removed.
//  - sign-up flow (contact, verification token, year of birth): memory only.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import * as api from '../api';
import type { Answers, Contact, Profile } from '../api';
import { readStore, writeStore } from '../lib/storage';

export interface SignupFlow {
  mode: 'signup' | 'login';
  contact?: Contact;
  resendAfter?: number;
  verificationToken?: string;
  yearOfBirth?: number;
}

interface GuestDraft {
  answers: Answers;
  roleId?: string;
}

type Status = 'loading' | 'anon' | 'authed' | 'error';

interface SessionValue {
  status: Status;
  error?: unknown;
  profile: Profile | null;
  isGuest: boolean;
  /** Answers to show/use: server answers, or the local draft in guest mode. */
  answers: Answers;
  selectedRoleId?: string;
  flow: SignupFlow;
  setFlow(f: SignupFlow): void;
  startSession(token: string): Promise<Profile>;
  endSession(): void;
  refreshProfile(): Promise<Profile | null>;
  setProfile(p: Profile): void;
  saveAnswers(a: Answers): Promise<void>;
  selectRole(roleId: string): Promise<void>;
  retryLoad(): void;
}

const DRAFT_KEY = 'cd.draft';
const readDraft = (): GuestDraft | null => {
  try {
    return JSON.parse(readStore('session', DRAFT_KEY) ?? 'null') as GuestDraft | null;
  } catch {
    return null;
  }
};
const writeDraft = (d: GuestDraft | null) => writeStore('session', DRAFT_KEY, d ? JSON.stringify(d) : null);

export const isGuestStatus = (p: Profile | null) =>
  !!p && p.consentStatus !== 'not_needed' && p.consentStatus !== 'approved';

const SessionContext = createContext<SessionValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>(api.getToken() ? 'loading' : 'anon');
  const [error, setError] = useState<unknown>();
  const [profile, setProfileState] = useState<Profile | null>(null);
  const [draft, setDraft] = useState<GuestDraft | null>(readDraft);
  const [flow, setFlow] = useState<SignupFlow>({ mode: 'signup' });
  const [loadAttempt, setLoadAttempt] = useState(0);

  const setProfile = useCallback((p: Profile) => {
    setProfileState(p);
    setStatus('authed');
  }, []);

  /** After a parent approves, move the on-device draft to the server. */
  const promoteDraft = useCallback(async (p: Profile): Promise<Profile> => {
    const d = readDraft();
    if (isGuestStatus(p) || !d) return p;
    let saved = p;
    if (Object.keys(d.answers).length) saved = await api.saveAnswers(d.answers);
    if (d.roleId) await api.selectRole(d.roleId);
    writeDraft(null);
    setDraft(null);
    return saved;
  }, []);

  const refreshProfile = useCallback(async () => {
    if (!api.getToken()) return null;
    const p = await promoteDraft(await api.getProfile());
    setProfile(p);
    return p;
  }, [promoteDraft, setProfile]);

  // Restore a session after a page reload.
  useEffect(() => {
    if (!api.getToken()) return;
    setStatus('loading');
    refreshProfile().catch((e: unknown) => {
      if (e instanceof api.ApiError && e.code === 'unauthorized') {
        api.setToken(null);
        setStatus('anon');
      } else {
        setError(e);
        setStatus('error');
      }
    });
  }, [loadAttempt, refreshProfile]);

  const startSession = useCallback(
    async (token: string) => {
      api.setToken(token);
      const p = await refreshProfile();
      return p!;
    },
    [refreshProfile],
  );

  const endSession = useCallback(() => {
    api.setToken(null);
    writeDraft(null);
    setDraft(null);
    setProfileState(null);
    setFlow({ mode: 'signup' });
    setStatus('anon');
  }, []);

  const isGuest = isGuestStatus(profile);

  const saveAnswers = useCallback(
    async (a: Answers) => {
      if (isGuest) {
        const d = { ...(readDraft() ?? {}), answers: a };
        writeDraft(d);
        setDraft(d);
      } else {
        setProfile(await api.saveAnswers(a));
      }
    },
    [isGuest, setProfile],
  );

  const selectRole = useCallback(
    async (roleId: string) => {
      if (isGuest) {
        const d = { answers: readDraft()?.answers ?? {}, roleId };
        writeDraft(d);
        setDraft(d);
      } else {
        await api.selectRole(roleId);
        setProfileState((p) => (p ? { ...p, selectedRoleId: roleId } : p));
      }
    },
    [isGuest],
  );

  const value = useMemo<SessionValue>(
    () => ({
      status,
      error,
      profile,
      isGuest,
      answers: (isGuest ? draft?.answers : profile?.answers) ?? {},
      selectedRoleId: isGuest ? draft?.roleId : profile?.selectedRoleId,
      flow,
      setFlow,
      startSession,
      endSession,
      refreshProfile,
      setProfile,
      saveAnswers,
      selectRole,
      retryLoad: () => setLoadAttempt((n) => n + 1),
    }),
    [status, error, profile, isGuest, draft, flow, startSession, endSession, refreshProfile, setProfile, saveAnswers, selectRole],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const v = useContext(SessionContext);
  if (!v) throw new Error('useSession outside SessionProvider');
  return v;
}
