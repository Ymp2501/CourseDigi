import type { ReactNode } from 'react';
import { ArrowLeft } from './Icons';
import { useI18n } from '../i18n';

/** Small label with a leading round dot (template "Eyebrow"). */
export const Eyebrow = ({ children }: { children: ReactNode }) => (
  <p className="eyebrow">
    <span className="eyebrow__dot" aria-hidden="true" />
    {children}
  </p>
);

export const Chip = ({ children, tone = 'plain' }: { children: ReactNode; tone?: 'plain' | 'free' | 'paid' | 'accent' | 'warn' }) => (
  <span className={`chip chip--${tone}`}>{children}</span>
);

/** Back button used at the top of step screens. */
export function BackButton({ onClick, label }: { onClick(): void; label?: string }) {
  const { t } = useI18n();
  return (
    <button type="button" className="back" onClick={onClick}>
      <ArrowLeft />
      <span>{label ?? t('common.back')}</span>
    </button>
  );
}

export const Spinner = () => <span className="spinner" aria-hidden="true" />;
