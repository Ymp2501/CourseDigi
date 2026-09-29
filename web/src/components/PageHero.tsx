// The signature top band used on content pages: a dark, rounded midnight band with the aurora glow that
// continues the (dark) header, holding the eyebrow, the page's h1 (word-by-word reveal) and a lead.
import { useEffect, type ReactNode } from 'react';
import { Aurora } from './Aurora';
import { Eyebrow } from './Bits';
import { PageTitle } from './PageTitle';
import { WordReveal } from './Motion';

/** Tells the header that a dark hero follows it, so the two join into one band (html[data-hero]). */
export function useHeroFlag() {
  useEffect(() => {
    const html = document.documentElement;
    html.setAttribute('data-hero', '');
    return () => html.removeAttribute('data-hero');
  }, []);
}

interface Props {
  eyebrow?: string;
  title: string;
  lead?: ReactNode;
  /** Above the eyebrow (e.g. a back link). */
  top?: ReactNode;
  children?: ReactNode;
  narrow?: boolean;
  /** A small decorative night-city picture (NightArt), top right. */
  art?: ReactNode;
}

export function PageHero({ eyebrow, title, lead, top, children, narrow, art }: Props) {
  useHeroFlag();
  return (
    <section className="phero dark">
      <Aurora kind="band" />
      <div className={`shell${narrow ? ' narrow' : ''} phero__in${art ? ' phero__in--art' : ''}`}>
        {art && <div className="phero__art">{art}</div>}
        {top}
        {eyebrow && <div data-rv=""><Eyebrow>{eyebrow}</Eyebrow></div>}
        <div data-rv="words">
          <PageTitle className="phero__title"><WordReveal text={title} /></PageTitle>
        </div>
        {lead && <div className="lead phero__lead" data-rv="">{lead}</div>}
        {children}
      </div>
    </section>
  );
}
