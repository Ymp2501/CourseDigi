// Every request: credentials 'include' (the HttpOnly session cookie) + the X-CourseDigi-Admin header
// the back end requires on non-GET requests (CSRF defence). Session expiry is reported to App.
import type {
  AuditRow, CourseDetail, CoursePage, DebugResult, DemandResponse, Me, Meta, Overview, UsersSummary, City, Answers,
} from './types';

// Dev: the API runs separately on :8000. Production build served by the back end at /admin/: same origin ('').
const configured = import.meta.env.VITE_ADMIN_API_BASE_URL as string | undefined;
export const API_BASE = (configured ?? (import.meta.env.PROD ? '' : 'http://localhost:8000')).replace(/\/+$/, '');
const PREFIX = '/admin/api';

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public errors: Record<string, string[]> = {},
    public retryAfter?: number,
  ) {
    super(message);
  }
}

let onExpired: (() => void) | null = null;
export function setSessionExpiredHandler(fn: (() => void) | null) {
  onExpired = fn;
}

async function request(method: string, path: string, body?: unknown, opts: { auth?: boolean } = {}): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(API_BASE + PREFIX + path, {
      method,
      credentials: 'include',
      headers: {
        Accept: 'application/json',
        'X-CourseDigi-Admin': '1',
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'offline', `Cannot reach the API at ${API_BASE}. Is the back end running?`);
  }
  if (!res.ok) {
    let data: { code?: string; message?: string; errors?: Record<string, string[]> } = {};
    try {
      data = await res.json();
    } catch {
      /* not JSON */
    }
    const retry = Number(res.headers.get('Retry-After')) || undefined;
    const err = new ApiError(res.status, data.code || 'server', data.message || `HTTP ${res.status}`, data.errors || {}, retry);
    if (res.status === 401 && opts.auth !== false && onExpired) onExpired();
    throw err;
  }
  return res;
}

async function json<T>(method: string, path: string, body?: unknown, opts?: { auth?: boolean }): Promise<T> {
  return (await request(method, path, body, opts)).json() as Promise<T>;
}

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : '';
}

export const api = {
  login: (username: string, password: string) => json<Me>('POST', '/login', { username, password }, { auth: false }),
  logout: () => json<{ ok: boolean }>('POST', '/logout', undefined, { auth: false }),
  me: () => json<Me>('GET', '/me', undefined, { auth: false }),
  meta: () => json<Meta>('GET', '/meta'),
  cities: (q: string) => json<City[]>('GET', `/cities${qs({ q })}`),
  overview: () => json<Overview>('GET', '/overview'),
  courses: (p: Record<string, string | number | undefined>) => json<CoursePage>('GET', `/courses${qs(p)}`),
  course: (id: string) => json<CourseDetail>('GET', `/courses/${encodeURIComponent(id)}`),
  patchCourse: (id: string, patch: Record<string, unknown>) => json<CourseDetail>('PATCH', `/courses/${encodeURIComponent(id)}`, patch),
  deleteOverride: (id: string) => json<{ ok: boolean; note: string }>('DELETE', `/courses/${encodeURIComponent(id)}/override`),
  exportOverrides: async (): Promise<{ text: string; count: number }> => {
    const res = await request('GET', '/overrides/export');
    return { text: await res.text(), count: Number(res.headers.get('X-Course-Count') || 0) };
  },
  publishOverrides: () => json<{ path: string; count: number }>('POST', '/overrides/publish'),
  debug: (answers: Answers, roleId?: string) => json<DebugResult>('POST', '/recommend/debug', { answers, ...(roleId ? { roleId } : {}) }),
  demand: () => json<DemandResponse>('GET', '/demand'),
  usersSummary: () => json<UsersSummary>('GET', '/users/summary'),
  audit: (limit = 200) => json<AuditRow[]>('GET', `/audit${qs({ limit })}`),
};
