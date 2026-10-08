// The founder page's 3D desk (scene: lib/desk3d.ts, loaded on demand). A canvas that sticks to the viewport behind the
// letter while the desk scrolls past; the scene's camera follows the scroll so the objects stay put on the "page".
// Until it's ready (or without WebGL) the drawn CSS desk underneath shows instead.
import { useEffect, useRef } from 'react';
import { reducedMotion } from '../lib/useReveal';
import type { DeskHandle } from '../lib/desk3d';

export function Desk3D() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const host = ref.current, deskEl = host?.parentElement;
    if (!host || !deskEl) return;
    let dead = false, handle: DeskHandle | null = null, io: IntersectionObserver | null = null, ro: ResizeObserver | null = null;
    const still = reducedMotion();
    const sync = () => {
      if (!handle) return;
      handle.layout(deskEl.clientWidth, window.innerHeight, deskEl.offsetHeight, -deskEl.getBoundingClientRect().top);
    };
    const onVis = () => handle?.setRunning(document.visibilityState === 'visible' && visible);
    let visible = false;
    import('../lib/desk3d')
      .then(({ createDesk }) => {
        if (dead) return;
        handle = createDesk(host, { still });
        sync();
        deskEl.classList.add('is-3d');
        window.addEventListener('scroll', sync, { passive: true });
        window.addEventListener('resize', sync);
        document.addEventListener('visibilitychange', onVis);
        ro = new ResizeObserver(sync);
        ro.observe(deskEl);
        io = new IntersectionObserver(([e]) => {
          visible = e.isIntersecting;
          onVis();
        });
        io.observe(deskEl);
      })
      .catch(() => {
        /* no WebGL: the CSS desk stays */
      });
    return () => {
      dead = true;
      window.removeEventListener('scroll', sync);
      window.removeEventListener('resize', sync);
      document.removeEventListener('visibilitychange', onVis);
      io?.disconnect();
      ro?.disconnect();
      handle?.dispose();
      deskEl.classList.remove('is-3d');
    };
  }, []);
  return <div ref={ref} className="desk__gl" aria-hidden="true" />;
}
