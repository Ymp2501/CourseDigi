// HYBRID mode (VITE_RECS_API_BASE_URL set): skills checklist, city search, roles, course names and
// roadmaps come from the real recommendation back end (backend/). The learner's own data still
// lives only on the device (./local-store.ts).
//
// Privacy: the ONLY learner data sent is the onboarding answers (+ the chosen role id) in
// POST /roadmap/preview, and a skill plan's answers (+ the skill id) in POST /skill-roadmap/preview —
// no name, phone, email, year of birth, device id or account id. Requests carry no Authorization
// header or cookies (plain CORS fetch).
//
// Ids for skills, cities and roles all come from the back end. Answers saved earlier with mock ids
// are handled gracefully: the back end ignores unknown skill ids, and an unknown city id comes back
// as a `validation` error (the normal "check your answers" state).
import type { RecsImpl } from './index';
import { requestTo } from './http';
import { ApiError, type Bilingual, type City, type FieldCourses, type JobsPage, type Roadmap, type SkillCatalog, type SkillRoadmap, type SkillRoadmapRequest } from './types';
import { isComplete, sanitizeAnswers } from '../config/questions';
import { isSkillComplete, sanitizeSkillAnswers } from '../config/skill-questions';

const BASE = (import.meta.env.VITE_RECS_API_BASE_URL ?? '').replace(/\/$/, '');
const enc = encodeURIComponent;
const recs = <T>(method: string, path: string, body?: unknown) => requestTo<T>(BASE, method, path, body);
/** "?a=1&b=x" from the set values only (false / undefined / '' are left out). */
const qs = (o: Record<string, string | number | boolean | undefined>) => {
  const p = Object.entries(o).filter(([, v]) => v !== undefined && v !== false && v !== '').map(([k, v]) => `${k}=${enc(String(v))}`);
  return p.length ? `?${p.join('&')}` : '';
};

export const hybridRecs: RecsImpl = {
  getSkillsConfig: () => recs('GET', '/config/skills'),
  searchCities: (q) => recs('GET', `/cities?q=${enc(q)}`),
  getCity: (id) =>
    recs<City>('GET', `/cities/${enc(id)}`).catch((e: unknown) => {
      if (e instanceof ApiError && e.code === 'not_found') return null; // e.g. an old mock city id
      throw e;
    }),
  listRoles: () => recs('GET', '/roles'),
  getRoadmap: async (answers, roleId) => {
    if (!isComplete(answers)) throw new ApiError('validation');
    // Answers only — sanitizeAnswers keeps just the known question fields.
    return recs<Roadmap>('POST', '/roadmap/preview', { answers: sanitizeAnswers(answers), roleId });
  },
  getCourseTitles: async (ids) => {
    if (!ids.length) return {};
    const rows = await recs<Array<{ id: string; title: Bilingual }>>('GET', `/courses?ids=${enc(ids.join(','))}`);
    return Object.fromEntries(rows.map((r) => [r.id, r.title]));
  },
  getFields: () => recs('GET', '/fields'),
  getFieldCourses: (fieldId, f = {}) =>
    recs<FieldCourses>('GET', `/fields/${enc(fieldId)}/courses${qs({ free: f.free, lang: f.lang, device: f.device, limit: f.limit ?? 20, offset: f.offset ?? 0 })}`),
  getJobs: (q) => recs<JobsPage>('GET', `/jobs${qs({ city: q.city, role: q.role, field: q.field, limit: q.limit ?? 20, offset: q.offset ?? 0 })}`),
  getJobCities: () => recs('GET', '/jobs/cities'),
  getStats: () => recs('GET', '/stats'),
  getSkillCatalog: () => recs<SkillCatalog>('GET', '/skills/catalog'),
  getSkillRoadmap: async (skillId, answers) => {
    if (!isSkillComplete(answers)) throw new ApiError('validation');
    // isSkillComplete guarantees all six answers (level, goal and device are required by the back end).
    const body: SkillRoadmapRequest = { skillId, answers: sanitizeSkillAnswers(answers) as SkillRoadmapRequest['answers'] };
    return recs<SkillRoadmap>('POST', '/skill-roadmap/preview', body);
  },
};
