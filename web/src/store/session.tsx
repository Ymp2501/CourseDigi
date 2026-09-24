// The learner's profile as React state: a mirror of what api/local-store.ts keeps on this device.
// No sign-in: status is 'adult' (profile saved in this browser), 'guest' (under 18, this tab only)
// or 'none'. The year of birth typed during "Get started" is kept in memory until the learner
// agrees to the privacy notice (adult) or continues as a guest.
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import * as api from '../api';
import type { Answers, Profile } from '../api';

type Status = 'none' | 'adult' | 'guest';

interface SessionValue {
  status: Status;
  profile: Profile | null;
  isGuest: boolean;
  answers: Answers;
  selectedRoleId?: string;
  /** true when the browser refused to read saved data at start-up (storage blocked). */
  storageBlocked: boolean;
  /** Year of birth typed on the year screen, not saved anywhere until the next step. */
  pendingYear?: number;
  setPendingYear(y: number | undefined): void;
  /** Adult: save a new profile on this device. Throws ApiError('storage') if the browser won't. */
  createAccount(yearOfBirth: number): void;
  /** Under 18 (or storage blocked): a profile for this tab only. */
  startGuest(yearOfBirth: number): void;
  saveAnswers(a: Answers): Promise<void>;
  selectRole(roleId: string): Promise<void>;
  /** Deletes everything on this device and goes back to "no profile". */
  eraseAll(): void;
}

const SessionContext = createContext<SessionValue | null>(null);

function initial(): { status: Status; profile: Profile | null; storageBlocked: boolean } {
  const a = api.loadActive();
  if (a.kind === 'none') return { status: 'none', profile: null, storageBlocked: a.storageBlocked };
  return { status: a.kind, profile: a.data.profile, storageBlocked: false };
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState(initial);
  const [pendingYear, setPendingYear] = useState<number>();

  const createAccount = useCallback((yearOfBirth: number) => {
    const profile = api.createProfile(yearOfBirth);
    setPendingYear(undefined);
    setState({ status: 'adult', profile, storageBlocked: false });
  }, []);

  const startGuest = useCallback((yearOfBirth: number) => {
    const profile = api.startGuest(yearOfBirth);
    setPendingYear(undefined);
    setState((s) => ({ ...s, status: 'guest', profile }));
  }, []);

  const saveAnswers = useCallback(async (a: Answers) => {
    const profile = await api.saveAnswers(a);
    setState((s) => ({ ...s, profile }));
  }, []);

  const selectRole = useCallback(async (roleId: string) => {
    const profile = await api.selectRole(roleId);
    setState((s) => ({ ...s, profile }));
  }, []);

  const eraseAll = useCallback(() => {
    api.eraseAll();
    setPendingYear(undefined);
    setState((s) => ({ status: 'none', profile: null, storageBlocked: s.storageBlocked }));
  }, []);

  const value = useMemo<SessionValue>(
    () => ({
      status: state.status,
      profile: state.profile,
      isGuest: state.status === 'guest',
      answers: state.profile?.answers ?? {},
      selectedRoleId: state.profile?.selectedRoleId,
      storageBlocked: state.storageBlocked,
      pendingYear,
      setPendingYear,
      createAccount,
      startGuest,
      saveAnswers,
      selectRole,
      eraseAll,
    }),
    [state, pendingYear, createAccount, startGuest, saveAnswers, selectRole, eraseAll],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const v = useContext(SessionContext);
  if (!v) throw new Error('useSession outside SessionProvider');
  return v;
}
