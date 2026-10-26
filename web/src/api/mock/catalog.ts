// Mock fields → courses and job data (stand-ins for GET /fields, /fields/{id}/courses, /jobs, /jobs/cities).
// Small, illustrative data: see fixtures/fields.json and fixtures/jobs.json. Jobs follow the "count + search
// links" contract: we report how many posts were found and link to searches on job sites; only official /
// employer listings are shown in full.
import {
  ApiError, type Bilingual, type Course, type FieldCourse, type FieldCourseFilters, type FieldCourses, type FieldSummary,
  type JobCity, type JobListing, type JobQuery, type JobsPage, type SearchLink,
} from '../types';
import { COURSES, CITIES, SKILL_NAME, listRoleSummaries } from './engine';
import fieldsData from './fixtures/fields.json';
import jobsData from './fixtures/jobs.json';

type ExtraCourse = Course & { skillNames: Bilingual[] };
interface FieldDef {
  id: string;
  title: Bilingual;
  roles: string[];
  courses: string[];
  extraCourses?: ExtraCourse[];
}
type JobDef = Omit<JobListing, 'date' | 'url' | 'cityName' | 'roleTitle'>;

const FIELDS = fieldsData.fields as FieldDef[];
const COUNTS = jobsData.counts as Record<string, Record<string, number>>;
const LISTINGS = jobsData.listings as JobDef[];
const COURSE_BY_ID = new Map(COURSES.map((c) => [c.id, c]));
const ROLE_TITLE = new Map(listRoleSummaries().map((r) => [r.id, r.title]));
const WINDOW_DAYS = 30;

function fieldCourses(f: FieldDef): FieldCourse[] {
  const listed = f.courses.map((id) => COURSE_BY_ID.get(id)).filter((c): c is Course => !!c)
    .map((c) => ({ ...c, skills: c.skills.map((s) => SKILL_NAME.get(s) ?? { hi: s, en: s }) }));
  const extra = (f.extraCourses ?? []).map(({ skillNames, ...c }) => ({ ...c, skills: skillNames }));
  const all = [...listed, ...extra];
  return all.map((c, i) => ({ ...c, relevance: all.length - i }));
}

export function listFields(): FieldSummary[] {
  return FIELDS.map((f) => {
    const cs = fieldCourses(f);
    return { id: f.id, title: f.title, courseCount: cs.length, freeCount: cs.filter((c) => c.costInr === 0).length, roleCount: Math.max(1, f.roles.length) };
  });
}

export function coursesForField(fieldId: string, q: FieldCourseFilters = {}): FieldCourses {
  const f = FIELDS.find((x) => x.id === fieldId);
  if (!f) throw new ApiError('not_found');
  const all = fieldCourses(f).filter(
    (c) => (!q.free || c.costInr === 0) && (!q.lang || c.languages.includes(q.lang)) && (!q.device || c.device === q.device),
  );
  const offset = q.offset ?? 0;
  return { field: { id: f.id, title: f.title }, total: all.length, courses: all.slice(offset, offset + (q.limit ?? 20)) };
}

// ---------- jobs ----------
const today = () => new Date(new Date().toDateString());
const ymd = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const cityName = (id: string): Bilingual => CITIES.find((c) => c.id === id)?.name ?? { hi: id, en: id };

function toListing(j: JobDef): JobListing {
  const d = today();
  d.setDate(d.getDate() - j.daysAgo);
  return { ...j, date: ymd(d), url: `https://www.${j.sourceDomain}/jobs/${j.id}`, cityName: cityName(j.cityId), roleTitle: ROLE_TITLE.get(j.roleId) ?? { hi: j.roleId, en: j.roleId } };
}

const rolesOf = (q: JobQuery): string[] | null => (q.role ? [q.role] : q.field ? FIELDS.find((f) => f.id === q.field)?.roles ?? [] : null);

function count(q: JobQuery): number {
  const roles = rolesOf(q);
  let n = 0;
  for (const [city, byRole] of Object.entries(COUNTS)) {
    if (q.city && city !== q.city) continue;
    for (const [role, c] of Object.entries(byRole)) if (!roles || roles.includes(role)) n += c;
  }
  return n;
}

/** Searches for "<what> jobs in <city>" on a few job sites (real search URLs; nothing about the learner is sent). */
function searchLinks(q: JobQuery): SearchLink[] {
  const what = q.role ? ROLE_TITLE.get(q.role)?.en : q.field ? FIELDS.find((f) => f.id === q.field)?.title.en : undefined;
  const words = (what ?? 'fresher').split(/[/(]/)[0].trim();
  const where = q.city ? cityName(q.city).en : 'India';
  const e = encodeURIComponent;
  const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  return [
    { site: 'ncs', label: { en: 'National Career Service', hi: 'नेशनल करियर सर्विस' }, url: 'https://www.ncs.gov.in/' },
    { site: 'indeed', label: { en: 'Indeed', hi: 'Indeed' }, url: `https://in.indeed.com/jobs?q=${e(words)}&l=${e(where)}` },
    { site: 'naukri', label: { en: 'Naukri', hi: 'Naukri' }, url: `https://www.naukri.com/${slug(words)}-jobs-in-${slug(where)}` },
    { site: 'google', label: { en: 'Google', hi: 'Google' }, url: `https://www.google.com/search?q=${e(`${words} jobs in ${where}`)}` },
  ];
}

function listings(q: JobQuery): JobDef[] {
  const roles = rolesOf(q);
  return LISTINGS.filter((j) => j.daysAgo <= WINDOW_DAYS && (!q.city || j.cityId === q.city) && (!roles || roles.includes(j.roleId))).sort((a, b) => a.daysAgo - b.daysAgo);
}

export function listJobs(q: JobQuery): JobsPage {
  const offset = q.offset ?? 0;
  return {
    total: count(q), windowDays: WINDOW_DAYS, asOf: ymd(today()),
    jobs: listings(q).slice(offset, offset + (q.limit ?? 20)).map(toListing),
    searchLinks: q.city && (q.role || q.field) ? searchLinks(q) : [], // like the API: only for a city + role/field
  };
}

export function jobCities(): JobCity[] {
  return Object.keys(COUNTS).map((cityId) => ({ cityId, name: cityName(cityId), count: count({ city: cityId }) })).sort((a, b) => b.count - a.count);
}

/** For the roadmap: the count, any official/employer listings (max 3) and the search links for a role in a city. */
export function jobsForRole(roleId: string, cityId?: string): { jobsCount: number; jobsAsOf: string; recentJobs: JobListing[]; searchLinks: SearchLink[] } {
  if (!cityId) return { jobsCount: 0, jobsAsOf: ymd(today()), recentJobs: [], searchLinks: searchLinks({ role: roleId }) };
  const q = { city: cityId, role: roleId };
  return { jobsCount: count(q), jobsAsOf: ymd(today()), recentJobs: listings(q).slice(0, 3).map(toListing), searchLinks: searchLinks(q) };
}
