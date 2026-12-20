// "Which organisation?" — type part of its name (or city) and pick it. Only organisations approved by the Raasta
// team are found. City and type are shown so people can tell organisations with similar names apart.
import { useEffect, useId, useState } from 'react';
import { useI18n } from '../i18n';
import { orgs, type OrgHit } from '../lib/orgs';
import { TextField } from './Form';

export function OrgPicker({ value, onChange }: { value: OrgHit | null; onChange(o: OrgHit | null): void }) {
  const { t } = useI18n();
  const [q, setQ] = useState('');
  const [hits, setHits] = useState<OrgHit[]>([]);
  const [state, setState] = useState<'idle' | 'loading' | 'done' | 'error'>('idle');
  const name = useId();

  useEffect(() => {
    if (q.trim().length < 2) {
      setHits([]);
      setState('idle');
      return;
    }
    let alive = true;
    setState('loading');
    const id = window.setTimeout(async () => {
      try {
        const r = await orgs()!.searchOrgs(q);
        if (alive) {
          setHits(r);
          setState('done');
        }
      } catch {
        if (alive) setState('error');
      }
    }, 300);
    return () => {
      alive = false;
      window.clearTimeout(id);
    };
  }, [q]);

  if (value)
    return (
      <div className="card card--soft stack orgpick__chosen">
        <p className="muted">{t('org.pick.chosen')}</p>
        <p className="h3">{value.name}</p>
        <p>{value.city} · {t(`org.kind.${value.kind}`)}</p>
        <button type="button" className="text-link" onClick={() => onChange(null)}>{t('org.pick.change')}</button>
      </div>
    );

  return (
    <div className="stack orgpick">
      <TextField label={t('org.pick.label')} hint={t('org.pick.hint')} value={q} onChange={(e) => setQ(e.target.value)} autoComplete="off" />
      <div role="status" aria-live="polite" className="muted">
        {state === 'loading' && t('state.loading.title')}
        {state === 'done' && hits.length === 0 && t('org.pick.none')}
        {state === 'error' && t('org.err.offline')}
      </div>
      {hits.length > 0 && (
        <ul className="orgpick__list" aria-label={t('org.pick.results')}>
          {hits.map((o) => (
            <li key={o.id}>
              <label className="choice">
                <input type="radio" name={name} onChange={() => onChange(o)} />
                <span className="choice__text">
                  <span className="choice__label">{o.name}</span>
                  <span className="choice__desc">{o.city} · {t(`org.kind.${o.kind}`)}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
