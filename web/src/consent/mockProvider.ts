// MOCK consent provider: pretends an SMS went to the parent. Nothing is actually sent.
// Approval only happens when a tester presses the clearly-labelled demo button.
import type { ConsentProvider } from './types';
import { ApiError } from '../api/types';
import { mock } from '../api/mock/latency';
import { currentAccount, withDb } from '../api/mock/db';
import { normalisePhone } from '../lib/validate';

export const mockConsentProvider: ConsentProvider = {
  requestConsent: (parentPhone) =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        const phone = normalisePhone(parentPhone);
        if (!phone || (acc.contact.kind === 'phone' && acc.contact.value === phone)) throw new ApiError('validation');
        acc.parentPhone = phone;
        acc.consentStatus = 'pending';
        return acc.consentStatus;
      }),
    ),
  getStatus: () => mock(() => withDb((db) => currentAccount(db).consentStatus)),
  cancel: () =>
    mock(() =>
      withDb((db) => {
        const acc = currentAccount(db);
        acc.parentPhone = undefined;
        acc.consentStatus = 'required';
      }),
    ),
  simulateApproval: () =>
    mock(() =>
      withDb((db) => {
        currentAccount(db).consentStatus = 'approved';
      }),
    ),
};
