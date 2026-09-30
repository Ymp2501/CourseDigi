// Screen chunks can fail to load for two reasons: a patchy mobile network, or a new release
// (the open tab asks for an old file name that no longer exists). Retry a couple of times,
// then reload the page once so the browser picks up the current release.
import { lazy, type ComponentType } from 'react';

const RELOAD_KEY = 'cd.chunkReloadAt';

export function isChunkError(e: unknown): boolean {
  const msg = e instanceof Error ? `${e.name} ${e.message}` : String(e);
  return /dynamically imported module|Importing a module script failed|error loading dynamically|ChunkLoadError|Failed to fetch|is not a valid JavaScript MIME type/i.test(msg);
}

/** Reload once per minute at most, so a truly offline user doesn't loop. Returns true if it reloaded. */
export function reloadForNewRelease(): boolean {
  try {
    const last = Number(sessionStorage.getItem(RELOAD_KEY) || 0);
    if (Date.now() - last < 60_000) return false;
    sessionStorage.setItem(RELOAD_KEY, String(Date.now()));
  } catch {
    return false; // storage blocked: don't risk a reload loop
  }
  location.reload();
  return true;
}

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export function lazyRetry<T extends ComponentType<any>>(load: () => Promise<{ default: T }>) {
  return lazy(async () => {
    for (let i = 0; ; i++) {
      try {
        return await load();
      } catch (e) {
        if (i >= 2 || !isChunkError(e)) {
          if (isChunkError(e) && reloadForNewRelease()) return new Promise<never>(() => {}); // page is reloading
          throw e;
        }
        await wait(800 * (i + 1));
      }
    }
  });
}

/** Vite fires this when a preloaded dependency of a chunk fails. */
export function watchPreloadErrors() {
  window.addEventListener('vite:preloadError', (event) => {
    if (reloadForNewRelease()) event.preventDefault();
  });
}
