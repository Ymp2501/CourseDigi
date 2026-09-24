import { ApiError } from '../types';
import { mockErrorMode } from './debug';

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Wraps a mock handler: 300–700 ms fake latency, real offline detection, forced errors. */
export async function mock<T>(handler: () => T): Promise<T> {
  if (!navigator.onLine) throw new ApiError('offline');
  await sleep(300 + Math.random() * 400);
  const forced = mockErrorMode();
  if (forced === 'timeout') {
    await sleep(1500);
    throw new ApiError('timeout');
  }
  if (forced) throw new ApiError(forced);
  if (!navigator.onLine) throw new ApiError('offline');
  const out = handler();
  // Deep copy so callers can't mutate the "database" by accident (JSON: works on old browsers).
  return out === undefined ? out : (JSON.parse(JSON.stringify(out)) as T);
}
