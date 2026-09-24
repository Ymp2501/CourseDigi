// Small typed fetch client for the recommendation back end: JSON in/out, timeout, and every
// failure turned into an ApiError with a code the UI knows how to explain.
// No auth header, no cookies: there are no accounts.
import { ApiError, type ApiErrorCode } from './types';

const TIMEOUT_MS = 15000;

export async function requestTo<T>(base: string, method: string, path: string, body?: unknown): Promise<T> {
  if (typeof navigator !== 'undefined' && !navigator.onLine) throw new ApiError('offline');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  let res: Response;
  try {
    res = await fetch(base + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: ctrl.signal,
      credentials: 'omit',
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
      (res.status === 404 ? 'not_found' : res.status === 400 || res.status === 422 ? 'validation' : 'server');
    throw new ApiError(code, data?.message);
  }
  return data as T;
}
