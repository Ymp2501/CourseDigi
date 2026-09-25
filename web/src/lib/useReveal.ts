// Scroll reveal, once. Returns [ref, shown]. Starts shown (no animation at all) when the browser has no
// IntersectionObserver or the person asked for reduced motion, so content never depends on the animation.
// Focus inside the element also reveals it, so keyboard users never tab into invisible content.
import { useEffect, useRef, useState } from 'react';

export const reducedMotion = () =>
  typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

export function useReveal<T extends HTMLElement = HTMLElement>() {
  const ref = useRef<T>(null);
  const [shown, setShown] = useState(() => typeof IntersectionObserver === 'undefined' || reducedMotion());
  useEffect(() => {
    const el = ref.current;
    if (shown || !el) return;
    const show = () => setShown(true);
    const io = new IntersectionObserver((es) => es.some((e) => e.isIntersecting) && show(), { rootMargin: '0px 0px -8% 0px' });
    io.observe(el);
    el.addEventListener('focusin', show);
    return () => {
      io.disconnect();
      el.removeEventListener('focusin', show);
    };
  }, [shown]);
  return [ref, shown] as const;
}
