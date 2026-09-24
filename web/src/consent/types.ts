import type { ConsentStatus } from '../api/types';

/**
 * Parent-consent verification, isolated behind one interface so the verification method
 * (SMS link, OTP to parent, DigiLocker, in-person at a centre…) can change without touching screens.
 * See README "Swapping the parent-consent method".
 */
export interface ConsentProvider {
  /** Start verification with the parent's phone. Returns the new status (normally 'pending'). */
  requestConsent(parentPhone: string): Promise<ConsentStatus>;
  /** Current status for the logged-in student. Polled while waiting. */
  getStatus(): Promise<ConsentStatus>;
  /** Withdraw the request (e.g. wrong number). Status goes back to 'required'. */
  cancel(): Promise<void>;
  /** DEMO ONLY — present on the mock provider so testers can play the parent's part. */
  simulateApproval?(): Promise<void>;
}
