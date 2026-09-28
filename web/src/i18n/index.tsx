// Tiny i18n: nested JSON -> flat dotted keys; t(key, vars) with {name} interpolation.
// English is bundled (default language). Other languages (Hindi) are lazy-loaded on first switch.
// To add a language: add locales/xx.json (same keys), a loader below, and a label in LANG_LABELS.
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import type { Bilingual, Lang } from '../api/types';
import en from './locales/en.json';
import { readStore, writeStore } from '../lib/storage';

type Dict = Record<string, string>;
type Vars = Record<string, string | number>;

export const LANGS: Lang[] = ['en', 'hi'];
const STORAGE_KEY = 'cd.lang'; // the ONLY localStorage key the app uses (not personal data)

const loaders: Record<Lang, () => Promise<{ default: unknown }>> = {
  en: async () => ({ default: en }),
  hi: () => import('./locales/hi.json'),
};

function flatten(obj: unknown, prefix = '', out: Dict = {}): Dict {
  for (const [k, v] of Object.entries(obj as Record<string, unknown>)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object') flatten(v, key, out);
    else out[key] = String(v);
  }
  return out;
}

const dicts: Partial<Record<Lang, Dict>> = { en: flatten(en) };

export async function loadLang(lang: Lang): Promise<void> {
  if (!dicts[lang]) dicts[lang] = flatten((await loaders[lang]()).default);
}

export function initialLang(): Lang {
  const saved = readStore('local', STORAGE_KEY);
  return saved === 'en' || saved === 'hi' ? saved : 'en'; // no saved choice → English (owner decision)
}

function interpolate(s: string, vars?: Vars) {
  return vars ? s.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m)) : s;
}

export function translate(lang: Lang, key: string, vars?: Vars): string {
  let s = dicts[lang]?.[key];
  if (s === undefined) {
    s = LANGS.map((l) => dicts[l]?.[key]).find((x) => x !== undefined);
    if (import.meta.env.DEV) console.warn(`[i18n] missing "${key}" in ${lang}`);
  }
  return interpolate(s ?? key, vars);
}

interface I18nValue {
  lang: Lang;
  setLang(lang: Lang): Promise<void>;
  t(key: string, vars?: Vars): string;
  /** Picks the current language from bilingual content (fixtures / API data). */
  pick(b: Bilingual): string;
  /** Indian number formatting: 1,00,000 (Latin digits in both languages — more familiar for money). */
  num(n: number): string;
  /** Short date in the current language, e.g. 24/9/2026. */
  date(iso: string): string;
}

const I18nContext = createContext<I18nValue | null>(null);

export function I18nProvider({ initial, children }: { initial: Lang; children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initial);

  const setLang = useCallback(async (next: Lang) => {
    await loadLang(next); // may throw when offline — caller shows a message
    document.documentElement.lang = next;
    writeStore('local', STORAGE_KEY, next);
    setLangState(next);
  }, []);

  const value = useMemo<I18nValue>(() => {
    const nf = new Intl.NumberFormat('en-IN');
    return {
      lang,
      setLang,
      t: (key, vars) => translate(lang, key, vars),
      pick: (b) => b[lang] ?? b.hi,
      num: (n) => nf.format(n),
      date: (iso) => {
        // A plain "YYYY-MM-DD" is a calendar day: read it as local time, not UTC midnight.
        const d = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8)) : new Date(iso);
        return d.toLocaleDateString(lang === 'hi' ? 'hi-IN' : 'en-IN');
      },
    };
  }, [lang, setLang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const v = useContext(I18nContext);
  if (!v) throw new Error('useI18n outside I18nProvider');
  return v;
}
