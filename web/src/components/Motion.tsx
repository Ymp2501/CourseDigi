// Template motion, kept small: word-by-word headline reveal, a count-up number and the band's kinetic words.
// All show their final state without JS animation (see lib/scrub.ts, useReveal) and under reduced motion.
import { useEffect, useRef, type CSSProperties } from 'react';
import { reducedMotion } from '../lib/useReveal';

/**
 * Headline that unmasks word by word (driven by the shared scroll engine, lib/scrub.ts: put it inside an element
 * with data-rv="words"). Whole words only — Devanagari is never split into letters, so conjuncts and matras stay
 * intact. "\n" marks a line break used from 40rem up; on phones the words simply wrap.
 */
export function WordReveal({ text }: { text: string }) {
  let i = 0;
  const lines = text.split('\n').map((l) => l.split(/\s+/).filter(Boolean));
  const n = lines.reduce((a, l) => a + l.length, 0);
  return (
    <>
      {lines.map((words, li) => (
        <span key={li} className="wl" style={{ '--n': n } as CSSProperties}>
          {words.map((w, wi) => (
            <span key={wi}>
              <span className="wr"><span className="wr__in" style={{ '--i': i++ } as CSSProperties}>{w}</span></span>
              {/* real spaces, so textContent (document.title, screen readers) keeps the words apart */}
              {' '}
            </span>
          ))}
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

/**
 * Kinetic word for the journey band: letters rise out of a mask as the parent's --w goes 0 → 1 (CSS does the
 * per-letter stagger and easing). `whole` keeps the word in one piece (Devanagari: splitting would break
 * conjuncts and matras) and wipes it in with clip-path instead. Decorative: put it inside aria-hidden.
 */
export function SplitWord({ text, whole }: { text: string; whole?: boolean }) {
  const parts = whole ? [text] : Array.from(text);
  const vars = { '--g': whole ? 0 : 0.5 / Math.max(1, parts.length - 1), '--m': whole ? 1 : 2 } as CSSProperties;
  return (
    <span className={whole ? 'kw kw--w' : 'kw'} style={vars}>
      {parts.map((c, k) => (
        <span key={k} className="kw__c" style={{ '--k': k } as CSSProperties}>{c}</span>
      ))}
    </span>
  );
}
