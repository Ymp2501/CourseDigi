// Optional online accounts: sign in with an email and a 6-digit code (no passwords), and keep the learner's data
// (plans, progress, streak) in their own row of the `profiles` table, so it survives a new phone or a cleared browser.
// Backed by Supabase (supabase/schema.sql; setup: docs/ACCOUNTS_SETUP.md). Switched off — no "Sign in" anywhere —
// unless VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY are set at build time. The Supabase library is loaded only
// when an account screen or a signed-in session needs it.
// Dev only: VITE_SUPABASE_URL=fake uses an in-browser stand-in (any email, code 123456) for testing the screens.
import type { LocalData } from '../api/types';

export interface CloudRow {
  data: LocalData | null;
  research_opt_in: boolean;
  parent_consent: boolean;
  updated_at?: string;
}
export interface CloudUser {
  id: string;
  email: string;
}
export interface Cloud {
  /** The signed-in user, if any (restores a session saved by an earlier visit). */
  user(): Promise<CloudUser | null>;
  /** Emails a 6-digit code (creates the account the first time). */
  sendCode(email: string): Promise<void>;
  /** Checks the code; signs in. Throws CloudError('bad_code') if wrong or expired. */
  verify(email: string, code: string): Promise<CloudUser>;
  load(): Promise<CloudRow | null>;
  save(row: Partial<CloudRow> & { data?: LocalData | null }): Promise<void>;
  signOut(): Promise<void>;
  /** Deletes the account and everything stored with it. */
  deleteAccount(): Promise<void>;
}

export type CloudErrorCode = 'bad_email' | 'bad_code' | 'too_many' | 'offline' | 'server';
export class CloudError extends Error {
  constructor(public code: CloudErrorCode) {
    super(code);
  }
}

const URL_ = import.meta.env.VITE_SUPABASE_URL as string | undefined;
const KEY = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined;
const FAKE = import.meta.env.DEV && URL_ === 'fake';
/** Are online accounts switched on for this build? */
export const cloudEnabled = FAKE || (!!URL_ && !!KEY);

export const isEmail = (s: string) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(s.trim());

function classify(e: unknown): CloudError {
  if (e instanceof CloudError) return e;
  const err = e as { status?: number; code?: string; message?: string };
  const msg = `${err?.code ?? ''} ${err?.message ?? ''}`.toLowerCase();
  if (typeof navigator !== 'undefined' && !navigator.onLine) return new CloudError('offline');
  if (err?.status === 429 || msg.includes('rate') || msg.includes('too many')) return new CloudError('too_many');
  if (msg.includes('expired') || msg.includes('invalid') || msg.includes('otp') || msg.includes('token')) return new CloudError('bad_code');
  if (msg.includes('email')) return new CloudError('bad_email');
  return new CloudError('server');
}

// ---- Supabase ----
type Sb = import('@supabase/supabase-js').SupabaseClient;
let sbClient: Promise<Sb> | null = null;
/** The one Supabase client (also used by lib/orgs.ts). Only for real Supabase builds (not the dev stand-in). */
export function supabase(): Promise<Sb> {
  sbClient ??= import('@supabase/supabase-js')
    .then(({ createClient }) => createClient(URL_!, KEY!, { auth: { persistSession: true, storageKey: 'cd.auth', detectSessionInUrl: false } }))
    .catch((e) => {
      sbClient = null;
      throw e;
    });
  return sbClient;
}
/** The dev stand-in is on (VITE_SUPABASE_URL=fake, dev server only). */
export const fakeCloudOn = FAKE;

async function supabaseCloud(): Promise<Cloud> {
  const sb = await supabase();
  const me = async () => {
    const { data } = await sb.auth.getSession();
    const u = data.session?.user;
    return u ? { id: u.id, email: u.email ?? '' } : null;
  };
  const wrap = async <T,>(p: () => Promise<T>) => {
    try {
      return await p();
    } catch (e) {
      throw classify(e);
    }
  };
  return {
    user: () => wrap(me),
    sendCode: (email) =>
      wrap(async () => {
        const { error } = await sb.auth.signInWithOtp({ email: email.trim(), options: { shouldCreateUser: true } });
        if (error) throw error;
      }),
    verify: (email, code) =>
      wrap(async () => {
        const { data, error } = await sb.auth.verifyOtp({ email: email.trim(), token: code.trim(), type: 'email' });
        if (error || !data.user) throw error ?? new CloudError('bad_code');
        return { id: data.user.id, email: data.user.email ?? email.trim() };
      }),
    load: () =>
      wrap(async () => {
        const u = await me();
        if (!u) return null;
        const { data, error } = await sb.from('profiles').select('data, research_opt_in, parent_consent, updated_at').eq('user_id', u.id).maybeSingle();
        if (error) throw error;
        return (data as CloudRow | null) ?? null;
      }),
    save: (row) =>
      wrap(async () => {
        const u = await me();
        if (!u) return;
        const now = new Date().toISOString();
        const patch: Record<string, unknown> = { user_id: u.id, updated_at: now };
        if ('data' in row) patch.data = row.data;
        if ('research_opt_in' in row) Object.assign(patch, { research_opt_in: row.research_opt_in, research_opt_in_at: row.research_opt_in ? now : null });
        if ('parent_consent' in row) Object.assign(patch, { parent_consent: row.parent_consent, parent_consent_at: row.parent_consent ? now : null });
        const { error } = await sb.from('profiles').upsert(patch, { onConflict: 'user_id' });
        if (error) throw error;
      }),
    signOut: () =>
      wrap(async () => {
        await sb.auth.signOut();
      }),
    deleteAccount: () =>
      wrap(async () => {
        const { error } = await sb.rpc('delete_me');
        if (error) throw error;
        await sb.auth.signOut();
      }),
  };
}

// ---- dev stand-in (VITE_SUPABASE_URL=fake): stored in this browser, code is always 123456 ----
function fakeCloud(): Cloud {
  const K = 'cd.fakecloud';
  const read = () => JSON.parse(localStorage.getItem(K) ?? '{"users":{},"session":null}') as { users: Record<string, CloudRow>; session: string | null; pending?: string };
  const write = (s: ReturnType<typeof read>) => localStorage.setItem(K, JSON.stringify(s));
  const pause = () => new Promise((r) => setTimeout(r, 400));
  return {
    user: async () => {
      const s = read();
      return s.session ? { id: s.session, email: s.session } : null;
    },
    sendCode: async (email) => {
      await pause();
      if (!isEmail(email)) throw new CloudError('bad_email');
      const s = read();
      s.pending = email.trim().toLowerCase();
      write(s);
    },
    verify: async (email, code) => {
      await pause();
      const s = read();
      if (code.trim() !== '123456' || s.pending !== email.trim().toLowerCase()) throw new CloudError('bad_code');
      s.session = s.pending;
      delete s.pending;
      s.users[s.session] ??= { data: null, research_opt_in: false, parent_consent: false };
      write(s);
      return { id: s.session, email: s.session };
    },
    load: async () => {
      const s = read();
      return s.session ? s.users[s.session] ?? null : null;
    },
    save: async (row) => {
      const s = read();
      if (!s.session) return;
      s.users[s.session] = { ...(s.users[s.session] ?? { data: null, research_opt_in: false, parent_consent: false }), ...row, updated_at: new Date().toISOString() };
      write(s);
    },
    signOut: async () => {
      const s = read();
      s.session = null;
      write(s);
    },
    deleteAccount: async () => {
      const s = read();
      if (s.session) delete s.users[s.session];
      s.session = null;
      write(s);
    },
  };
}

let client: Promise<Cloud> | null = null;
/** The account backend (null when accounts are switched off). Loaded once, on first use. */
export function cloud(): Promise<Cloud> | null {
  if (!cloudEnabled) return null;
  client ??= FAKE ? Promise.resolve(fakeCloud()) : supabaseCloud().catch((e) => {
    client = null;
    throw e;
  });
  return client;
}
