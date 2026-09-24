import type { Contact } from '../api/types';

/** Indian mobile: 10 digits starting 6–9. Accepts +91 / 0 prefixes and spaces, which we strip. */
export function normalisePhone(raw: string): string | null {
  let d = raw.replace(/[\s-]/g, '');
  if (d.startsWith('+91')) d = d.slice(3);
  else if (d.length === 12 && d.startsWith('91')) d = d.slice(2);
  else if (d.length === 11 && d.startsWith('0')) d = d.slice(1);
  return /^[6-9]\d{9}$/.test(d) ? d : null;
}

export function normaliseEmail(raw: string): string | null {
  const e = raw.trim().toLowerCase();
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(e) ? e : null;
}

export function normaliseContact(c: Contact): Contact | null {
  const v = c.kind === 'phone' ? normalisePhone(c.value) : normaliseEmail(c.value);
  return v ? { kind: c.kind, value: v } : null;
}

export function isHttpUrl(raw: string): boolean {
  try {
    const u = new URL(raw.trim());
    return (u.protocol === 'https:' || u.protocol === 'http:') && u.hostname.includes('.');
  } catch {
    return false;
  }
}

/** "98••••3210" — enough for the user to recognise their number without showing all of it. */
export function maskContact(c: Contact): string {
  if (c.kind === 'phone') return `${c.value.slice(0, 2)}••••${c.value.slice(-4)}`;
  const [name, domain] = c.value.split('@');
  return `${name.slice(0, 2)}•••@${domain}`;
}
