// In-browser stand-in for the recommendation back end (used when VITE_RECS_API_BASE_URL is not set).
// Nothing leaves the phone. Force errors with ?mockError=1 (see ./debug.ts).
// The learner's own data is not here: it lives on the device (../local-store.ts).
import type { RecsImpl } from '../index';
import { ApiError, type Bilingual } from '../types';
import { mock } from './latency';
import { buildRoadmap, COURSES, findCity, listRoleSummaries, searchCityList } from './engine';
import { isComplete, sanitizeAnswers } from '../../config/questions';
import skillsConfig from '../../config/skills.config.json';

export const mockRecs: RecsImpl = {
  getSkillsConfig: () => mock(() => skillsConfig),
  searchCities: (q) => mock(() => searchCityList(q)),
  getCity: (id) =>
    mock(() => {
      const c = findCity(id);
      return c ? { id: c.id, name: c.name, state: c.state } : null;
    }),
  listRoles: () => mock(() => listRoleSummaries()),
  getRoadmap: (answers, roleId) =>
    mock(() => {
      if (!isComplete(answers)) throw new ApiError('validation');
      return buildRoadmap(sanitizeAnswers(answers), roleId);
    }),
  getCourseTitles: (ids) =>
    mock(() => {
      const out: Record<string, Bilingual> = {};
      for (const c of COURSES) if (ids.includes(c.id)) out[c.id] = c.title;
      return out;
    }),
};
