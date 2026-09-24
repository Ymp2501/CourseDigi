// Searchable city combobox (ARIA 1.2 "combobox with listbox popup" pattern).
// Works with Hindi or English typing, and old names (e.g. "Allahabad" → Prayagraj).
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { useI18n } from '../i18n';
import * as api from '../api';
import type { City } from '../api';
import { errorMessageKey } from './StateView';
import { FieldError } from './Form';

interface Props {
  value?: string;
  onChange(id: string | undefined): void;
  error?: string;
}

export function CityPicker({ value, onChange, error }: Props) {
  const { t, pick } = useI18n();
  const id = useId();
  const listId = `${id}-list`;
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<City | null>(null);
  const [options, setOptions] = useState<City[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [status, setStatus] = useState('');
  const reqId = useRef(0);

  // Show the saved city when coming back to this question.
  useEffect(() => {
    if (!value) return;
    api.getCity(value).then((c) => {
      if (c) {
        setSelected(c);
        setQuery(pick(c.name));
      }
    }, () => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Debounced search.
  useEffect(() => {
    const q = query.trim();
    if (!q || (selected && q === pick(selected.name))) {
      setOptions([]);
      setOpen(false);
      return;
    }
    const my = ++reqId.current;
    setStatus(t('city.searching'));
    const timer = setTimeout(() => {
      api.searchCities(q).then(
        (res) => {
          if (my !== reqId.current) return; // a newer search is running
          setOptions(res);
          setOpen(res.length > 0);
          setActive(-1);
          setStatus(res.length ? t('city.found', { n: res.length }) : t('city.none'));
        },
        (e) => my === reqId.current && setStatus(t(errorMessageKey(e))),
      );
    }, 250);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query]);

  const choose = (c: City) => {
    setSelected(c);
    setQuery(pick(c.name));
    setOpen(false);
    setStatus(t('city.chosen', { city: `${pick(c.name)}, ${pick(c.state)}` }));
    onChange(c.id);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown' && options.length) {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a + 1) % options.length);
    } else if (e.key === 'ArrowUp' && options.length) {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a <= 0 ? options.length - 1 : a - 1));
    } else if (e.key === 'Enter' && open) {
      e.preventDefault(); // don't submit the form while choosing
      const c = options[active >= 0 ? active : 0];
      if (c) choose(c);
    } else if (e.key === 'Escape') {
      setOpen(false);
    }
  };

  return (
    <div className="field combo">
      <label htmlFor={`${id}-input`} className="field__label">
        {t('city.label')}
      </label>
      <p id={`${id}-hint`} className="field__hint">
        {t('city.hint')}
      </p>
      <input
        id={`${id}-input`}
        className="input"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={listId}
        aria-activedescendant={open && active >= 0 ? `${id}-opt-${active}` : undefined}
        aria-describedby={`${id}-hint${error ? ` ${id}-err` : ''}`}
        aria-invalid={error ? true : undefined}
        autoComplete="off"
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          if (selected) {
            setSelected(null);
            onChange(undefined);
          }
        }}
        onKeyDown={onKeyDown}
      />
      <ul id={listId} role="listbox" aria-label={t('city.listLabel')} className="combo__list" hidden={!open}>
        {options.map((c, i) => (
          <li
            key={c.id}
            id={`${id}-opt-${i}`}
            role="option"
            aria-selected={i === active}
            className={`combo__opt ${i === active ? 'is-active' : ''}`}
            // mousedown (not click) so the input doesn't lose the value on blur first
            onMouseDown={(e) => {
              e.preventDefault();
              choose(c);
            }}
          >
            <span>{pick(c.name)}</span>
            <span className="muted"> — {pick(c.state)}</span>
          </li>
        ))}
      </ul>
      <p role="status" className="muted combo__status">
        {status}
      </p>
      {selected && (
        <p className="combo__selected">
          {t('city.selected')} <strong>{pick(selected.name)}, {pick(selected.state)}</strong>
        </p>
      )}
      {error && <FieldError id={`${id}-err`}>{error}</FieldError>}
    </div>
  );
}
