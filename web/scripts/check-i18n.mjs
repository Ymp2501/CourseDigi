#!/usr/bin/env node
// Checks the locale files stay in sync:
//  1. every locale has exactly the same keys as en.json (the default language)
//  2. every string uses the same {placeholders} in every language
//  3. every literal key in the code, t('some.key'), exists
//  4. every key in en.json is used somewhere in the code. A key counts as used if it appears as a
//     string literal anywhere in src/ (e.g. t('a.b'), or ['/x', 'menu.x'] passed to t later), or if it
//     starts with the static part of a template literal such as t(`q.${id}.opt.${o}`) → prefix "q.".
//     Dynamic keys therefore never cause false alarms; at worst a dead key under a dynamic prefix is missed.
// Exits with code 1 on any problem, so it can run in CI.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const localeDir = join(root, 'src/i18n/locales');

const flatten = (obj, prefix = '', out = {}) => {
  for (const [k, v] of Object.entries(obj)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object') flatten(v, key, out);
    else out[key] = String(v);
  }
  return out;
};
const placeholders = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(',');

const locales = Object.fromEntries(
  readdirSync(localeDir)
    .filter((f) => f.endsWith('.json'))
    .map((f) => [f.replace('.json', ''), flatten(JSON.parse(readFileSync(join(localeDir, f), 'utf8')))]),
);
const BASE = 'en'; // the default language (bundled); every other locale must match it
const base = locales[BASE];
const problems = [];

for (const [lang, dict] of Object.entries(locales)) {
  if (lang === BASE) continue;
  for (const k of Object.keys(base)) if (!(k in dict)) problems.push(`${lang}.json is missing "${k}"`);
  for (const k of Object.keys(dict)) if (!(k in base)) problems.push(`${lang}.json has extra key "${k}" (not in ${BASE}.json)`);
  for (const k of Object.keys(base))
    if (k in dict && placeholders(base[k]) !== placeholders(dict[k]))
      problems.push(`"${k}" placeholders differ: ${BASE} {${placeholders(base[k])}} vs ${lang} {${placeholders(dict[k])}}`);
  for (const [k, v] of Object.entries(dict)) if (!v.trim()) problems.push(`${lang}.json "${k}" is empty`);
}

// Literal keys used in code: t('a.b'), t("a.b"), and the 'a.b' branches of t(x ? 'a.b' : 'c.d').
const walk = (dir) =>
  readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    return statSync(p).isDirectory() ? walk(p) : /\.(tsx?|jsx?)$/.test(f) ? [p] : [];
  });
const used = new Set();
const usedPrefixes = new Set();
for (const file of walk(join(root, 'src'))) {
  const src = readFileSync(file, 'utf8');
  for (const m of src.matchAll(/['"`]([a-zA-Z]\w*(?:\.\w+)+)['"`]/g)) used.add(m[1]);
  for (const m of src.matchAll(/`([a-zA-Z]\w*(?:\.\w*)*\.?)\$\{/g)) if (m[1].includes('.')) usedPrefixes.add(m[1]);
  for (const call of src.matchAll(/\bt\(([^()]*?)(?:,\s*\{|\))/g)) {
    for (const lit of call[1].matchAll(/['"]([a-zA-Z][\w]*(?:\.[\w]+)+)['"]/g)) {
      if (!(lit[1] in base)) problems.push(`${file.replace(root + '/', '')}: key "${lit[1]}" not found in ${BASE}.json`);
    }
  }
}

for (const k of Object.keys(base)) {
  if (used.has(k) || [...usedPrefixes].some((p) => k.startsWith(p))) continue;
  problems.push(`"${k}" is in the locale files but never used in src/ (remove it from every locale)`);
}

if (problems.length) {
  console.error(`i18n check FAILED (${problems.length} problem${problems.length > 1 ? 's' : ''}):`);
  for (const p of problems) console.error('  - ' + p);
  process.exit(1);
}
console.log(`i18n check passed: ${Object.keys(locales).join(', ')} — ${Object.keys(base).length} keys each, placeholders match, all code keys exist, no unused keys.`);
