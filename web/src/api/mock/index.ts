// In-browser stand-in for the recommendation back end (used when VITE_RECS_API_BASE_URL is not set).
// Nothing leaves the phone. Force errors with ?mockError=1 (see ./debug.ts).
// The learner's own data is not here: it lives on the device (../local-store.ts).
import type { RecsImpl } from '../index';
import { ApiError, type Bilingual } from '../types';
import { mock } from './latency';
import { buildRoadmap, findCity, listRoleSummaries, searchCityList } from './engine';
import { coursesForField, jobCities, jobsForRole, listFields, listJobs } from './catalog';
import { isComplete, sanitizeAnswers } from '../../config/questions';
import { isSkillComplete, sanitizeSkillAnswers } from '../../config/skill-questions';
import { ALL_COURSES, buildSkillRoadmap, skillCatalog } from './skills';
import type { SkillAnswers } from '../types';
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
      const r = buildRoadmap(sanitizeAnswers(answers), roleId);
      r.roles = r.roles.map((role) => ({ ...role, ...jobsForRole(role.roleId, answers.cityId) }));
      return r;
    }),
  getCourseTitles: (ids) =>
    mock(() => {
      const out: Record<string, Bilingual> = {};
      for (const c of ALL_COURSES) if (ids.includes(c.id)) out[c.id] = c.title;
      return out;
    }),
  getFields: () => mock(listFields),
  getFieldCourses: (fieldId, filters) => mock(() => coursesForField(fieldId, filters)),
  getJobs: (q) => mock(() => listJobs(q)),
  getJobCities: () => mock(jobCities),
  getStats: () =>
    mock(() => {
      const cities = jobCities();
      return {
        courses: ALL_COURSES.length,
        freeCourses: ALL_COURSES.filter((c) => c.costInr === 0).length,
        paidCourses: ALL_COURSES.filter((c) => c.costInr > 0).length,
        hindiCourses: ALL_COURSES.filter((c) => c.languages.includes('hi')).length,
        skills: skillCatalog().groups.reduce((n, g) => n + g.skills.length, 0),
        roles: listRoleSummaries().length,
        fields: listFields().length,
        jobCities: cities.length,
        jobPosts: cities.reduce((n, c) => n + c.count, 0),
      };
    }),
  getSkillCatalog: () => mock(skillCatalog),
  getSkillRoadmap: (skillId, answers) =>
    mock(() => {
      if (!isSkillComplete(answers)) throw new ApiError('validation');
      return buildSkillRoadmap(skillId, sanitizeSkillAnswers(answers) as Required<SkillAnswers>);
    }),
};
