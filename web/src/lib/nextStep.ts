import type { Answers, Profile } from '../api/types';
import { firstUnanswered } from '../config/questions';

/** Where to send someone right after they log in or create an account. */
export function nextStepFor(profile: Profile, answers: Answers): string {
  if (profile.consentStatus === 'required') return '/consent';
  const q = firstUnanswered(answers);
  return q ? `/onboarding/${q.id}` : '/roadmap';
}
