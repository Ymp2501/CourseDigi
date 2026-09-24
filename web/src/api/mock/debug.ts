// Mock-only debug switches, so error/offline states can be seen on purpose.
//   ?mockError=server   every mock call fails with a server error   (also ?mockError=1)
//   ?mockError=offline  every mock call fails as if offline
//   ?mockError=timeout  every mock call times out
//   ?mockError=0        back to normal
// Put the query BEFORE the hash, e.g.  http://localhost:4173/?mockError=1#/roadmap
// The flag is kept in sessionStorage for the tab, so it survives navigation.
import { readStore, writeStore } from '../../lib/storage';

const KEY = 'cd.mockError';
export type MockErrorMode = 'server' | 'offline' | 'timeout' | null;

export function applyDebugFlags(): void {
  const v = new URLSearchParams(location.search).get('mockError');
  if (v === null) return;
  writeStore('session', KEY, v === '0' ? null : v === '1' ? 'server' : v);
}

export function mockErrorMode(): MockErrorMode {
  const v = readStore('session', KEY);
  return v === 'server' || v === 'offline' || v === 'timeout' ? v : null;
}
