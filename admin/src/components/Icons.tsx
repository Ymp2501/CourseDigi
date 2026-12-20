// Inline SVG icons (1em, currentColor), same drawing style as web/src/components/Icons.tsx.
// Decorative: aria-hidden, so button / link names stay exactly their visible text.
import { useId, type SVGProps } from 'react';

type P = SVGProps<SVGSVGElement>;
const base = { width: '1em', height: '1em', 'aria-hidden': true, focusable: false } as const;
const stroke = { fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' } as const;

export const Spark = (p: P) => (
  <svg viewBox="0 0 48 48" {...base} {...p}>
    <path fill="currentColor" d="M24 2c2.2 13.8 7.9 19.6 22 22-14.1 2.4-19.8 8.2-22 22-2.2-13.8-7.9-19.6-22-22 14.1-2.4 19.8-8.2 22-22Z" />
  </svg>
);
/** The Raasta logo: a hand pointing the way ("raasta dikhana"). One colour (currentColor); the cuts between the
 * fingers, thumb and cuff are a mask, so it works on any background. Same drawing as docs/brand/raasta-hand.svg. */
export function RaastaHand(p: P) {
  const id = `rh${useId().replace(/:/g, '')}`;
  return (
    <svg viewBox="0 0 48 48" {...base} {...p}>
      <mask id={id}>
        <g fill="#fff">
          <rect x="3.5" y="17.2" width="7" height="17.6" rx="1.6" />
          <rect x="9" y="14.6" width="17" height="22.6" rx="6.4" />
          <rect x="21" y="14.6" width="23.5" height="7.2" rx="3.6" />
          <rect x="21" y="21.6" width="11.4" height="5.6" rx="2.8" />
          <rect x="21" y="26.6" width="10.6" height="5.6" rx="2.8" />
          <rect x="20" y="31.6" width="9.4" height="5.6" rx="2.8" />
        </g>
        <g fill="none" stroke="#000" strokeWidth="1.5" strokeLinecap="round">
          <path d="M10.2 16.6V35.4" />
          <path d="M23.4 21.9H32.2M23.2 26.9H31.4M22.4 31.9H29.4" />
          <path d="M10.2 27.4C11.2 21.4 17.2 18.6 24.4 19.6" />
        </g>
      </mask>
      <rect width="48" height="48" fill="currentColor" mask={`url(#${id})`} />
    </svg>
  );
}
export const ArrowRight = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M5 12h14M13 6l6 6-6 6" /></svg>
);
export const Download = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M12 4v11M7 10l5 5 5-5M5 20h14" /></svg>
);
export const Refresh = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7" /></svg>
);
export const LogOut = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 8l-4 4 4 4M6 12h10" /></svg>
);

// Nav glyphs
export const Grid = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><rect x="4" y="4" width="7" height="7" rx="2" /><rect x="13" y="4" width="7" height="7" rx="2" /><rect x="4" y="13" width="7" height="7" rx="2" /><rect x="13" y="13" width="7" height="7" rx="2" /></svg>
);
export const Book = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H12v16H5.5A1.5 1.5 0 0 1 4 18.5zM12 4h6.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H12" /></svg>
);
export const Flask = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M9 3h6M10 3v6l-5.5 9.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3M7.5 15h9" /></svg>
);
export const Chart = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M4 20h16M7 16v-5M12 16V6M17 16v-8" /></svg>
);
export const People = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14.5a6.5 6.5 0 0 1 3.5 5.5" /></svg>
);
export const Shield = (p: P) => (
  <svg viewBox="0 0 24 24" {...base} {...stroke} {...p}><path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6z" /><path d="M9 12l2 2 4-4" /></svg>
);
