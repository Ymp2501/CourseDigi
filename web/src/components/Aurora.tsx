// The dark sections' background (styles: "Aurora"): a slowly shifting midnight / electric-blue / cyan mesh,
// faint light rays and animated film grain — all CSS gradients on a few layers that only move with
// transform (compositor-friendly). Plus a soft glow that follows the pointer or a finger on the parent section.
//   - Everything is aria-hidden and pointer-events: none.
//   - Animations run only while the section is on screen ([data-live] via IntersectionObserver).
//   - Reduced motion: no drift, no grain flicker, no glow following — a still picture.
import { useEffect, useRef } from 'react';
import { reducedMotion } from '../lib/useReveal';

interface Props {
  /** 'hero' = full mesh (landing); 'band' = lighter version for page tops; 'panel' = rays + grain only. */
  kind?: 'hero' | 'band' | 'panel';
  /** Glow follows the pointer / touch on the parent element. */
  follow?: boolean;
}

export function Aurora({ kind = 'band', follow = true }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    const host = el?.parentElement;
    if (!el || !host || reducedMotion() || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(([e]) => el.toggleAttribute('data-live', e.isIntersecting));
    io.observe(host);
    if (!follow) return () => io.disconnect();

    const glow = el.querySelector<HTMLElement>('.aur__glow')!;
    let raf = 0, tx = 0, ty = 0, x = 0, y = 0, w = 0, h = 0;
    const frame = () => {
      x += (tx - x) * 0.12;
      y += (ty - y) * 0.12;
      glow.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`;
      raf = Math.abs(tx - x) + Math.abs(ty - y) > 0.5 ? requestAnimationFrame(frame) : 0;
    };
    const move = (e: PointerEvent) => {
      const r = host.getBoundingClientRect();
      w = r.width;
      h = r.height;
      // offsets from the glow's resting point (70% / 35% of the section)
      tx = e.clientX - r.left - w * 0.7;
      ty = e.clientY - r.top - h * 0.35;
      el.setAttribute('data-hover', '');
      if (!raf) raf = requestAnimationFrame(frame);
    };
    const leave = () => {
      el.removeAttribute('data-hover');
      tx = 0;
      ty = 0;
      if (!raf) raf = requestAnimationFrame(frame);
    };
    host.addEventListener('pointermove', move, { passive: true });
    host.addEventListener('pointerdown', move, { passive: true });
    host.addEventListener('pointerleave', leave);
    return () => {
      io.disconnect();
      cancelAnimationFrame(raf);
      host.removeEventListener('pointermove', move);
      host.removeEventListener('pointerdown', move);
      host.removeEventListener('pointerleave', leave);
    };
  }, [follow]);

  return (
    <div ref={ref} className={`aur aur--${kind}`} aria-hidden="true">
      {kind !== 'panel' && <span className="aur__mesh" data-px="" />}
      {kind === 'hero' && <span className="aur__mesh aur__mesh--2" />}
      <span className="aur__rays" />
      <span className="aur__grain" />
      {follow && <span className="aur__glow" />}
    </div>
  );
}
