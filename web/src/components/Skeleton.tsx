// Shimmer placeholders shown while a list loads (instead of a "Loading…" line). The label is read out once
// (role=status); the grey shapes are hidden from screen readers. The shimmer is a transform-only sweep and
// stands still under reduced motion.
type Kind = 'cards' | 'rows' | 'steps' | 'box';

export function Skeleton({ label, kind = 'cards', n = 3 }: { label: string; kind?: Kind; n?: number }) {
  return (
    <div className={`skel skel--${kind}`} role="status" aria-busy="true">
      <span className="visually-hidden">{label}</span>
      {Array.from({ length: n }, (_, i) => (
        <div key={i} className="skel__item" aria-hidden="true">
          <span className="skel__line skel__line--title" />
          <span className="skel__line" />
          {kind !== 'rows' && <span className="skel__line skel__line--short" />}
        </div>
      ))}
    </div>
  );
}
