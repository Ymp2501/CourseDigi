// In-browser mock of the CourseDigi API. Used when VITE_API_BASE_URL is not set.
// Demo tips: OTP is always 123456; force errors with ?mockError=1 (see ./debug.ts).
import type { ApiImpl } from '../index';
import { ApiError, type CourseProgress, type ProgressData } from '../types';
import { getToken, setToken } from '../token';
import { mock } from './latency';
import { currentAccount, findByContact, randomId, requireFullAccount, toProfile, withDb, isGuestAccount } from './db';
import { buildRoadmap, COURSES, findCity, listRoleSummaries, searchCityList } from './engine';
import { isMinor, ageFromYear, MIN_AGE, MAX_AGE } from '../../lib/age';
import { isHttpUrl, normaliseContact } from '../../lib/validate';
import { isComplete, sanitizeAnswers } from '../../config/questions';
import skillsConfig from '../../config/skills.config.json';

export const DEMO_OTP = '123456';

function upsertCourse(p: ProgressData, courseId: string): CourseProgress {
  let c = p.courses.find((x) => x.courseId === courseId);
  if (!c) {
    c = { courseId, status: 'not_started' };
    p.courses.push(c);
  }
  return c;
}

export const mockApi: ApiImpl = {
  requestOtp: (contact) =>
    mock(() => {
      if (!normaliseContact(contact)) throw new ApiError('validation');
      return { resendAfter: 30 };
    }),

  verifyOtp: (contact, code) =>
    mock(() =>
      withDb((db) => {
        if (code !== DEMO_OTP) throw new ApiError('invalid_otp');
        const verificationToken = randomId('v');
        db.verifications[verificationToken] = contact;
        const existing = findByContact(db, contact);
        if (!existing) return { verificationToken, existingAccount: false };
        const sessionToken = randomId('s');
        db.sessions[sessionToken] = existing.id;
        return { verificationToken, existingAccount: true, sessionToken };
      }),
    ),

  createAccount: ({ verificationToken, yearOfBirth }) =>
    mock(() =>
      withDb((db) => {
        const contact = db.verifications[verificationToken];
        if (!contact) throw new ApiError('otp_expired');
        const age = ageFromYear(yearOfBirth);
        if (age < MIN_AGE || age > MAX_AGE) throw new ApiError('validation');
        const acc = findByContact(db, contact) ?? {
          id: randomId('u'),
          contact,
          yearOfBirth,
          consentStatus: isMinor(yearOfBirth) ? ('required' as const) : ('not_needed' as const),
          answers: {},
          remindersOn: true,
          createdAt: new Date().toISOString(),
          progress: { courses: [] },
        };
        db.accounts[acc.id] = acc;
        delete db.verifications[verificationToken];
        const sessionToken = randomId('s');
        db.sessions[sessionToken] = acc.id;
        return { sessionToken, profile: toProfile(acc) };
      }),
    ),

  logout: () =>
    mock(() => {
      withDb((db) => {
        const t = getToken();
        if (t) delete db.sessions[t];
      });
      setToken(null);
    }),

  getProfile: () => mock(() => withDb((db) => toProfile(currentAccount(db)))),

  saveAnswers: (answers) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        requireFullAccount(acc); // guest mode: answers stay on the device only
        acc.answers = sanitizeAnswers(answers);
        return toProfile(acc);
      }),
    ),

  setReminders: (on) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        acc.remindersOn = on;
        return toProfile(acc);
      }),
    ),

  getAccountData: () =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        const courseTitles = Object.fromEntries(
          acc.progress.courses.map((c) => [c.courseId, COURSES.find((x) => x.id === c.courseId)?.title ?? { hi: c.courseId, en: c.courseId }]),
        );
        return { profile: toProfile(acc), progress: acc.progress, courseTitles };
      }),
    ),

  deleteAccount: () =>
    mock(() => {
      withDb((db) => {
        const acc = currentAccount(db);
        delete db.accounts[acc.id];
        for (const [t, id] of Object.entries(db.sessions)) if (id === acc.id) delete db.sessions[t];
      });
      setToken(null);
    }),

  getSkillsConfig: () => mock(() => skillsConfig),
  searchCities: (q) => mock(() => searchCityList(q)),
  getCity: (id) =>
    mock(() => {
      const c = findCity(id);
      return c ? { id: c.id, name: c.name, state: c.state } : null;
    }),
  listRoles: () => mock(() => listRoleSummaries()),

  getRoadmap: ({ roleId, guestAnswers }) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        const answers = guestAnswers && isGuestAccount(acc) ? guestAnswers : acc.answers;
        if (!isComplete(answers)) throw new ApiError('validation');
        return buildRoadmap(answers, roleId ?? acc.selectedRoleId);
      }),
    ),

  selectRole: (roleId) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        if (!isGuestAccount(acc)) acc.selectedRoleId = roleId;
      }),
    ),

  getProgress: () =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        requireFullAccount(acc);
        return acc.progress;
      }),
    ),

  updateCourseStatus: (courseId, status, stopReason) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        requireFullAccount(acc);
        const c = upsertCourse(acc.progress, courseId);
        c.status = status;
        c.stopReason = status === 'stopped' ? stopReason : undefined;
        return acc.progress;
      }),
    ),

  submitWeeklyCheckin: (courseId, answer, stopReason) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        requireFullAccount(acc);
        const c = upsertCourse(acc.progress, courseId);
        c.status = answer === 'finished' ? 'finished' : answer === 'stopped' ? 'stopped' : 'in_progress';
        c.stopReason = answer === 'stopped' ? stopReason : undefined;
        c.lastCheckinAt = new Date().toISOString();
        return acc.progress;
      }),
    ),

  submitCertificate: (courseId, url) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        requireFullAccount(acc);
        if (!isHttpUrl(url)) throw new ApiError('validation');
        upsertCourse(acc.progress, courseId).certificateUrl = url.trim();
        return acc.progress;
      }),
    ),

  submitOutcome: (outcome) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        requireFullAccount(acc);
        acc.progress.outcome = { ...outcome, submittedAt: new Date().toISOString() };
        return acc.progress.outcome;
      }),
    ),
};
