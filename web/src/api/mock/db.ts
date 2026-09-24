// FAKE DATABASE for the mock API. The real back end replaces all of this.
// Stored in sessionStorage under "cd.mockdb" so the demo survives page reloads but is
// wiped when the tab closes. It never touches localStorage.
import type { Answers, ConsentStatus, Contact, Profile, ProgressData } from '../types';
import { ApiError } from '../types';
import { getToken } from '../token';
import { readStore, writeStore } from '../../lib/storage';
import { isComplete } from '../../config/questions';

export interface MockAccount {
  id: string;
  contact: Contact;
  yearOfBirth: number;
  consentStatus: ConsentStatus;
  parentPhone?: string;
  answers: Answers;
  selectedRoleId?: string;
  remindersOn: boolean;
  createdAt: string;
  progress: ProgressData;
}

interface MockDb {
  accounts: Record<string, MockAccount>;
  /** session token -> account id */
  sessions: Record<string, string>;
  /** verification token -> verified contact */
  verifications: Record<string, Contact>;
}

const KEY = 'cd.mockdb';

function load(): MockDb {
  try {
    const raw = readStore('session', KEY);
    if (raw) return JSON.parse(raw) as MockDb;
  } catch {
    /* corrupted — start fresh */
  }
  return { accounts: {}, sessions: {}, verifications: {} };
}

/** Run fn against the db and persist any changes. */
export function withDb<T>(fn: (db: MockDb) => T): T {
  const db = load();
  const out = fn(db);
  writeStore('session', KEY, JSON.stringify(db));
  return out;
}

export const randomId = (prefix: string) => `${prefix}_${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36)}`;

export function findByContact(db: MockDb, c: Contact): MockAccount | undefined {
  return Object.values(db.accounts).find((a) => a.contact.kind === c.kind && a.contact.value === c.value);
}

export function currentAccount(db: MockDb): MockAccount {
  const token = getToken();
  const id = token ? db.sessions[token] : undefined;
  const acc = id ? db.accounts[id] : undefined;
  if (!acc) throw new ApiError('unauthorized');
  return acc;
}

export const isGuestAccount = (a: MockAccount) => a.consentStatus !== 'not_needed' && a.consentStatus !== 'approved';

export function requireFullAccount(a: MockAccount): void {
  if (isGuestAccount(a)) throw new ApiError('guest_mode');
}

export function toProfile(a: MockAccount): Profile {
  return {
    contact: a.contact,
    yearOfBirth: a.yearOfBirth,
    consentStatus: a.consentStatus,
    parentPhoneMasked: a.parentPhone ? `••••••${a.parentPhone.slice(-4)}` : undefined,
    answers: a.answers,
    answersComplete: isComplete(a.answers),
    selectedRoleId: a.selectedRoleId,
    remindersOn: a.remindersOn,
    createdAt: a.createdAt,
  };
}
