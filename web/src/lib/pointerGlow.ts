// Site-wide cursor glow (styles: "Cursor glow"). Writes the pointer position to --gx / --gy on <html>; CSS paints
// a soft radial glow at that point on the page background and on each landing band, underneath every card, so it
// never covers card text. Mouse / trackpad only (no cursor on touch screens) and off under reduced motion.
import { reducedMotion } from './useReveal';

export function startPointerGlow(): void {
  if (typeof window === 'undefined' || reducedMotion()) return;
  if (!matchMedia('(hover: hover) and (pointer: fine)').matches) return;
  const root = document.documentElement;
  let raf = 0, x = 0, y = 0;
  const paint = () => {
    raf = 0;
    root.style.setProperty('--gx', `${x}px`);
    root.style.setProperty('--gy', `${y}px`);
  };
  addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse' && e.pointerType !== 'pen') return;
    x = e.clientX;
    y = e.clientY;
    root.setAttribute('data-glow', '');
    if (!raf) raf = requestAnimationFrame(paint);
  }, { passive: true });
  document.addEventListener('pointerleave', () => root.removeAttribute('data-glow'));
  addEventListener('blur', () => root.removeAttribute('data-glow'));
}
