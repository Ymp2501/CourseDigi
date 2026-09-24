// Age from year of birth only (we never ask for the full date).
// Someone born in (currentYear - 18) may still be 17 until their birthday; we count them as 18.
// Documented as a known limitation in README.
export const currentYear = () => new Date().getFullYear();
export const ageFromYear = (yob: number) => currentYear() - yob;
export const isMinor = (yob: number) => ageFromYear(yob) < 18;
export const MIN_AGE = 14;
export const MAX_AGE = 80;
