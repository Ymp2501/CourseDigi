// Scroll- and pointer-linked motion for the landing "Questions → Roadmap → Job" band.
// Writes CSS custom properties / data attributes straight onto the element (no React re-renders);
// everything visual is CSS (styles/global.css, "Pill band"). React never sets `style` or data-* on the
// element, so these writes survive re-renders.
//   --p          0→1 as the band travels up the viewport (one passive scroll listener, rAF-throttled)
//   data-done    set once --p nears 1 (plays the "Job" burst), cleared again well below it
//   data-live    set while on screen, so idle loops pause off-screen
//   --mx/--my    pointer position inside the band (fine pointers only), data-hover while over it
// Reduced motion: final state, no listeners.
import { useEffect, type RefObject } from 'react';
import { reducedMotion } from './useReveal';

export function useJourney(ref: RefObject<HTMLElement>) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const set = (k: string, v: string) => el.style.setProperty(k, v);
    const flag = (k: string, on: boolean) => el.toggleAttribute(k, on);
    if (reducedMotion() || typeof IntersectionObserver === 'undefined') {
      set('--p', '1');
      return;
    }
    let raf = 0;
    let live = false;
    let px = 0;
    let py = 0;
    let moved = false;

    const frame = () => {
      raf = 0;
      const r = el.getBoundingClientRect();
      const vh = innerHeight;
      // 0 when the band's top is at 85% of the viewport, 1 when its bottom reaches 60%.
      const p = Math.min(1, Math.max(0, (vh * 0.85 - r.top) / (vh * 0.25 + r.height)));
      set('--p', p.toFixed(3));
      if (p > 0.97) flag('data-done', true);
      else if (p < 0.6) flag('data-done', false);
      if (moved) {
        moved = false;
        set('--mx', `${Math.round(px - r.left)}px`);
        set('--my', `${Math.round(py - r.top)}px`);
      }
    };
    const kick = () => {
      if (live && !raf) raf = requestAnimationFrame(frame);
    };
    const io = new IntersectionObserver(([e]) => {
      live = e.isIntersecting;
      flag('data-live', live);
      kick();
    });
    io.observe(el);
    addEventListener('scroll', kick, { passive: true });
    addEventListener('resize', kick, { passive: true });

    const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
    const move = (e: PointerEvent) => {
      px = e.clientX;
      py = e.clientY;
      moved = true;
      kick();
    };
    const enter = () => flag('data-hover', true);
    const leave = () => flag('data-hover', false);
    if (fine) {
      el.addEventListener('pointermove', move, { passive: true });
      el.addEventListener('pointerenter', enter);
      el.addEventListener('pointerleave', leave);
    }
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      removeEventListener('scroll', kick);
      removeEventListener('resize', kick);
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerenter', enter);
      el.removeEventListener('pointerleave', leave);
    };
  }, [ref]);
}

/** Sets data-live on the element while it is on screen (idle loops pause without it). */
export function useLive(ref: RefObject<HTMLElement>) {
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === 'undefined' || reducedMotion()) return;
    const io = new IntersectionObserver(([e]) => el.toggleAttribute('data-live', e.isIntersecting));
    io.observe(el);
    return () => io.disconnect();
  }, [ref]);
}
