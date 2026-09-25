import { createContext, useCallback, useContext, useId, useMemo, useRef, useState, type ReactNode } from 'react';
import { ApiError } from '../api';
import { ArrowRight } from './Icons';

/** Page header: orange-dot eyebrow, big title (focused on route change by App), lead text, actions. */
export function PageHead({ eyebrow, title, children, actions }: { eyebrow: string; title: ReactNode; children?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="page-head">
      <div className="page-head__text">
        <span className="eyebrow"><span className="eyebrow__dot" aria-hidden="true" />{eyebrow}</span>
        <h1 tabIndex={-1}>{title}</h1>
        {children && <p className="page-head__lead">{children}</p>}
      </div>
      {actions && <div className="row-actions">{actions}</div>}
    </header>
  );
}

/** White circular arrow badge for the primary (dark) pill, as on the learner site. Decorative. */
export const Badge = () => <span className="pill__badge" aria-hidden="true"><ArrowRight /></span>;

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="state" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <p className="muted">{label}</p>
    </div>
  );
}

export function InlineLoading({ label = 'Loading…' }: { label?: string }) {
  return (
    <span className="inline-loading" role="status">
      <span className="spinner" aria-hidden="true" /> {label}
    </span>
  );
}

export function ErrorBox({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const msg = error instanceof ApiError && error.status === 0 ? error.message : error.message || 'Something went wrong.';
  return (
    <div className="alert alert--error" role="alert">
      <strong>Could not load this.</strong> {msg}
      {onRetry && (
        <div className="actions" style={{ margin: '0.5rem 0 0' }}>
          <button type="button" className="pill pill--outline pill--sm" onClick={onRetry}>Try again</button>
        </div>
      )}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}

export function Tile({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <li className="tile">
      <div className="tile__label">{label}</div>
      <div className="tile__value">{value}</div>
      {sub != null && <div className="tile__sub">{sub}</div>}
    </li>
  );
}

export const fmt = (n: number | null | undefined) => (n == null ? '–' : n.toLocaleString('en-IN'));
export const inr = (n: number | null | undefined) => (n == null ? 'unknown' : n === 0 ? 'Free' : `₹${n.toLocaleString('en-IN')}`);
export const when = (iso: string | null | undefined) => {
  if (!iso) return '–';
  const d = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : `${iso}Z`);
  return isNaN(d.getTime()) ? iso : d.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
};

// ------------------------------------------------------------------ toasts

interface Toast { id: number; text: string; kind: 'ok' | 'error' }
const ToastCtx = createContext<(text: string, kind?: 'ok' | 'error') => void>(() => undefined);
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const n = useRef(0);
  const close = useCallback((id: number) => setItems((xs) => xs.filter((x) => x.id !== id)), []);
  const push = useCallback((text: string, kind: 'ok' | 'error' = 'ok') => {
    const id = ++n.current;
    setItems((xs) => [...xs, { id, text, kind }]);
    setTimeout(() => close(id), kind === 'error' ? 9000 : 5000);
  }, [close]);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast${t.kind === 'error' ? ' toast--error' : ''}`}>
            <span className="toast__dot" aria-hidden="true" />
            <span className="toast__text">{t.text}</span>
            <button type="button" aria-label="Dismiss" onClick={() => close(t.id)}>×</button>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

// ------------------------------------------------------------------ searchable multi-select

export interface Option { id: string; label: string }

export function MultiSelect({
  label, options, value, onChange, error, hint, placeholder = 'Search…',
}: {
  label: string; options: Option[]; value: string[]; onChange: (v: string[]) => void; error?: string; hint?: string; placeholder?: string;
}) {
  const id = useId();
  const [q, setQ] = useState('');
  const byId = useMemo(() => new Map(options.map((o) => [o.id, o])), [options]);
  const shown = useMemo(() => {
    const ql = q.trim().toLowerCase();
    return options.filter((o) => !ql || o.id.includes(ql) || o.label.toLowerCase().includes(ql)).slice(0, 200);
  }, [q, options]);
  const toggle = (oid: string) => onChange(value.includes(oid) ? value.filter((v) => v !== oid) : [...value, oid]);
  return (
    <div className="field">
      <span className="field__label" id={`${id}-l`}>{label}</span>
      {hint && <p className="field__hint">{hint}</p>}
      <div className="ms" role="group" aria-labelledby={`${id}-l`} data-invalid={error ? 'true' : undefined}>
        <div className="ms__selected">
          {value.length === 0 && <span className="muted">None selected</span>}
          {value.map((v) => (
            <span key={v} className="ms__tag">
              {byId.get(v)?.label ?? v}
              <button type="button" aria-label={`Remove ${byId.get(v)?.label ?? v}`} onClick={() => toggle(v)}>×</button>
            </span>
          ))}
        </div>
        <input
          className="input input--sm" type="search" value={q} onChange={(e) => setQ(e.target.value)}
          placeholder={placeholder} aria-label={`Search ${label.toLowerCase()}`}
        />
        <ul className="ms__list">
          {shown.length === 0 && <li className="ms__empty">No matches</li>}
          {shown.map((o) => (
            <li key={o.id}>
              <label>
                <input type="checkbox" checked={value.includes(o.id)} onChange={() => toggle(o.id)} />
                <span>{o.label} <span className="muted mono">{o.id !== o.label ? o.id : ''}</span></span>
              </label>
            </li>
          ))}
        </ul>
      </div>
      {error && <p className="field__error">{error}</p>}
    </div>
  );
}

export function Field({
  label, error, hint, children, className,
}: { label: string; error?: string; hint?: string; children: (id: string, describedBy?: string) => ReactNode; className?: string }) {
  const id = useId();
  const desc = [hint ? `${id}-h` : '', error ? `${id}-e` : ''].filter(Boolean).join(' ') || undefined;
  return (
    <div className={`field${className ? ` ${className}` : ''}`}>
      <label className="field__label" htmlFor={id}>{label}</label>
      {hint && <p className="field__hint" id={`${id}-h`}>{hint}</p>}
      {children(id, desc)}
      {error && <p className="field__error" id={`${id}-e`}>{error}</p>}
    </div>
  );
}
