// Template motion, kept small: line-by-line headline reveal and a count-up number.
// Both show their final state without JS animation (see useReveal) and under reduced motion.
import { useEffect, useRef } from 'react';
import { reducedMotion } from '../lib/useReveal';

/** Each line slides up inside its own mask (120ms stagger). Put it inside a heading; `shown` starts it. */
export function LineReveal({ text }: { text: string }) {
  return (
    <>
      {text.split('\n').map((line, i) => (
        <span key={i} className="lr">
          <span className="lr__in" style={{ transitionDelay: `${i * 120}ms` }}>{line}</span>
          {/* a real space, so textContent (document.title, screen readers) doesn't run lines together */}
          {' '}
        </span>
      ))}
    </>
  );
}

/** Counts 0 → value once (~1.2s, easeOutCubic) when `shown` turns true. Screen readers get the final value. */
export function CountUp({ value, shown, format }: { value: number; shown: boolean; format(n: number): string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const wasHidden = useRef(!shown);
  useEffect(() => {
    const node = ref.current?.firstChild as Text | null;
    if (!shown || !wasHidden.current || !node || reducedMotion()) return;
    wasHidden.current = false;
    const t0 = performance.now();
    let raf = requestAnimationFrame(function tick(now) {
      const p = Math.min(1, (now - t0) / 1200);
      node.data = format(Math.round(value * (1 - (1 - p) ** 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    });
    return () => {
      cancelAnimationFrame(raf);
      node.data = format(value);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shown]);
  return (
    <>
      <span ref={ref} aria-hidden="true">{format(value)}</span>
      <span className="visually-hidden">{format(value)}</span>
    </>
  );
}
