// HYBRID mode (VITE_RECS_API_BASE_URL set, VITE_API_BASE_URL not set):
//  - skills checklist, city search, roles and roadmaps come from the real recommendation
//    back end (backend/, `POST /roadmap/preview`);
//  - auth, profile, consent, progress and settings stay on the in-browser mock.
// Ids for skills, cities and roles therefore all come from the back end. Answers saved in the
// mock earlier may hold old mock ids: the back end ignores unknown skill ids, and an unknown
// city id comes back as a `validation` error, shown as the normal error state.
// getAccountData is the mock's, with course titles filled in from the back end (`GET /courses?ids=`),
// because progress now holds back-end course ids the mock catalogue doesn't know.
import type { ApiImpl } from './index';
import { requestTo } from './http';
import { mockApi } from './mock';
import { ApiError, type Bilingual, type City, type Roadmap } from './types';
import { isComplete } from '../config/questions';

const BASE = (import.meta.env.VITE_RECS_API_BASE_URL ?? '').replace(/\/$/, '');
const enc = encodeURIComponent;
const recs = <T>(method: string, path: string, body?: unknown) => requestTo<T>(BASE, method, path, body, { auth: false });

export const hybridApi: ApiImpl = {
  ...mockApi,
  getSkillsConfig: () => recs('GET', '/config/skills'),
  searchCities: (q) => recs('GET', `/cities?q=${enc(q)}`),
  getCity: (id) =>
    recs<City>('GET', `/cities/${enc(id)}`).catch((e: unknown) => {
      if (e instanceof ApiError && e.code === 'not_found') return null; // e.g. an old mock city id
      throw e;
    }),
  listRoles: () => recs('GET', '/roles'),
  getAccountData: async () => {
    const data = await mockApi.getAccountData();
    const ids = data.progress.courses.map((c) => c.courseId);
    if (!ids.length) return data;
    try {
      const titles = await recs<Array<{ id: string; title: Bilingual }>>('GET', `/courses?ids=${enc(ids.join(','))}`);
      return { ...data, courseTitles: { ...data.courseTitles, ...Object.fromEntries(titles.map((t) => [t.id, t.title])) } };
    } catch {
      return data; // titles are nice-to-have; the ids are still shown
    }
  },
  getRoadmap: async ({ roleId, guestAnswers }) => {
    // Same rules as the mock: who is asking, and whose answers count (guest draft only in guest mode).
    const profile = await mockApi.getProfile();
    const isGuest = profile.consentStatus !== 'not_needed' && profile.consentStatus !== 'approved';
    const answers = guestAnswers && isGuest ? guestAnswers : profile.answers;
    if (!isComplete(answers)) throw new ApiError('validation');
    return recs<Roadmap>('POST', '/roadmap/preview', { answers, roleId: roleId ?? profile.selectedRoleId });
  },
};
