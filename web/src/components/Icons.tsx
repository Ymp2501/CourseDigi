// Inline SVG icons (1em, currentColor). Decorative by default: aria-hidden.
import type { SVGProps } from 'react';

type P = SVGProps<SVGSVGElement>;
const base = { width: '1em', height: '1em', 'aria-hidden': true, focusable: false } as const;
const stroke = { fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' } as const;

export const Spark = (p: P) => (
  <svg viewBox="0 0 48 48" {...base} {...p}>
    <path fill="currentColor" d="M24 2c2.2 13.8 7.9 19.6 22 22-14.1 2.4-19.8 8.2-22 22-2.2-13.8-7.9-19.6-22-22 14.1-2.4 19.8-8.2 22-22Z" />
  </svg>
);
export const ArrowRight = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M5 12h14M13 6l6 6-6 6" /></svg>
);
export const ArrowLeft = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M19 12H5M11 6l-6 6 6 6" /></svg>
);
export const ArrowUpRight = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M7 17 17 7M8 7h9v9" /></svg>
);
export const X = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M4 4l16 16M20 4 4 20" /></svg>
);
export const Menu = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M4 6h16M4 12h16M4 18h16" /></svg>
);
export const Globe = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} strokeWidth={1.5} {...p}>
    <circle cx="12" cy="12" r="9.25" />
    <path d="M12 2.75c2.6 2.3 4 5.8 4 9.25s-1.4 6.95-4 9.25c-2.6-2.3-4-5.8-4-9.25s1.4-6.95 4-9.25zM2.75 12h18.5" />
  </svg>
);
export const CircleDot = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...p}>
    <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth={2} />
    <circle cx="12" cy="12" r="3.5" fill="currentColor" />
  </svg>
);
export const Check = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} strokeWidth={2.5} {...p}><path d="M5 12.5l4.5 4.5L19 7" /></svg>
);
export const Shield = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M12 3 4.5 6v5.5c0 4.6 3.1 8.2 7.5 9.5 4.4-1.3 7.5-4.9 7.5-9.5V6L12 3Z" /><path d="M12 8v4.5M12 16v.1" /></svg>
);
export const Phone = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><rect x="7" y="2.75" width="10" height="18.5" rx="2" /><path d="M11 18h2" /></svg>
);
export const Monitor = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><rect x="3" y="4" width="18" height="12" rx="1.5" /><path d="M9 20h6M12 16v4" /></svg>
);
export const ChevronDown = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="m6 9 6 6 6-6" /></svg>
);
