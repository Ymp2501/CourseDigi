// ============================================================================
// STAND-IN RECOMMENDATION ENGINE — for the mock API only.
// The real engine (driven by scraped job-post data) lives on the back end and is out
// of scope for the web front end. This file just produces believable roadmaps from the
// fixtures so every screen can be built and tested.
// ============================================================================
import type {
  Answers, Bilingual, City, Course, EnglishLevel, Hours, Qualification, Roadmap, RoadmapStep, RoleMatch, SkillRef,
} from '../types';
import rolesData from './fixtures/roles.json';
import coursesData from './fixtures/courses.json';
import skillsData from './fixtures/skills.json';
import citiesData from './fixtures/cities.json';
import { budgetInr } from '../../lib/budget';
import { bestUpgrade, whyPaid } from './paid';

type Level = 'high' | 'medium' | 'low';
interface RoleDef {
  id: string;
  title: Bilingual;
  minQualification: number;
  englishMin: EnglishLevel;
  interests: string[];
  /** ITI trades / diploma branches (Answers.trade) that suit this role: small score boost. */
  preferredTrades?: string[];
  requiredSkills: string[];
  recommendedPaid?: string;
  reason: Bilingual;
  reasonVariants?: Record<string, Bilingual>;
  demandByTier: Record<string, Level>;
  demandNote: Record<string, Bilingual>;
}
interface CityDef extends City {
  tier: number;
  aliases?: string[];
}

const ROLES = rolesData.roles as RoleDef[];
export const COURSES = coursesData.courses as Course[];
const COURSE_BY_ID = new Map(COURSES.map((c) => [c.id, c]));
export const SKILL_NAME = new Map(skillsData.skills.map((s) => [s.id, s.name as Bilingual]));
export const CITIES = citiesData.cities as CityDef[];

const QUAL_RANK: Record<Qualification, number> = {
  other: 0, class12: 1, iti: 1, diploma: 2, graduate: 3, engineering: 3, postgraduate: 4,
};
const ENGLISH_RANK: Record<EnglishLevel, number> = { low: 0, medium: 1, high: 2 };
const LEVEL_RANK: Record<Level, number> = { low: 0, medium: 1, high: 2 };
/** A conservative point inside each answer range. */
export const WEEKLY_HOURS: Record<Hours, number> = { lt5: 3, '5to10': 7, '10to20': 15, '20plus': 20 };
const RECOGNITION_BONUS = { government: 6, industry: 5, university: 4, completion: 0 } as const;

const fill = (b: Bilingual, city?: City): Bilingual => ({
  hi: b.hi.replace('{city}', city?.name.hi ?? 'आपके शहर'),
  en: b.en.replace('{city}', city?.name.en ?? 'your city'),
});
const skillRef = (id: string): SkillRef => ({ id, name: SKILL_NAME.get(id) ?? { hi: id, en: id } });

const NOTES = {
  deviceWarning: {
    hi: 'कुछ कोर्स के लिए कंप्यूटर चाहिए। पास के CSC केंद्र, साइबर कैफ़े या लाइब्रेरी में कंप्यूटर इस्तेमाल कर सकते हैं।',
    en: 'Some courses need a computer. You can use one at a nearby CSC centre, cyber café or library.',
  },
  relocation: {
    hi: 'आप दूसरी जगह जाने को तैयार हैं, इसलिए बड़े शहरों (जैसे नोएडा, गुरुग्राम, पुणे) में और भी मौके मिलेंगे।',
    en: 'Since you can move, you will find even more openings in bigger cities (like Noida, Gurugram, Pune).',
  },
  allFree: { hi: 'आपके रास्ते के सभी कोर्स मुफ़्त हैं।', en: 'Every course on your path is free.' },
  hindiPreferred: {
    hi: 'जहाँ हो सका, हमने हिन्दी में पढ़ाए जाने वाले कोर्स चुने हैं।',
    en: 'Where possible, we picked courses taught in Hindi.',
  },
} satisfies Record<string, Bilingual>;

/** Skills the user has: ticked in the checklist, plus ones implied by their other answers. */
function skillsHeld(a: Answers): Set<string> {
  const s = new Set(a.skills ?? []);
  if (a.subject === 'computer' || a.qualification === 'engineering') s.add('computer_basics');
  if (a.subject === 'commerce') s.add('accounting_basics');
  if (a.trade === 'copa' || a.trade === 'computer_it') s.add('computer_basics');
  if (a.trade === 'computer_it') s.add('internet_email');
  const tq = a.teachingQuals ?? [];
  if (tq.includes('bed') || tq.includes('deled')) {
    s.add('teaching_kids');
    s.add('child_development');
  }
  if (tq.includes('ctet') || tq.includes('stet')) s.add('child_development');
  if (a.english === 'high') {
    s.add('spoken_english');
    s.add('english_writing');
  }
  return s;
}

export function findCity(id?: string): CityDef | undefined {
  return CITIES.find((c) => c.id === id);
}

export function matchRoles(a: Answers): RoleMatch[] {
  if (!a.qualification || !a.english) return [];
  const rank = QUAL_RANK[a.qualification];
  const eng = ENGLISH_RANK[a.english];
  const city = findCity(a.cityId);
  const tier = String(city?.tier ?? 2);
  const interests = new Set<string>(a.interests ?? []);
  const tq = a.teachingQuals ?? [];

  return ROLES.filter((r) => rank >= r.minQualification && eng >= ENGLISH_RANK[r.englishMin] - 1)
    .map((r) => {
      const fit: RoleMatch['fit'] = eng >= ENGLISH_RANK[r.englishMin] ? 'good' : 'stretch';
      let reason = r.reason;
      if (r.id === 'customer_support' && a.english === 'high' && r.reasonVariants?.english) reason = r.reasonVariants.english;
      if (r.id === 'teacher_tutor' && (tq.includes('bed') || tq.includes('deled')) && r.reasonVariants?.trained) reason = r.reasonVariants.trained;
      const demandLevel = r.demandByTier[tier] ?? 'medium';
      const score =
        (fit === 'good' ? 100 : 0) +
        r.interests.filter((i) => interests.has(i)).length * 10 +
        (a.trade && r.preferredTrades?.includes(a.trade) ? 15 : 0) +
        LEVEL_RANK[demandLevel] * 3;
      return {
        match: {
          roleId: r.id,
          title: r.title,
          reason,
          demand: fill(r.demandNote[city?.id ?? ''] ?? r.demandNote.default, city),
          fit,
        },
        score,
      };
    })
    .sort((x, y) => y.score - x.score)
    .map((x) => x.match);
}

function planCourses(role: RoleDef, need: string[], have: Set<string>, a: Answers) {
  const notes: Bilingual[] = [];
  const phoneOnly = a.device === 'phone';
  const lowEnglish = a.english === 'low';
  let budgetLeft: number = budgetInr(a.budget);
  const chosen: Course[] = [];
  const covered = new Set(have);
  const choose = (c: Course) => {
    chosen.push(c);
    c.skills.forEach((s) => covered.add(s));
  };
  const fitsDevice = (c: Course) => !phoneOnly || c.device === 'phone';

  // 1. A recommended paid certificate, only if it teaches something needed AND fits budget + device.
  const paid = role.recommendedPaid ? COURSE_BY_ID.get(role.recommendedPaid) : undefined;
  if (paid && paid.skills.some((s) => need.includes(s)) && paid.costInr <= budgetLeft && fitsDevice(paid)) {
    budgetLeft -= paid.costInr;
    choose(paid);
  }

  // 2. Greedy cover of the remaining needed skills: the best free course, unless a paid one within the budget is
  //    clearly better (./paid.ts) and teaches at least the same still-needed skills.
  const missing: string[] = [];
  const upgraded = new Map<string, { why: Bilingual; free: Course }>();
  const preferHi = a.english === 'low' || a.english === 'medium';
  for (const skill of need) {
    if (covered.has(skill)) continue;
    const candidates = COURSES.filter((c) => c.costInr === 0 && c.skills.includes(skill));
    if (!candidates.length) {
      missing.push(skill);
      continue;
    }
    const score = (c: Course) =>
      (fitsDevice(c) ? 0 : 100) +
      (lowEnglish && !c.languages.includes('hi') ? 50 : 0) -
      RECOGNITION_BONUS[c.recognition] +
      c.totalHours / 20 -
      c.skills.filter((s) => need.includes(s) && !covered.has(s)).length * 8 +
      // Avoid off-topic courses (e.g. a sales course just for "talking to customers" in an IT role).
      c.skills.filter((s) => !role.requiredSkills.includes(s)).length * 3;
    const free = candidates.reduce((best, c) => (score(c) < score(best) ? c : best));
    const wanted = free.skills.filter((s) => need.includes(s) && !covered.has(s));
    const paidOk = COURSES.filter(
      (c) => c.costInr > 0 && c.costInr <= budgetLeft && fitsDevice(c) && (!lowEnglish || c.languages.includes('hi'))
        && wanted.every((s) => c.skills.includes(s)),
    );
    const up = bestUpgrade(paidOk, free, preferHi, score);
    if (up) {
      budgetLeft -= up.p.costInr;
      upgraded.set(up.p.id, { why: whyPaid(up.edge, up.p, free), free });
      choose(up.p);
    } else choose(free);
  }

  // 3. Prerequisites. Skip one if the user already has its skills or another chosen course
  //    teaches them — but then that course must come first (substitute edge).
  const edges: Array<[string, string]> = []; // [before, after]
  const queue = [...chosen];
  while (queue.length) {
    const c = queue.shift()!;
    for (const pid of c.prerequisites) {
      const p = COURSE_BY_ID.get(pid);
      if (!p) continue;
      if (chosen.some((x) => x.id === pid)) {
        edges.push([pid, c.id]);
        continue;
      }
      const stillNeeded = p.skills.filter((s) => !have.has(s));
      if (!stillNeeded.length) continue;
      const providers = chosen.filter((x) => x.id !== c.id && x.skills.some((s) => stillNeeded.includes(s)));
      if (providers.length) {
        providers.forEach((x) => edges.push([x.id, c.id]));
        continue;
      }
      choose(p);
      queue.push(p);
      edges.push([pid, c.id]);
    }
  }

  // 4. Topological sort (Kahn), keeping the original order among courses that are ready.
  const ids = chosen.map((c) => c.id);
  const indeg = new Map(ids.map((id) => [id, 0]));
  edges.forEach(([b, a2]) => b !== a2 && indeg.set(a2, (indeg.get(a2) ?? 0) + 1));
  const ordered: Course[] = [];
  const done = new Set<string>();
  while (ordered.length < chosen.length) {
    const next = chosen.find((c) => !done.has(c.id) && indeg.get(c.id) === 0) ?? chosen.find((c) => !done.has(c.id))!; // cycle guard
    ordered.push(next);
    done.add(next.id);
    edges.forEach(([b, a2]) => b === next.id && indeg.set(a2, (indeg.get(a2) ?? 1) - 1));
  }

  if (chosen.some((c) => !fitsDevice(c))) notes.push(NOTES.deviceWarning);
  if (lowEnglish) notes.push(NOTES.hindiPreferred);
  if (chosen.length && chosen.every((c) => c.costInr === 0)) notes.push(NOTES.allFree);
  if (missing.length) {
    notes.push({
      hi: `इनके लिए अभी कोई मुफ़्त कोर्स नहीं मिला: ${missing.map((s) => skillRef(s).name.hi).join(', ')}।`,
      en: `We couldn't find a free course yet for: ${missing.map((s) => skillRef(s).name.en).join(', ')}.`,
    });
  }
  return { ordered, edges, notes, upgraded };
}

export function buildRoadmap(a: Answers, requestedRoleId?: string): Roadmap {
  const weeklyHours = WEEKLY_HOURS[a.hours ?? '5to10'];
  const roles = matchRoles(a);
  const empty: Roadmap = {
    roles, selectedRoleId: null, gap: { have: [], need: [] }, steps: [], totalWeeks: 0, totalCostInr: 0, weeklyHours, notes: [],
  };
  if (!roles.length) return empty;

  const selectedRoleId = roles.some((r) => r.roleId === requestedRoleId) ? requestedRoleId! : roles[0].roleId;
  const role = ROLES.find((r) => r.id === selectedRoleId)!;
  const held = skillsHeld(a);
  const have = role.requiredSkills.filter((s) => held.has(s));
  const need = role.requiredSkills.filter((s) => !held.has(s));
  const { ordered, edges, notes, upgraded } = planCourses(role, need, held, a);

  const steps: RoadmapStep[] = ordered.map((c) => {
    const up = upgraded.get(c.id);
    const alt = up?.free ?? (c.freeAlternativeId ? COURSE_BY_ID.get(c.freeAlternativeId) : undefined);
    return {
      course: up && !c.whyPaid ? { ...c, whyPaid: up.why } : c,
      weeks: Math.max(1, Math.ceil(c.totalHours / weeklyHours)),
      after: edges.filter(([, after]) => after === c.id).map(([before]) => COURSE_BY_ID.get(before)!.title),
      freeAlternative: c.costInr > 0 && alt ? { id: alt.id, title: alt.title } : undefined,
    };
  });
  if (a.relocation && a.relocation !== 'city') notes.push(NOTES.relocation);

  return {
    roles,
    selectedRoleId,
    gap: { have: have.map(skillRef), need: need.map(skillRef) },
    steps,
    totalWeeks: steps.reduce((n, s) => n + s.weeks, 0),
    totalCostInr: steps.reduce((n, s) => n + s.course.costInr, 0),
    weeklyHours,
    notes,
  };
}

export const listRoleSummaries = () => ROLES.map((r) => ({ id: r.id, title: r.title }));

// ---------- City search (either script, plus old names) ----------
const norm = (s: string) => s.normalize('NFC').replace(/़/g, '').toLowerCase().trim(); // ़ = nukta
export function searchCityList(q: string): City[] {
  const needle = norm(q);
  if (!needle) return [];
  const scored: Array<[number, CityDef]> = [];
  for (const c of CITIES) {
    const names = [c.name.en, c.name.hi, ...(c.aliases ?? [])].map(norm);
    if (names.some((n) => n.startsWith(needle))) scored.push([0, c]);
    else if (names.some((n) => n.includes(needle)) || norm(c.state.en).startsWith(needle) || norm(c.state.hi).startsWith(needle)) scored.push([1, c]);
  }
  return scored
    .sort((x, y) => x[0] - y[0] || x[1].name.en.localeCompare(y[1].name.en))
    .slice(0, 8)
    .map(([, c]) => ({ id: c.id, name: c.name, state: c.state }));
}
