// Organisations and Raasta cards: the website's side of supabase/orgs.sql (setup: docs/ORGANISATIONS_SETUP.md).
//  - Learners without a phone or email get a Raasta card: a 6-character code (shown as K7Q-3M9) + a 4-digit PIN.
//    They can pick an organisation by its name; it then sees their plans and progress (no confirm step).
//  - Organisation staff sign in with email (lib/cloud.ts) and see their learners, add learners, help them on this
//    device, reset PINs and invite more staff.
// Every call goes through a database function that checks who is asking; this file only forwards and translates
// errors. Like lib/cloud.ts, nothing loads unless accounts are switched on (VITE_SUPABASE_URL + key), and
// VITE_SUPABASE_URL=fake (dev server only) uses an in-browser stand-in so the screens can be tried without Supabase.
import type { LocalData } from '../api/types';
import { cloudEnabled, fakeCloudOn, supabase } from './cloud';

export type OrgKind = 'ngo' | 'skill_centre' | 'shg' | 'school' | 'csr' | 'govt' | 'other';
export const ORG_KINDS: OrgKind[] = ['ngo', 'skill_centre', 'shg', 'school', 'csr', 'govt', 'other'];
export type OrgStatus = 'pending' | 'approved' | 'suspended';
export type OrgRole = 'admin' | 'staff';

export interface OrgHit {
  id: string;
  name: string;
  kind: OrgKind;
  city: string;
}
export interface MyOrg extends OrgHit {
  status: OrgStatus;
  role: OrgRole;
  learnerCount: number;
}
/** A learner as their card (or a helping staff member) sees them. */
export interface CardLearner {
  id: string;
  cardCode: string;
  firstName: string;
  birthYear: number;
  orgId: string | null;
  orgName: string | null;
  orgCity: string | null;
  data: LocalData | null;
  updatedAt: string;
}
export interface CardSession extends CardLearner {
  token: string;
}
/** A row of the organisation's learner list. */
export interface OrgLearner {
  id: string;
  cardCode: string;
  firstName: string;
  birthYear: number;
  joinedAt: string | null;
  selfJoined: boolean;
  addedByEmail: string | null;
  data: LocalData | null;
  updatedAt: string;
}
export interface StaffRow {
  email: string;
  role: OrgRole;
  pending: boolean;
  isMe: boolean;
}
export interface NewOrg {
  name: string;
  kind: OrgKind;
  city: string;
  contactName: string;
  contactPhone?: string;
  regId?: string;
  about?: string;
}
export interface NewCard {
  firstName: string;
  birthYear: number;
  pin: string;
  orgId?: string | null;
  guardianConsent: boolean;
  data?: LocalData | null;
}

export type OrgErrorCode =
  | 'bad_card' | 'locked' | 'bad_pin' | 'bad_name' | 'bad_year' | 'need_guardian' | 'bad_org' | 'too_many' | 'bad_session'
  | 'not_member' | 'not_admin' | 'org_not_approved' | 'not_found' | 'bad_email' | 'last_admin' | 'forbidden'
  | 'not_signed_in' | 'offline' | 'server';
const CODES: OrgErrorCode[] = [
  'bad_card', 'locked', 'bad_pin', 'bad_name', 'bad_year', 'need_guardian', 'bad_org', 'too_many', 'bad_session',
  'not_member', 'not_admin', 'org_not_approved', 'not_found', 'bad_email', 'last_admin', 'forbidden', 'not_signed_in',
];
export class OrgError extends Error {
  constructor(public code: OrgErrorCode) {
    super(code);
  }
}

export interface OrgsApi {
  searchOrgs(q: string): Promise<OrgHit[]>;
  /** Make a card (optionally joining an organisation). */
  register(c: NewCard): Promise<CardSession>;
  login(code: string, pin: string): Promise<CardSession>;
  me(token: string): Promise<CardLearner>;
  save(token: string, data: LocalData | null): Promise<string>;
  logout(token: string): Promise<void>;
  joinOrg(token: string, orgId: string): Promise<CardLearner>;
  leaveOrg(token: string): Promise<CardLearner>;
  deleteCard(token: string): Promise<void>;
  // staff (signed in with email)
  registerOrg(o: NewOrg): Promise<string>;
  myOrgs(): Promise<MyOrg[]>;
  orgLearners(orgId: string): Promise<OrgLearner[]>;
  addLearner(orgId: string, firstName: string, birthYear: number, pin: string, guardianConsent: boolean): Promise<CardSession>;
  openLearner(learnerId: string): Promise<CardSession>;
  resetPin(learnerId: string, pin: string): Promise<void>;
  removeLearner(learnerId: string): Promise<void>;
  orgStaff(orgId: string): Promise<StaffRow[]>;
  inviteStaff(orgId: string, email: string, role: OrgRole): Promise<void>;
  removeStaff(orgId: string, email: string): Promise<void>;
}

// ---- shared helpers ----
const ALPHABET = '23456789ABCDEFGHJKMNPQRSTUVWXYZ';
/** "k7q3m9" / "K7Q-3M9" → "K7Q3M9". */
export const normCode = (s: string) => s.toUpperCase().replace(/[^A-Z0-9]/g, '');
/** "K7Q3M9" → "K7Q-3M9". */
export const prettyCode = (s: string) => {
  const c = normCode(s);
  return c.length === 6 ? `${c.slice(0, 3)}-${c.slice(3)}` : c;
};
export const isCardCode = (s: string) => new RegExp(`^[${ALPHABET}]{6}$`).test(normCode(s));
const WEAK = ['0000', '1111', '1234', '4321', '2222', '9999'];
/** Four digits, not one of the most-guessed PINs. */
export const pinOk = (p: string) => /^\d{4}$/.test(p) && !WEAK.includes(p);

function classify(e: unknown): OrgError {
  if (e instanceof OrgError) return e;
  const err = e as { status?: number; message?: string };
  const msg = String(err?.message ?? '');
  const m = /RAASTA:([a-z_]+)/.exec(msg);
  if (m && (CODES as string[]).includes(m[1])) return new OrgError(m[1] as OrgErrorCode);
  if (typeof navigator !== 'undefined' && !navigator.onLine) return new OrgError('offline');
  if (/fetch|network/i.test(msg)) return new OrgError('offline');
  if (err?.status === 429) return new OrgError('too_many');
  return new OrgError('server');
}

// ---- Supabase ----
type Row = Record<string, unknown>;
const toLearner = (j: Row): CardLearner => ({
  id: j.id as string,
  cardCode: j.cardCode as string,
  firstName: j.firstName as string,
  birthYear: j.birthYear as number,
  orgId: (j.orgId as string) ?? null,
  orgName: (j.orgName as string) ?? null,
  orgCity: (j.orgCity as string) ?? null,
  data: (j.data as LocalData) ?? null,
  updatedAt: j.updatedAt as string,
});
const toSession = (j: Row): CardSession => ({ ...toLearner(j), token: j.token as string });

function supabaseOrgs(): OrgsApi {
  const rpc = async <T,>(fn: string, args: Row = {}): Promise<T> => {
    try {
      const sb = await supabase();
      const { data, error } = await sb.rpc(fn, args);
      if (error) throw error;
      return data as T;
    } catch (e) {
      throw classify(e);
    }
  };
  return {
    searchOrgs: async (q) => ((await rpc<Row[]>('search_orgs', { q })) ?? []).map((r) => ({ id: r.id, name: r.name, kind: r.kind, city: r.city }) as OrgHit),
    register: async (c) =>
      toSession(await rpc<Row>('learner_register', {
        p_first_name: c.firstName.trim(), p_birth_year: c.birthYear, p_pin: c.pin, p_org: c.orgId ?? null,
        p_guardian_consent: c.guardianConsent, p_data: c.data ?? null,
      })),
    login: async (code, pin) => {
      const r = await rpc<Row>('learner_login', { p_code: normCode(code), p_pin: pin });
      if (r?.error) throw new OrgError(r.error === 'locked' ? 'locked' : 'bad_card');
      return toSession(r);
    },
    me: async (token) => toLearner(await rpc<Row>('learner_me', { p_token: token })),
    save: async (token, data) => rpc<string>('learner_save', { p_token: token, p_data: data }),
    logout: async (token) => void (await rpc('learner_logout', { p_token: token })),
    joinOrg: async (token, orgId) => toLearner(await rpc<Row>('learner_join_org', { p_token: token, p_org: orgId })),
    leaveOrg: async (token) => toLearner(await rpc<Row>('learner_leave_org', { p_token: token })),
    deleteCard: async (token) => void (await rpc('learner_delete', { p_token: token })),
    registerOrg: async (o) =>
      rpc<string>('register_org', {
        p_name: o.name.trim(), p_kind: o.kind, p_city: o.city.trim(), p_contact_name: o.contactName.trim(),
        p_contact_phone: o.contactPhone?.trim() || null, p_reg_id: o.regId?.trim() || null, p_about: o.about?.trim() || null,
      }),
    myOrgs: async () =>
      ((await rpc<Row[]>('my_orgs')) ?? []).map((r) => ({
        id: r.id, name: r.name, kind: r.kind, city: r.city, status: r.status, role: r.role, learnerCount: Number(r.learner_count ?? 0),
      }) as MyOrg),
    orgLearners: async (orgId) =>
      ((await rpc<Row[]>('org_learners', { p_org: orgId })) ?? []).map((r) => ({
        id: r.id as string, cardCode: r.card_code as string, firstName: r.first_name as string, birthYear: r.birth_year as number,
        joinedAt: (r.joined_at as string) ?? null, selfJoined: !!r.self_joined, addedByEmail: (r.added_by_email as string) ?? null,
        data: (r.data as LocalData) ?? null, updatedAt: r.updated_at as string,
      })),
    addLearner: async (orgId, firstName, birthYear, pin, guardianConsent) =>
      toSession(await rpc<Row>('staff_add_learner', { p_org: orgId, p_first_name: firstName.trim(), p_birth_year: birthYear, p_pin: pin, p_guardian_consent: guardianConsent })),
    openLearner: async (learnerId) => toSession(await rpc<Row>('staff_open_learner', { p_learner: learnerId })),
    resetPin: async (learnerId, pin) => void (await rpc('staff_reset_pin', { p_learner: learnerId, p_pin: pin })),
    removeLearner: async (learnerId) => void (await rpc('staff_remove_learner', { p_learner: learnerId })),
    orgStaff: async (orgId) =>
      ((await rpc<Row[]>('org_staff', { p_org: orgId })) ?? []).map((r) => ({ email: r.email, role: r.role, pending: !!r.pending, isMe: !!r.is_me }) as StaffRow),
    inviteStaff: async (orgId, email, role) => void (await rpc('invite_staff', { p_org: orgId, p_email: email, p_role: role })),
    removeStaff: async (orgId, email) => void (await rpc('remove_staff', { p_org: orgId, p_email: email })),
  };
}

// ---- dev stand-in (VITE_SUPABASE_URL=fake): a pretend server kept in this browser ----
// Two approved organisations exist from the start. A newly registered one is pending; to approve it while testing,
// run `localStorage.setItem('cd.fakeorgs.approveAll', '1')` in the browser console.
interface FakeLearner {
  id: string;
  code: string;
  pin: string;
  fails: number;
  lockedUntil?: number;
  firstName: string;
  birthYear: number;
  orgId: string | null;
  joinedAt: string | null;
  addedBy: string | null;
  data: LocalData | null;
  updatedAt: string;
}
interface FakeDb {
  orgs: Array<OrgHit & { status: OrgStatus }>;
  members: Array<{ orgId: string; email: string; role: OrgRole }>;
  invites: Array<{ orgId: string; email: string; role: OrgRole }>;
  learners: FakeLearner[];
  sessions: Array<{ token: string; learnerId: string; staff: string | null }>;
}
function fakeOrgs(): OrgsApi {
  const K = 'cd.fakeorgs';
  const id = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
  const read = (): FakeDb => {
    const raw = localStorage.getItem(K);
    const db: FakeDb = raw
      ? JSON.parse(raw)
      : {
          orgs: [
            { id: 'org-pragati', name: 'Pragati Foundation', kind: 'ngo', city: 'Jaipur', status: 'approved' },
            { id: 'org-disha', name: 'Disha Skill Centre', kind: 'skill_centre', city: 'Lucknow', status: 'approved' },
          ],
          members: [],
          invites: [],
          learners: [],
          sessions: [],
        };
    if (localStorage.getItem('cd.fakeorgs.approveAll')) for (const o of db.orgs) if (o.status === 'pending') o.status = 'approved';
    return db;
  };
  const write = (db: FakeDb) => localStorage.setItem(K, JSON.stringify(db));
  const pause = () => new Promise((r) => setTimeout(r, 250));
  const fail = (c: OrgErrorCode): never => {
    throw new OrgError(c);
  };
  const staffEmail = (): string => {
    const s = JSON.parse(localStorage.getItem('cd.fakecloud') ?? '{}') as { session?: string | null };
    return s.session ?? fail('not_signed_in');
  };
  const role = (db: FakeDb, orgId: string, anyStatus = false): OrgRole => {
    const me = staffEmail();
    const m = db.members.find((x) => x.orgId === orgId && x.email === me) ?? fail('not_member');
    const o = db.orgs.find((x) => x.id === orgId)!;
    if (!anyStatus && o.status !== 'approved') fail('org_not_approved');
    return m.role;
  };
  const asLearner = (db: FakeDb, l: FakeLearner): CardLearner => {
    const o = db.orgs.find((x) => x.id === l.orgId && x.status === 'approved');
    return { id: l.id, cardCode: l.code, firstName: l.firstName, birthYear: l.birthYear, orgId: o?.id ?? null, orgName: o?.name ?? null, orgCity: o?.city ?? null, data: l.data, updatedAt: l.updatedAt };
  };
  const session = (db: FakeDb, l: FakeLearner, staff: string | null): CardSession => {
    const token = id() + id();
    db.sessions.push({ token, learnerId: l.id, staff });
    return { ...asLearner(db, l), token };
  };
  const bySession = (db: FakeDb, token: string, ownOnly = false): FakeLearner => {
    const s = db.sessions.find((x) => x.token === token) ?? fail('bad_session');
    const l = db.learners.find((x) => x.id === s.learnerId) ?? fail('bad_session');
    if (s.staff && !db.members.some((m) => m.orgId === l.orgId && m.email === s.staff)) fail('bad_session');
    if (ownOnly && s.staff) fail('forbidden');
    return l;
  };
  const newCode = (db: FakeDb) => {
    let c = '';
    do c = Array.from({ length: 6 }, () => ALPHABET[Math.floor(Math.random() * ALPHABET.length)]).join('');
    while (db.learners.some((l) => l.code === c));
    return c;
  };
  const checkNew = (firstName: string, birthYear: number, pin: string, guardian: boolean) => {
    const y = new Date().getFullYear();
    if (!firstName.trim() || firstName.trim().length > 40) fail('bad_name');
    if (!(birthYear >= y - 100 && birthYear <= y - 14)) fail('bad_year');
    if (!pinOk(pin)) fail('bad_pin');
    if (y - birthYear < 18 && !guardian) fail('need_guardian');
  };
  const now = () => new Date().toISOString();
  return {
    searchOrgs: async (q) => {
      await pause();
      const t = q.trim().toLowerCase();
      if (t.length < 2) return [];
      return read().orgs.filter((o) => o.status === 'approved' && (o.name.toLowerCase().includes(t) || o.city.toLowerCase().includes(t)))
        .map(({ id: i, name, kind, city }) => ({ id: i, name, kind, city }));
    },
    register: async (c) => {
      await pause();
      const db = read();
      checkNew(c.firstName, c.birthYear, c.pin, c.guardianConsent);
      if (c.orgId && !db.orgs.some((o) => o.id === c.orgId && o.status === 'approved')) fail('bad_org');
      const l: FakeLearner = { id: id(), code: newCode(db), pin: c.pin, fails: 0, firstName: c.firstName.trim(), birthYear: c.birthYear, orgId: c.orgId ?? null, joinedAt: c.orgId ? now() : null, addedBy: null, data: c.data ?? null, updatedAt: now() };
      db.learners.push(l);
      const s = session(db, l, null);
      write(db);
      return s;
    },
    login: async (code, pin) => {
      await pause();
      const db = read();
      const l = db.learners.find((x) => x.code === normCode(code)) ?? fail('bad_card');
      if (l.lockedUntil && l.lockedUntil > Date.now()) fail('locked');
      if (l.pin !== pin) {
        l.fails += 1;
        const locked = l.fails >= 5;
        if (locked) Object.assign(l, { fails: 0, lockedUntil: Date.now() + 15 * 60_000 });
        write(db);
        fail(locked ? 'locked' : 'bad_card');
      }
      Object.assign(l, { fails: 0, lockedUntil: undefined });
      const s = session(db, l, null);
      write(db);
      return s;
    },
    me: async (token) => {
      const db = read();
      return asLearner(db, bySession(db, token));
    },
    save: async (token, data) => {
      const db = read();
      const l = bySession(db, token);
      Object.assign(l, { data, updatedAt: now() });
      write(db);
      return l.updatedAt;
    },
    logout: async (token) => {
      const db = read();
      db.sessions = db.sessions.filter((s) => s.token !== token);
      write(db);
    },
    joinOrg: async (token, orgId) => {
      await pause();
      const db = read();
      const l = bySession(db, token, true);
      if (!db.orgs.some((o) => o.id === orgId && o.status === 'approved')) fail('bad_org');
      if (l.orgId !== orgId) {
        db.sessions = db.sessions.filter((s) => !(s.learnerId === l.id && s.staff));
        Object.assign(l, { orgId, joinedAt: now() });
      }
      write(db);
      return asLearner(db, l);
    },
    leaveOrg: async (token) => {
      await pause();
      const db = read();
      const l = bySession(db, token, true);
      db.sessions = db.sessions.filter((s) => !(s.learnerId === l.id && s.staff));
      Object.assign(l, { orgId: null, joinedAt: null });
      write(db);
      return asLearner(db, l);
    },
    deleteCard: async (token) => {
      const db = read();
      const l = bySession(db, token, true);
      db.learners = db.learners.filter((x) => x.id !== l.id);
      db.sessions = db.sessions.filter((s) => s.learnerId !== l.id);
      write(db);
    },
    registerOrg: async (o) => {
      await pause();
      const db = read();
      const me = staffEmail();
      const org = { id: id(), name: o.name.trim(), kind: o.kind, city: o.city.trim(), status: 'pending' as OrgStatus };
      db.orgs.push(org);
      db.members.push({ orgId: org.id, email: me, role: 'admin' });
      write(db);
      return org.id;
    },
    myOrgs: async () => {
      await pause();
      const db = read();
      const me = staffEmail();
      for (const i of db.invites.filter((x) => x.email === me))
        if (!db.members.some((m) => m.orgId === i.orgId && m.email === me)) db.members.push({ orgId: i.orgId, email: me, role: i.role });
      db.invites = db.invites.filter((x) => x.email !== me);
      write(db);
      return db.members.filter((m) => m.email === me).map((m) => {
        const o = db.orgs.find((x) => x.id === m.orgId)!;
        return { id: o.id, name: o.name, kind: o.kind, city: o.city, status: o.status, role: m.role, learnerCount: db.learners.filter((l) => l.orgId === o.id).length };
      });
    },
    orgLearners: async (orgId) => {
      await pause();
      const db = read();
      role(db, orgId);
      return db.learners.filter((l) => l.orgId === orgId)
        .sort((a, b) => (b.joinedAt ?? '').localeCompare(a.joinedAt ?? ''))
        .map((l) => ({ id: l.id, cardCode: l.code, firstName: l.firstName, birthYear: l.birthYear, joinedAt: l.joinedAt, selfJoined: !l.addedBy, addedByEmail: l.addedBy, data: l.data, updatedAt: l.updatedAt }));
    },
    addLearner: async (orgId, firstName, birthYear, pin, guardian) => {
      await pause();
      const db = read();
      role(db, orgId);
      checkNew(firstName, birthYear, pin, guardian);
      const me = staffEmail();
      const l: FakeLearner = { id: id(), code: newCode(db), pin, fails: 0, firstName: firstName.trim(), birthYear, orgId, joinedAt: now(), addedBy: me, data: null, updatedAt: now() };
      db.learners.push(l);
      const s = session(db, l, me);
      write(db);
      return s;
    },
    openLearner: async (learnerId) => {
      await pause();
      const db = read();
      const l = db.learners.find((x) => x.id === learnerId && x.orgId) ?? fail('not_found');
      role(db, l.orgId!);
      const s = session(db, l, staffEmail());
      write(db);
      return s;
    },
    resetPin: async (learnerId, pin) => {
      await pause();
      const db = read();
      const l = db.learners.find((x) => x.id === learnerId && x.orgId) ?? fail('not_found');
      role(db, l.orgId!);
      if (!pinOk(pin)) fail('bad_pin');
      Object.assign(l, { pin, fails: 0, lockedUntil: undefined });
      db.sessions = db.sessions.filter((s) => !(s.learnerId === l.id && !s.staff));
      write(db);
    },
    removeLearner: async (learnerId) => {
      await pause();
      const db = read();
      const l = db.learners.find((x) => x.id === learnerId && x.orgId) ?? fail('not_found');
      role(db, l.orgId!);
      db.sessions = db.sessions.filter((s) => !(s.learnerId === l.id && s.staff));
      Object.assign(l, { orgId: null, joinedAt: null });
      write(db);
    },
    orgStaff: async (orgId) => {
      const db = read();
      role(db, orgId, true);
      const me = staffEmail();
      return [
        ...db.members.filter((m) => m.orgId === orgId).map((m) => ({ email: m.email, role: m.role, pending: false, isMe: m.email === me })),
        ...db.invites.filter((i) => i.orgId === orgId).map((i) => ({ email: i.email, role: i.role, pending: true, isMe: false })),
      ];
    },
    inviteStaff: async (orgId, email, r) => {
      await pause();
      const db = read();
      if (role(db, orgId, true) !== 'admin') fail('not_admin');
      const em = email.trim().toLowerCase();
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(em)) fail('bad_email');
      if (!db.members.some((m) => m.orgId === orgId && m.email === em)) {
        db.invites = db.invites.filter((i) => !(i.orgId === orgId && i.email === em));
        db.invites.push({ orgId, email: em, role: r });
      }
      write(db);
    },
    removeStaff: async (orgId, email) => {
      await pause();
      const db = read();
      if (role(db, orgId, true) !== 'admin') fail('not_admin');
      const em = email.trim().toLowerCase();
      db.invites = db.invites.filter((i) => !(i.orgId === orgId && i.email === em));
      const m = db.members.find((x) => x.orgId === orgId && x.email === em);
      if (m?.role === 'admin' && db.members.filter((x) => x.orgId === orgId && x.role === 'admin').length <= 1) fail('last_admin');
      db.members = db.members.filter((x) => !(x.orgId === orgId && x.email === em));
      db.sessions = db.sessions.filter((s) => s.staff !== em);
      write(db);
    },
  };
}

let impl: OrgsApi | null = null;
/** The organisations backend (null when accounts are switched off). */
export function orgs(): OrgsApi | null {
  if (!cloudEnabled) return null;
  impl ??= fakeCloudOn ? fakeOrgs() : supabaseOrgs();
  return impl;
}
