// The learner's profile as React state: a mirror of what api/local-store.ts keeps on this device.
// No sign-in: status is 'adult' (profile saved in this browser), 'guest' (the browser won't save, this tab only)
// or 'none'. The year of birth typed during "Get started" is kept in memory until the learner
// agrees to the privacy notice (under 18: with a parent or guardian), or continues as a guest.
// A profile holds several plans (job / learn a skill). `answers` and `selectedRoleId` are those of
// "my job plan" (the job plan used last), so the job screens work as before.
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react';
import * as api from '../api';
import type { Answers, JobPlan, NewPlan, Plan, Profile, SkillAnswers } from '../api';

type Status = 'none' | 'adult' | 'guest';

interface SessionValue {
  status: Status;
  profile: Profile | null;
  isGuest: boolean;
  plans: Plan[];
  /** "My job plan" (the job plan used last), if there is one. */
  jobPlan?: JobPlan;
  /** Answers of jobPlan ({} when there is none). */
  answers: Answers;
  selectedRoleId?: string;
  /** Where to go once the profile exists (e.g. back to the skill that was picked before "Get started"). */
  intent?: string;
  setIntent(to: string | undefined): void;
  /** true when the browser refused to read saved data at start-up (storage blocked). */
  storageBlocked: boolean;
  /** Year of birth typed on the year screen, not saved anywhere until the next step. */
  pendingYear?: number;
  setPendingYear(y: number | undefined): void;
  /** Save a new profile (any age, after the privacy notice) on this device. Throws ApiError('storage') if the browser won't. */
  createAccount(yearOfBirth: number): void;
  /** Storage blocked: a profile for this tab only. */
  startGuest(yearOfBirth: number): void;
  /** Saves a job plan's answers (planId, else my job plan; makes one if needed). Resolves to the plan's id. */
  saveAnswers(a: Answers, planId?: string): Promise<string>;
  selectRole(roleId: string, planId?: string): Promise<void>;
  createPlan(p: NewPlan): Promise<Plan>;
  saveSkillAnswers(planId: string, a: SkillAnswers): Promise<void>;
  renamePlan(planId: string, title: string): Promise<void>;
  deletePlan(planId: string): Promise<void>;
  /** Remembers the plan as the one opened last (best effort, never throws). */
  openPlan(planId: string): void;
  /** Deletes everything on this device and goes back to "no profile". */
  eraseAll(): void;
  /** Re-reads the profile from this device's storage (after an online account replaced it). */
  reload(): void;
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
  const [intent, setIntent] = useState<string>();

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

  const setProfile = useCallback((profile: Profile) => setState((s) => ({ ...s, profile })), []);

  const saveAnswers = useCallback(async (a: Answers, planId?: string) => {
    const r = await api.saveAnswers(a, planId);
    setProfile(r.profile);
    return r.planId;
  }, [setProfile]);

  const selectRole = useCallback(async (roleId: string, planId?: string) => setProfile(await api.selectRole(roleId, planId)), [setProfile]);

  const createPlan = useCallback(async (p: NewPlan) => {
    const r = await api.createPlan(p);
    setProfile(r.profile);
    return r.plan;
  }, [setProfile]);

  const saveSkillAnswers = useCallback(async (planId: string, a: SkillAnswers) => setProfile(await api.saveSkillAnswers(planId, a)), [setProfile]);
  const renamePlan = useCallback(async (planId: string, title: string) => setProfile(await api.renamePlan(planId, title)), [setProfile]);
  const deletePlan = useCallback(async (planId: string) => setProfile(await api.deletePlan(planId)), [setProfile]);
  const lastPlan = useRef(state.profile?.lastPlanId);
  lastPlan.current = state.profile?.lastPlanId;
  const openPlan = useCallback((planId: string) => {
    if (lastPlan.current === planId) return;
    try {
      setProfile(api.openPlanSync(planId));
    } catch {
      /* remembering the last plan is nice-to-have */
    }
  }, [setProfile]);

  const eraseAll = useCallback(() => {
    api.eraseAll();
    setPendingYear(undefined);
    setIntent(undefined);
    setState((s) => ({ status: 'none', profile: null, storageBlocked: s.storageBlocked }));
  }, []);

  const reload = useCallback(() => setState(initial()), []);

  const jobPlan = useMemo(() => api.currentJobPlan(state.profile), [state.profile]);
  const value = useMemo<SessionValue>(
    () => ({
      status: state.status,
      profile: state.profile,
      isGuest: state.status === 'guest',
      plans: state.profile?.plans ?? [],
      jobPlan,
      answers: jobPlan?.answers ?? {},
      selectedRoleId: jobPlan?.selectedRoleId,
      intent,
      setIntent,
      storageBlocked: state.storageBlocked,
      pendingYear,
      setPendingYear,
      createAccount,
      startGuest,
      saveAnswers,
      selectRole,
      createPlan,
      saveSkillAnswers,
      renamePlan,
      deletePlan,
      openPlan,
      eraseAll,
      reload,
    }),
    [state, jobPlan, pendingYear, intent, createAccount, startGuest, saveAnswers, selectRole, createPlan, saveSkillAnswers, renamePlan, deletePlan, openPlan, eraseAll, reload],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const v = useContext(SessionContext);
  if (!v) throw new Error('useSession outside SessionProvider');
  return v;
}
