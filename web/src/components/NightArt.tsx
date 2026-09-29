// Small night-city illustrations (inline SVG, decorative): a shared skyline on a cyan horizon, plus one motif per
// field group (electric pole, sewing machine, computer, first aid, blackboard, shop counter), a moon for empty
// states and a signpost for "page not found". One palette for all (CSS .na-*); each motif is well under 1.5 KB.

export type Motif = 'pole' | 'sewing' | 'computer' | 'aid' | 'board' | 'shop' | 'moon' | 'lost';

/** Field id → motif (ids from shared/taxonomy/roles.yaml; unknown ids get the plain skyline + moon). */
export function fieldMotif(id: string): Motif {
  if (/electric|electronic|telecom|solar|power/.test(id)) return 'pole';
  if (/apparel|textile|tailor|fashion|garment|beauty/.test(id)) return 'sewing';
  if (/health|pharma|care|medic|nurs/.test(id)) return 'aid';
  if (/educat|teach|tutor/.test(id)) return 'board';
  if (/retail|sales|bfsi|account|bank|shop|logistic|hospitality|food|tourism/.test(id)) return 'shop';
  if (/it_|software|data|computer|bpo|digital|office|customer/.test(id)) return 'computer';
  return 'moon';
}

const MOTIF: Record<Motif, JSX.Element> = {
  pole: (
    <g>
      <path className="na-l" d="M84 78V18M74 26h20M76 34h16M84 18 74 26M84 18l10 8" />
      <path className="na-c" d="M94 26q14 8 26 5M74 26Q52 38 30 30M92 34q12 6 28 4" />
      <circle className="na-m na-tw" cx="94" cy="24" r="2.4" />
    </g>
  ),
  sewing: (
    <g>
      <path className="na-f" d="M56 76V54q0-10 10-10h30q8 0 8 8v24z" />
      <path className="na-l" d="M56 76V54q0-10 10-10h30q8 0 8 8v24zM48 76h64M96 58v10M62 44v-6h12v6" />
      <path className="na-c" d="M96 68v4" />
      <rect className="na-m" x="64" y="30" width="8" height="8" rx="1.5" />
    </g>
  ),
  computer: (
    <g>
      <rect className="na-f" x="58" y="34" width="46" height="30" rx="3" />
      <rect className="na-l" x="58" y="34" width="46" height="30" rx="3" />
      <path className="na-m" d="M64 42h20v3H64zM64 49h30v3H64zM64 56h14v3H64z" />
      <path className="na-l" d="M81 64v8M72 76h18" />
    </g>
  ),
  aid: (
    <g>
      <rect className="na-f" x="62" y="30" width="40" height="44" rx="4" />
      <rect className="na-l" x="62" y="30" width="40" height="44" rx="4" />
      <path className="na-m" d="M78 40h8v8h8v8h-8v8h-8v-8h-8v-8h8z" />
    </g>
  ),
  board: (
    <g>
      <rect className="na-f" x="54" y="28" width="54" height="34" rx="2" />
      <rect className="na-l" x="54" y="28" width="54" height="34" rx="2" />
      <path className="na-c" d="M61 38h22M61 45h34M61 52h16" />
      <path className="na-l" d="M62 62l-6 14M100 62l6 14" />
      <path className="na-m" d="M88 56h12v3H88z" />
    </g>
  ),
  shop: (
    <g>
      <path className="na-f" d="M56 44h52v32H56z" />
      <path className="na-m" d="M54 34h56l-4 10H58z" />
      <path className="na-l" d="M56 44h52v32H56zM56 58h52M66 34l-2 10M82 34v10M98 34l2 10" />
      <rect className="na-m na-tw" x="62" y="48" width="10" height="7" rx="1" />
    </g>
  ),
  moon: <path className="na-moon" d="M96 12a9 9 0 1 0 8 13 7 7 0 1 1-8-13z" />,
  lost: (
    <g>
      <path className="na-l" d="M82 78V24" />
      <path className="na-f" d="M64 26h34l6 6-6 6H64zM100 44H68l-6 6 6 6h32z" />
      <path className="na-l" d="M64 26h34l6 6-6 6H64zM100 44H68l-6 6 6 6h32z" />
      <text className="na-q" x="80" y="36">?</text>
      <text className="na-q" x="84" y="54">?</text>
    </g>
  ),
};

export function NightArt({ motif, className }: { motif: Motif; className?: string }) {
  return (
    <svg viewBox="0 0 120 80" className={`na${className ? ` ${className}` : ''}`} aria-hidden="true" focusable="false">
      <path className="na-sky" d="M0 79V58h8v-8h10v12h6V46h12v14h7v-6h9v25z" />
      <path className="na-sky na-sky--r" d="M106 79V60h6v-6h8v25z" />
      <path className="na-win" d="M11 54h3v3h-3zM28 50h3v3h-3zM28 57h3v3h-3zM46 58h3v3h-3z" />
      <path className="na-edge" d="M0 79.25h120" />
      {MOTIF[motif]}
    </svg>
  );
}
