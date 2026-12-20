/** For search: lower case, NFC, no nukta (so "फ़ोन" matches "फोन"). */
export const normText = (s: string) => s.normalize('NFC').replace(/़/g, '').toLowerCase().trim();
