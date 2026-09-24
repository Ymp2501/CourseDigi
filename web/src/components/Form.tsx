// Form building blocks with the accessibility wiring done once:
// label ↔ input, hint + error via aria-describedby, aria-invalid, whole-row click targets.
import { forwardRef, useId, type InputHTMLAttributes, type ReactNode } from 'react';

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: ReactNode;
  hint?: ReactNode;
  error?: string;
}

export const TextField = forwardRef<HTMLInputElement, FieldProps>(function TextField({ label, hint, error, id, className, ...rest }, ref) {
  const auto = useId();
  const inputId = id ?? auto;
  const hintId = hint ? `${inputId}-hint` : undefined;
  const errId = error ? `${inputId}-err` : undefined;
  return (
    <div className={`field ${className ?? ''}`}>
      <label htmlFor={inputId} className="field__label">
        {label}
      </label>
      {hint && (
        <p id={hintId} className="field__hint">
          {hint}
        </p>
      )}
      <input
        ref={ref}
        id={inputId}
        className="input"
        aria-invalid={error ? true : undefined}
        aria-describedby={[hintId, errId].filter(Boolean).join(' ') || undefined}
        {...rest}
      />
      {error && <FieldError id={errId!}>{error}</FieldError>}
    </div>
  );
});

export const FieldError = ({ id, children }: { id?: string; children: ReactNode }) => (
  <p id={id} className="field__error">
    <span aria-hidden="true">! </span>
    {children}
  </p>
);

export interface ChoiceOption {
  value: string;
  label: ReactNode;
  desc?: ReactNode;
}

interface ChoiceGroupProps {
  legend: ReactNode;
  /** Visually hide the legend (when a visible heading already says the same thing). */
  hint?: ReactNode;
  type: 'radio' | 'checkbox';
  name: string;
  options: ChoiceOption[];
  value: string | string[] | undefined;
  onChange(value: string, checked: boolean): void;
  error?: string;
  disabled?: boolean;
  className?: string;
}

export function ChoiceGroup({ legend, hint, type, name, options, value, onChange, error, disabled, className }: ChoiceGroupProps) {
  const id = useId();
  const selected = (v: string) => (Array.isArray(value) ? value.includes(v) : value === v);
  const describedBy = [hint ? `${id}-hint` : '', error ? `${id}-err` : ''].filter(Boolean).join(' ') || undefined;
  return (
    <fieldset className={`choices ${className ?? ''}`} aria-describedby={describedBy} disabled={disabled}>
      <legend className="choices__legend">{legend}</legend>
      {hint && (
        <p id={`${id}-hint`} className="field__hint">
          {hint}
        </p>
      )}
      <div className="choices__list">
        {options.map((o) => (
          <label key={o.value} className={`choice ${selected(o.value) ? 'is-checked' : ''}`}>
            <input type={type} name={name} value={o.value} checked={selected(o.value)} onChange={(e) => onChange(o.value, e.target.checked)} />
            <span className="choice__text">
              <span className="choice__label">{o.label}</span>
              {o.desc && <span className="choice__desc">{o.desc}</span>}
            </span>
          </label>
        ))}
      </div>
      {error && <FieldError id={`${id}-err`}>{error}</FieldError>}
    </fieldset>
  );
}
