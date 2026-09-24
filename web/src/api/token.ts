import { readStore, writeStore } from '../lib/storage';

// Session token lives in sessionStorage (gone when the tab closes). Not in localStorage — privacy rule.
const KEY = 'cd.session';
export const getToken = () => readStore('session', KEY);
export const setToken = (t: string | null) => writeStore('session', KEY, t);
