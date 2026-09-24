// Template "PillButton": fully rounded, optional arrow badge. Dark = the one primary "tap here" cue.
import type { ButtonHTMLAttributes, AnchorHTMLAttributes, ReactNode } from 'react';
import { ArrowRight } from './Icons';

type Variant = 'dark' | 'light' | 'outline' | 'danger';
interface Common {
  variant?: Variant;
  arrow?: boolean;
  block?: boolean;
  children: ReactNode;
}

const cls = (v: Variant, block?: boolean, extra?: string) =>
  ['pill', `pill--${v}`, block ? 'pill--block' : '', extra ?? ''].filter(Boolean).join(' ');

const Inner = ({ children, arrow }: { children: ReactNode; arrow?: boolean }) => (
  <>
    <span className="pill__label">{children}</span>
    {arrow && (
      <span className="pill__badge">
        <ArrowRight />
      </span>
    )}
  </>
);

export function Pill({ variant = 'dark', arrow, block, children, className, type = 'button', ...rest }: Common & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type={type} className={cls(variant, block, className)} {...rest}>
      <Inner arrow={arrow}>{children}</Inner>
    </button>
  );
}

/** Link styled as a pill. `to` is an in-app route; `href` an external URL. */
export function PillLink({ variant = 'dark', arrow, block, children, className, to, href, ...rest }: Common & AnchorHTMLAttributes<HTMLAnchorElement> & { to?: string }) {
  return (
    <a href={to ? `#${to}` : href} className={cls(variant, block, className)} {...rest}>
      <Inner arrow={arrow}>{children}</Inner>
    </a>
  );
}
