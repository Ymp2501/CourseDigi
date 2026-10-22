// When a paid course may replace a free one (mock engines). Same rules as the back end's engine.paid_edge():
// a paid course within the budget wins only when it is clearly better, and never with a less recognised certificate
// or by dropping a certificate. Strongest reason first:
//   recognition       its certificate is better recognised (government > industry > university > completion)
//   adds_certificate  it gives a certificate and the free course gives none
//   hindi             it is taught in Hindi, the learner prefers Hindi and the free course is English-only
//   paid_choice       an equally recognised course with a certificate (owner decision 2026-10-01; OFF since 2026-10-22)
// Callers also check: it teaches at least what the free one would, and is at most 3× the hours.
import type { Bilingual, Course } from '../types';

export type PaidEdge = 'recognition' | 'adds_certificate' | 'hindi' | 'paid_choice';
export const PAID_EDGES: readonly PaidEdge[] = ['recognition', 'adds_certificate', 'hindi', 'paid_choice'];
const PREFER_PAID_WITHIN_BUDGET = false; // owner switched this off 2026-10-22 (back end: prefer_paid_within_budget)
const RANK = { government: 0, industry: 1, university: 2, completion: 3 } as const;
const rank = (c: Course) => RANK[c.recognition] ?? 3;
export const MAX_EFFORT_RATIO = 3;
export const notFarMoreWork = (p: Course, free: Course) => Math.max(p.totalHours, 10) <= MAX_EFFORT_RATIO * Math.max(free.totalHours, 10);

export const hasCertificate = (c: Course) => !!c.credential?.en && !/^\s*(no|without)\b/i.test(c.credential.en);

export function paidEdge(p: Course, free: Course, preferHi: boolean): PaidEdge | null {
  if (rank(p) < rank(free)) return 'recognition';
  if (rank(p) > rank(free)) return null;
  if (hasCertificate(p) && !hasCertificate(free)) return 'adds_certificate';
  if (preferHi && p.languages.includes('hi') && !free.languages.includes('hi') && (hasCertificate(p) || !hasCertificate(free))) return 'hindi';
  if (PREFER_PAID_WITHIN_BUDGET && hasCertificate(p)) return 'paid_choice';
  return null;
}

/** The best clearly-better paid course among `paid`, by reason strength then the caller's own order. */
export function bestUpgrade(paid: Course[], free: Course, preferHi: boolean, order: (c: Course) => number) {
  return paid
    .map((p) => ({ p, edge: paidEdge(p, free, preferHi) }))
    .filter((x): x is { p: Course; edge: PaidEdge } => x.edge !== null && notFarMoreWork(x.p, free))
    .sort((x, y) => PAID_EDGES.indexOf(x.edge) - PAID_EDGES.indexOf(y.edge) || order(x.p) - order(y.p))[0];
}

const RECOG: Record<Course['recognition'], Bilingual> = {
  government: { en: 'government-recognised', hi: 'सरकारी मान्यता वाला' },
  industry: { en: 'industry-recognised', hi: 'इंडस्ट्री में माना जाने वाला' },
  university: { en: 'university', hi: 'यूनिवर्सिटी का' },
  completion: { en: 'completion', hi: 'कोर्स पूरा करने का' },
};
const rs = (n: number) => n.toLocaleString('en-IN');
const an = (w: string) => (/^[aeiou]/i.test(w) ? 'an' : 'a');

/** The "why is this paid?" line, in the back end's words. */
export function whyPaid(edge: PaidEdge, p: Course, free: Course): Bilingual {
  const r = RECOG[p.recognition] ?? RECOG.completion;
  const cost = rs(p.costInr);
  switch (edge) {
    case 'recognition':
      return {
        en: `Costs ₹${cost}, but its ${r.en} certificate is trusted more by employers than the free option ("${free.title.en}").`,
        hi: `इसकी फ़ीस ₹${cost} है, लेकिन इसका ${r.hi} सर्टिफ़िकेट मुफ़्त विकल्प ("${free.title.hi}") से ज़्यादा भरोसेमंद माना जाता है।`,
      };
    case 'adds_certificate':
      return {
        en: `Costs ₹${cost}. It gives ${an(r.en)} ${r.en} certificate you can show employers; the free option ("${free.title.en}") gives none.`,
        hi: `इसकी फ़ीस ₹${cost} है। इससे ${r.hi} सर्टिफ़िकेट मिलता है जो आप नौकरी देने वालों को दिखा सकते हैं; मुफ़्त विकल्प ("${free.title.hi}") से कोई सर्टिफ़िकेट नहीं मिलता।`,
      };
    case 'hindi':
      return {
        en: `Costs ₹${cost}. It is taught in Hindi; the free option ("${free.title.en}") is only in English.`,
        hi: `इसकी फ़ीस ₹${cost} है। यह हिन्दी में पढ़ाया जाता है; मुफ़्त विकल्प ("${free.title.hi}") सिर्फ़ अंग्रेज़ी में है।`,
      };
    default:
      return {
        en: `Costs ₹${cost} and fits your budget. It is a structured course with ${an(r.en)} ${r.en} certificate. If you would rather not pay, the free option is "${free.title.en}".`,
        hi: `इसकी फ़ीस ₹${cost} है और यह आपके बजट में है। यह ${r.hi} सर्टिफ़िकेट वाला व्यवस्थित कोर्स है। अगर पैसे नहीं लगाने हैं, तो मुफ़्त विकल्प "${free.title.hi}" है।`,
      };
  }
}
