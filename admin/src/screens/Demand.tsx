import { useMemo, useState } from 'react';
import { api } from '../api';
import { Empty, ErrorBox, Loading, fmt } from '../components/ui';
import { useAsync } from '../hooks';
import { setQuery, useLoc } from '../router';
import type { DemandRole } from '../types';

type SortKey = 'postings' | 'title' | 'sampled';

export function Demand() {
  const res = useAsync(() => api.demand(), []);
  const { query } = useLoc();
  const [sort, setSort] = useState<SortKey>('postings');
  const [text, setText] = useState('');
  const only = query.get('only') ?? '';
  const cities = res.data?.cities ?? [];
  const cityId = query.get('city') && cities.some((c) => c.city_id === query.get('city')) ? query.get('city')! : cities[0]?.city_id;
  const city = cities.find((c) => c.city_id === cityId);

  const rows = useMemo(() => {
    if (!city) return [];
    const t = text.trim().toLowerCase();
    const r = city.roles.filter((x) => (only === 'unsampled' ? !x.sampled : only === 'sampled' ? x.sampled : true) && (!t || x.title.toLowerCase().includes(t) || x.role_id.includes(t)));
    const cmp: Record<SortKey, (a: DemandRole, b: DemandRole) => number> = {
      postings: (a, b) => b.postings - a.postings || a.title.localeCompare(b.title),
      title: (a, b) => a.title.localeCompare(b.title),
      sampled: (a, b) => Number(a.sampled) - Number(b.sampled) || b.postings - a.postings,
    };
    return [...r].sort(cmp[sort]);
  }, [city, only, text, sort]);

  const th = (k: SortKey, label: string, cls?: string) => (
    <th className={cls} aria-sort={sort === k ? (k === 'title' ? 'ascending' : 'descending') : 'none'}>
      <button type="button" className="th-btn" onClick={() => setSort(k)}>{label}{sort === k ? ' ▾' : ''}</button>
    </th>
  );

  return (
    <>
      <div className="page-head">
        <div>
          <h1 tabIndex={-1}>Demand</h1>
          <p className="muted">Job-posting demand per city from the scraper exports: which roles were searched, how many postings, top skills.</p>
        </div>
      </div>
      {res.loading && !res.data && <Loading />}
      {res.error && <ErrorBox error={res.error} onRetry={res.reload} />}
      {res.data && cities.length === 0 && <Empty>No demand data loaded. Run <span className="mono">coursedigi-backend load demand</span>.</Empty>}
      {city && (
        <>
          <div role="tablist" aria-label="Cities" className="tabs">
            {cities.map((c) => (
              <button key={c.city_id} role="tab" type="button" className="tab" aria-selected={c.city_id === cityId} onClick={() => setQuery({ city: c.city_id })}>
                {c.name} <span className="muted" style={{ color: 'inherit', opacity: 0.8 }}>· {fmt(c.postings)}</span>
              </button>
            ))}
          </div>
          <div role="tabpanel" aria-label={city.name}>
            <ul className="tiles">
              <li className="tile"><div className="tile__label">Postings</div><div className="tile__value">{fmt(city.postings)}</div><div className="tile__sub">{city.window_start ? `${city.window_start} → ${city.window_end}` : 'no window'}</div></li>
              <li className="tile"><div className="tile__label">Roles searched</div><div className="tile__value">{city.sampled}</div></li>
              <li className="tile"><div className="tile__label">Not searched yet</div><div className="tile__value">{city.not_sampled}</div><div className="tile__sub">demand unknown, not zero</div></li>
            </ul>
            <div className="filters">
              <div className="field field--grow">
                <label className="field__label" htmlFor="dq">Filter roles</label>
                <input id="dq" className="input input--sm" type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder="Role name or id" />
              </div>
              <div className="field">
                <label className="field__label" htmlFor="ds">Show</label>
                <select id="ds" className="input input--sm select" value={only} onChange={(e) => setQuery({ only: e.target.value })}>
                  <option value="">All roles</option>
                  <option value="unsampled">Not searched only</option>
                  <option value="sampled">Searched only</option>
                </select>
              </div>
            </div>
            {!res.data?.portal_counts_available && <p className="muted">Portal counts: <span className="mono">scraper/exports/portal_counts.csv</span> not found, column hidden.</p>}
            {rows.length === 0 ? <Empty>No roles match.</Empty> : (
              <div className="table-wrap">
                <table className="t">
                  <caption className="visually-hidden">Role coverage in {city.name}</caption>
                  <thead>
                    <tr>{th('title', 'Role')}{th('sampled', 'Searched')}{th('postings', 'Postings', 'num')}<th>Top skills (share of postings)</th>{res.data?.portal_counts_available && <th>Job portals</th>}</tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.role_id}>
                        <td>{r.title}<span className="sub mono">{r.role_id} · {r.field}</span></td>
                        <td>{r.sampled ? <span className="chip chip--ok">yes</span> : <span className="chip chip--warn">not yet</span>}{!r.coverage_known && <span className="sub">no coverage file</span>}</td>
                        <td className="num">{fmt(r.postings)}</td>
                        <td style={{ minWidth: '14rem' }}>
                          {r.top_skills.length === 0 ? <span className="muted">—</span> : r.top_skills.map((s) => (
                            <div key={s.skill_id} className="score" style={{ fontSize: '0.875rem' }}>
                              <span style={{ minWidth: '9rem' }}>{s.name}</span>
                              <div className="score__track" aria-hidden="true"><div className="score__fill" style={{ width: `${Math.round(s.share * 100)}%` }} /></div>
                              <span className="score__val" style={{ fontWeight: 400 }}>{Math.round(s.share * 100)}%</span>
                            </div>
                          ))}
                        </td>
                        {res.data?.portal_counts_available && (
                          <td style={{ fontSize: '0.875rem' }}>
                            {(r.portal_counts ?? []).length === 0 ? <span className="muted">—</span> : r.portal_counts!.map((p) => (
                              <div key={p.domain + p.fetched_at} title={p.text}>{p.domain}: <strong>{fmt(p.count)}</strong></div>
                            ))}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </>
  );
}
