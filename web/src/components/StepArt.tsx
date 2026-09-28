// Decorative line drawings for the four "How it works" cards. Inline SVG, no image files.
// Stroke/fill defaults sit on the <svg>; short classes (styles/global.css, "Step art") set fills.
// Entrance motion runs under `.steps.is-in` (useReveal); idle loops pause while `.steps` lacks [data-live].
// Every element's resting style is its final state, so with animations off the drawing is complete.
import type { CSSProperties, ReactNode } from 'react';

type Step = 'answer' | 'roadmap' | 'learn' | 'job';
const k = (n: number) => ({ '--k': n }) as CSSProperties;
/** 4-point sparkle centred on x,y with radius s. */
const spark = (x: number, y: number, s: number) =>
  `M${x} ${y - s}Q${x} ${y} ${x + s} ${y}Q${x} ${y} ${x} ${y + s}Q${x} ${y} ${x - s} ${y}Q${x} ${y} ${x} ${y - s}Z`;
const PATH = 'M22 120C44 120 46 100 66 100S96 112 116 104 128 72 140 66 158 50 164 44';
const PIN = 'M0 0C-5-6-8-9-8-13a8 8 0 0 1 16 0c0 4-3 7-8 13Z';

const scenes: Record<Step, ReactNode> = {
  answer: (
    <>
      <rect className="w" x="64" y="10" width="72" height="124" rx="12" />
      <path d="M92 19h16" />
      {[40, 66, 92].map((y, i) => (
        <g key={y} transform={`translate(0 ${y})`}>
          <circle className="g" cx="81" r="8" />
          <path strokeWidth="1.5" d="M78.6-2.2a2.5 2.5 0 1 1 3.3 2.4c-.8.3-.9.8-.9 1.6M81 3.8v.1" />
          <path d="M95-3h29" />
          <path className="l" d="M95 3h19" />
          <g className="sa-tick" style={k(i)}>
            <circle className="o n" cx="81" r="8.5" />
            <path stroke="#fff" d="M77.4 0l2.6 2.6 4.8-5" />
          </g>
        </g>
      ))}
      <rect className="k n" x="82" y="114" width="36" height="9" rx="4.5" />
      <g className="sa-bob">
        <path className="w" d="M132 14h40a8 8 0 0 1 8 8v12a8 8 0 0 1-8 8h-28l-9 7v-7h-3a8 8 0 0 1-8-8V22a8 8 0 0 1 8-8Z" />
        <circle className="o n" cx="140" cy="28" r="2.4" />
        <circle className="o n" cx="152" cy="28" r="2.4" />
        <circle className="o n" cx="164" cy="28" r="2.4" />
      </g>
      <path className="p n" d={spark(38, 44, 7)} />
    </>
  ),
  roadmap: (
    <>
      <path className="l" d="M8 128h14v-20h12v10h10V92h16v36h10v-18h12v18h14v-28h12v28h14v-14h14v14h26" />
      <mask id="sa-road">
        <path className="sa-draw" d={PATH} stroke="#fff" strokeWidth="8" pathLength={1} />
      </mask>
      <path d={PATH} strokeWidth="2.5" strokeDasharray="0.1 7" mask="url(#sa-road)" />
      <circle className="k n" cx="22" cy="120" r="4.5" />
      {[[66, 100], [116, 104], [140, 66]].map(([x, y], i) => (
        <g key={x} transform={`translate(${x} ${y})`}>
          <g className="sa-pin" style={k(i)}>
            <path className={i === 2 ? 'o' : 'w'} d={PIN} />
            <circle className={i === 2 ? 'w n' : 'k n'} cy="-13" r="3" />
          </g>
        </g>
      ))}
      <path d="M164 46V10" />
      <path className="o sa-flag" d="M164 11l24 7-24 8Z" />
    </>
  ),
  learn: (
    <>
      <rect className="w" x="42" y="16" width="116" height="78" rx="7" />
      <rect className="g n" x="50" y="24" width="100" height="50" rx="4" />
      <circle className="sa-ring" cx="100" cy="49" r="13" stroke="#2F6BFF" />
      <circle className="o n" cx="100" cy="49" r="13" />
      <path className="w n" d="M96 43v12l10-6Z" />
      <rect className="g n" x="50" y="82" width="100" height="5" rx="2.5" />
      <rect className="o n sa-bar" x="50" y="82" width="70" height="5" rx="2.5" />
      <circle className="k n sa-knob" cx="120" cy="84.5" r="4" />
      <path className="g" d="M28 94h144l-9 11H37Z" />
      <path className="w" d="M16 114q15-7 30 0v22q-15-7-30 0ZM46 114q15-7 30 0v22q-15-7-30 0Z" />
      <path className="l" d="M22 121q9-3 18 0M22 128q9-3 18 0M52 121q9-3 18 0" />
      <g transform="rotate(-10 164 16)">
        <path className="k" d="M144 6h28l9 10-9 10h-28Z" />
        <text className="sa-t" x="159" y="20.5">₹0</text>
      </g>
    </>
  ),
  job: (
    <>
      <path stroke="#2F6BFF" strokeWidth="2.5" d="M82 0l14 18M118 0l-14 18" />
      <rect className="w" x="18" y="98" width="40" height="28" rx="5" />
      <path d="M31 98v-5a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v5M18 110h40" />
      <rect className="w" x="64" y="22" width="72" height="104" rx="10" />
      <rect className="k n" x="91" y="14" width="18" height="10" rx="2" />
      <circle className="g" cx="100" cy="54" r="11" />
      <path className="g" d="M82 85a18 16 0 0 1 36 0Z" />
      <path d="M80 98h40" />
      <path className="l" d="M86 108h28" />
      <g transform="translate(136 108)">
        <g className="sa-stamp">
          <circle className="o" r="15" />
          <circle r="11" stroke="#fff" strokeWidth="1.25" strokeDasharray="2 2.6" />
          <path stroke="#fff" strokeWidth="2.5" d="M-5.5 0l3.5 3.5L6-4.5" />
        </g>
      </g>
      <path className="p n sa-tw" d={spark(162, 36, 8)} />
      <path className="k n sa-tw" style={k(1)} d={spark(40, 58, 5)} />
      <path className="o n sa-tw" style={k(2)} d={spark(170, 74, 4.5)} />
    </>
  ),
};

export function StepArt({ step }: { step: Step }) {
  return (
    <svg
      className="sa" viewBox="0 0 200 140" aria-hidden="true" focusable="false"
      fill="none" stroke="#0B1220" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round"
    >
      <circle className="g n" cx="100" cy="72" r="60" />
      {scenes[step]}
    </svg>
  );
}
