// Small typed fetch client for the real back end: JSON in/out, bearer token, timeout,
// and every failure turned into an ApiError with a code the UI knows how to explain.
import { ApiError, type ApiErrorCode } from './types';
import { getToken } from './token';

const BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');
const TIMEOUT_MS = 15000;

export function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  return requestTo<T>(BASE, method, path, body);
}

/**
 * Same as `request`, against any base URL. `auth: false` leaves out the session token
 * (hybrid mode: the recommendation back end has no accounts, the token belongs to the mock).
 */
export async function requestTo<T>(base: string, method: string, path: string, body?: unknown, opts: { auth?: boolean } = {}): Promise<T> {
  if (typeof navigator !== 'undefined' && !navigator.onLine) throw new ApiError('offline');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const token = opts.auth === false ? null : getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(base + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: ctrl.signal,
    });
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw new ApiError('timeout');
    throw new ApiError(navigator.onLine ? 'server' : 'offline');
  } finally {
    clearTimeout(timer);
  }

  if (res.status === 204) return undefined as T;
  // Error bodies are expected as { "code": ApiErrorCode, "message"?: string }.
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const code: ApiErrorCode =
      (data && typeof data.code === 'string' && (data.code as ApiErrorCode)) ||
      (res.status === 401 ? 'unauthorized' : res.status === 404 ? 'not_found' : res.status === 400 || res.status === 422 ? 'validation' : 'server');
    throw new ApiError(code, data?.message);
  }
  return data as T;
}
