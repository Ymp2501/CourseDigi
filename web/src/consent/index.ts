// Picks the consent provider. To use a different verification method, write another
// ConsentProvider and return it here (see README). Loaded lazily with the consent screen.
import { isMockApi } from '../api';
import type { ConsentProvider } from './types';

export type { ConsentProvider } from './types';

export function getConsentProvider(): Promise<ConsentProvider> {
  return isMockApi
    ? import('./mockProvider').then((m) => m.mockConsentProvider)
    : import('./httpProvider').then((m) => m.httpConsentProvider);
}
