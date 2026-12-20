/** The built-in mock data (src/api/mock) still uses a few older, broader skill ids. The data copied from shared/
 *  (skill videos, topics, the course index) uses the shared ids, so point the old ids at the matching shared skill. */
const MOCK_ALIASES: Record<string, string> = {
  digital_payments_safety: 'digital_payments',
  excel: 'excel_basic',
  typing: 'typing_english',
  tally: 'tally_prime',
  tally_gst: 'tally_prime',
  wiring: 'electrical_wiring',
  solar: 'solar_installation',
  ms_office: 'ms_word',
  testing_basics: 'manual_testing',
};

/** The shared/ skill id for a skill id from either API (the back end already uses shared ids). */
export const sharedSkillId = (id: string): string => MOCK_ALIASES[id] ?? id;
