// Mock "learn a skill" data: the catalogue (GET /skills/catalog) and a stand-in path generator
// (POST /skill-roadmap/preview). Loosely follows the back end's rules:
//  - the goal sets how deep the path goes: basics → basic; confident → + intermediate; certificate → + advanced
//    (and prefers courses whose certificate is recognised);
//  - "fairly confident" skips the basic level; "never tried" adds the skill's prerequisite course first;
//  - each level picks one course: fits the budget (free first, paid only when clearly better: ./paid.ts), the
//    device, then the language;
//  - a level with nothing affordable is left out and goalReached becomes false.
import { ApiError, type Bilingual, type Course, type SkillAnswers, type SkillCatalog, type SkillDepth, type SkillRoadmap, type SkillRoadmapStep } from '../types';
import { COURSES, WEEKLY_HOURS, listRoleSummaries } from './engine';
import fieldsData from './fixtures/fields.json';
import data from './fixtures/skill-paths.json';
import { budgetInr } from '../../lib/budget';
import { bestUpgrade, whyPaid } from './paid';

interface SkillDef {
  id: string;
  label: Bilingual;
  basic: string[];
  intermediate: string[];
  advanced: string[];
  canDo: Record<SkillDepth, Bilingual[]>;
  roles: string[];
  prereq?: string;
}
interface GroupDef {
  id: string;
  title: Bilingual;
  skills: SkillDef[];
}

const GROUPS = data.groups as GroupDef[];
const fieldExtras = (fieldsData.fields as Array<{ extraCourses?: Array<Course & { skillNames?: unknown }> }>)
  .flatMap((f) => f.extraCourses ?? [])
  .map(({ skillNames: _s, ...c }) => c as Course);
/** Every course the mock knows (roadmap courses, field extras, skill-only courses). */
export const ALL_COURSES: Course[] = [...COURSES, ...fieldExtras, ...(data.courses as Course[])];
const BY_ID = new Map(ALL_COURSES.map((c) => [c.id, c]));
const ROLE_TITLE = new Map(listRoleSummaries().map((r) => [r.id, r.title]));
const DEPTHS: SkillDepth[] = ['basic', 'intermediate', 'advanced'];
const RECOGNISED = new Set(['government', 'industry', 'university']);

const coursesOf = (s: SkillDef) => [...new Set([...s.basic, ...s.intermediate, ...s.advanced])].map((id) => BY_ID.get(id)).filter((c): c is Course => !!c);

export function skillCatalog(): SkillCatalog {
  return {
    groups: GROUPS.map((g) => ({
      id: g.id,
      title: g.title,
      skills: g.skills.map((s) => {
        const cs = coursesOf(s);
        return {
          id: s.id,
          label: s.label,
          courseCount: cs.length,
          freeCount: cs.filter((c) => c.costInr === 0).length,
          hindiCount: cs.filter((c) => c.languages.includes('hi')).length,
        };
      }),
    })),
  };
}

const NOTE = {
  allFree: { hi: 'इस रास्ते के सभी कोर्स मुफ़्त हैं।', en: 'Every course on this path is free.' },
  device: {
    hi: 'कुछ कोर्स के लिए कंप्यूटर चाहिए। पास के CSC केंद्र, साइबर कैफ़े या लाइब्रेरी में कंप्यूटर इस्तेमाल कर सकते हैं।',
    en: 'Some courses need a computer. You can use one at a nearby CSC centre, cyber café or library.',
  },
  hindi: { hi: 'जहाँ हो सका, हमने हिन्दी में पढ़ाए जाने वाले कोर्स चुने हैं।', en: 'Where possible, we picked courses taught in Hindi.' },
  skipBasics: {
    hi: 'आप पहले से काफ़ी जानते हैं, इसलिए शुरुआती कोर्स छोड़ दिया है।',
    en: 'You already know quite a lot, so we left out the beginner course.',
  },
} satisfies Record<string, Bilingual>;

export function buildSkillRoadmap(skillId: string, a: Required<SkillAnswers>): SkillRoadmap {
  const group = GROUPS.find((g) => g.skills.some((s) => s.id === skillId));
  const skill = group?.skills.find((s) => s.id === skillId);
  if (!group || !skill) throw new ApiError('not_found');

  const weeklyHours = WEEKLY_HOURS[a.hours];
  let budgetLeft: number = budgetInr(a.budget);
  const phoneOnly = a.device === 'phone';
  const wantCert = a.goal === 'certificate';
  const notes: Bilingual[] = [];

  let depths: SkillDepth[] = a.goal === 'basics' ? ['basic'] : a.goal === 'confident' ? ['basic', 'intermediate'] : DEPTHS;
  if (a.level === 'confident') {
    depths = depths.length > 1 ? depths.slice(1) : ['intermediate'];
    notes.push(NOTE.skipBasics);
  }

  const used = new Set<string>();
  const score = (c: Course, last: boolean) =>
    (c.costInr > 0 ? 40 : 0) +
    (phoneOnly && c.device !== 'phone' ? 100 : 0) +
    (a.language !== 'any' && !c.languages.includes(a.language) ? 30 : 0) +
    (wantCert && last && !RECOGNISED.has(c.recognition) ? 60 : 0) +
    c.totalHours / 10;
  // Free first; a paid course within the budget replaces the free pick only when it is clearly better (./paid.ts).
  const upgraded = new Map<string, { why: Bilingual; free: Course }>();
  const pick = (ids: string[], last: boolean): Course | undefined => {
    const order = (c: Course) => score(c, last);
    const open = ids.map((id) => BY_ID.get(id)).filter((c): c is Course => !!c && !used.has(c.id) && c.costInr <= budgetLeft)
      .sort((x, y) => order(x) - order(y));
    const onDevice = (c: Course) => !phoneOnly || c.device === 'phone';
    const free = open.find((c) => c.costInr === 0 && onDevice(c));
    if (!free) return open[0]; // no free course for this phone: the best of what is left (paid, or a computer course)
    const fits = (c: Course) =>
      onDevice(c) && (a.language === 'any' || c.languages.includes(a.language) || !free.languages.includes(a.language));
    const up = bestUpgrade(open.filter((c) => c.costInr > 0 && fits(c)), free, a.language === 'hi', order);
    if (!up) return free;
    upgraded.set(up.p.id, { why: whyPaid(up.edge, up.p, free), free });
    return up.p;
  };

  const chosen: Array<{ course: Course; depth: SkillDepth }> = [];
  let reached = true;
  let top: SkillDepth | undefined;
  depths.forEach((d, i) => {
    const c = pick(skill[d], i === depths.length - 1);
    if (!c) {
      // Nothing new at this level: fine if the earlier course already covers it (e.g. one course for two levels).
      if (!skill[d].some((id) => used.has(id))) reached = false;
      return;
    }
    used.add(c.id);
    budgetLeft -= c.costInr;
    chosen.push({ course: c, depth: d });
    top = d;
  });
  if (wantCert && !chosen.some((x) => RECOGNISED.has(x.course.recognition))) reached = false;

  // A beginner gets the skill's prerequisite course first (e.g. computer basics before Excel), phone-friendly if needed.
  const prereqsAdded: Bilingual[] = [];
  if (a.level === 'none' && skill.prereq && !used.has(skill.prereq)) {
    const p = phoneOnly ? BY_ID.get('pmgdisha') : BY_ID.get(skill.prereq);
    if (p && !used.has(p.id)) {
      chosen.unshift({ course: p, depth: 'basic' });
      prereqsAdded.push(p.title);
    }
  }

  const steps: SkillRoadmapStep[] = chosen.map(({ course, depth }, i) => {
    const up = upgraded.get(course.id);
    const alt = up?.free ?? (course.freeAlternativeId ? BY_ID.get(course.freeAlternativeId) : undefined);
    return {
      course: up && !course.whyPaid ? { ...course, whyPaid: up.why } : course,
      depth,
      weeks: Math.max(1, Math.ceil(course.totalHours / weeklyHours)),
      after: i > 0 ? [chosen[i - 1].course.title] : [],
      freeAlternative: course.costInr > 0 && alt ? { id: alt.id, title: alt.title } : undefined,
    };
  });

  if (steps.some((s) => s.course.device !== 'phone') && a.device !== 'own_computer') notes.push(NOTE.device);
  if (a.language === 'hi') notes.push(NOTE.hindi);
  if (steps.length && steps.every((s) => s.course.costInr === 0)) notes.push(NOTE.allFree);

  const topIdx = top ? DEPTHS.indexOf(top) : -1;
  return {
    kind: 'skill',
    skill: { id: skill.id, label: skill.label, group: { id: group.id, title: group.title } },
    steps,
    totalWeeks: steps.reduce((n, s) => n + s.weeks, 0),
    totalCostInr: steps.reduce((n, s) => n + s.course.costInr, 0),
    weeklyHours,
    notes,
    canDo: DEPTHS.slice(0, topIdx + 1).flatMap((d) => skill.canDo[d]),
    prereqsAdded,
    usedInRoles: skill.roles.map((id) => ({ roleId: id, title: ROLE_TITLE.get(id) ?? { hi: id, en: id } })),
    goalReached: reached,
  };
}
