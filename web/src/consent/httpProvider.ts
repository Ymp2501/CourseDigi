// Real provider: the back end owns the verification method; the web app only starts it,
// polls the status and can cancel. Endpoints are listed in README.
import type { ConsentProvider } from './types';
import type { ConsentStatus } from '../api/types';
import { request } from '../api/http';

export const httpConsentProvider: ConsentProvider = {
  requestConsent: async (parentPhone) => (await request<{ status: ConsentStatus }>('POST', '/consent', { parentPhone })).status,
  getStatus: async () => (await request<{ status: ConsentStatus }>('GET', '/consent')).status,
  cancel: () => request('DELETE', '/consent'),
};
