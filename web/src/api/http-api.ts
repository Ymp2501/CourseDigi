// Real back-end implementation. Endpoint table is in README ("Replacing the mocks").
import type { ApiImpl } from './index';
import { request } from './http';
import { setToken } from './token';

const enc = encodeURIComponent;

export const httpApi: ApiImpl = {
  requestOtp: (contact) => request('POST', '/auth/otp', { contact }),
  verifyOtp: (contact, code) => request('POST', '/auth/otp/verify', { contact, code }),
  createAccount: (input) => request('POST', '/accounts', input),
  logout: async () => {
    await request('POST', '/auth/logout').finally(() => setToken(null));
  },
  getProfile: () => request('GET', '/me'),
  saveAnswers: (answers) => request('PUT', '/me/answers', { answers }),
  setReminders: (on) => request('PUT', '/me/reminders', { on }),
  getAccountData: () => request('GET', '/me/export'),
  deleteAccount: () => request('DELETE', '/me'),
  getSkillsConfig: () => request('GET', '/config/skills'),
  searchCities: (q) => request('GET', `/cities?q=${enc(q)}`),
  getCity: (id) => request('GET', `/cities/${enc(id)}`),
  listRoles: () => request('GET', '/roles'),
  getRoadmap: ({ roleId, guestAnswers }) =>
    guestAnswers
      ? request('POST', '/roadmap/preview', { answers: guestAnswers, roleId })
      : request('GET', `/roadmap${roleId ? `?roleId=${enc(roleId)}` : ''}`),
  selectRole: (roleId) => request('PUT', '/me/selected-role', { roleId }),
  getProgress: () => request('GET', '/progress'),
  updateCourseStatus: (id, status, stopReason) => request('PUT', `/progress/courses/${enc(id)}`, { status, stopReason }),
  submitWeeklyCheckin: (id, answer, stopReason) => request('POST', `/progress/courses/${enc(id)}/checkins`, { answer, stopReason }),
  submitCertificate: (id, url) => request('PUT', `/progress/courses/${enc(id)}/certificate`, { url }),
  submitOutcome: (outcome) => request('POST', '/outcome', outcome),
};
