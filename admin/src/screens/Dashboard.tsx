import { api } from '../api';
import { Refresh } from '../components/Icons';
import { Empty, ErrorBox, fmt, Loading, PageHead, Tile, when } from '../components/ui';
import { useAsync } from '../hooks';
import type { Overview } from '../types';

const MISSING_LABEL: Record<string, string> = {
  cost_inr: 'Cost unknown', total_hours: 'Hours unknown', languages: 'Languages unknown', device: 'Device unknown', skills: 'No known skills',
};

export function Dashboard() {
  const ov = useAsync(() => api.overview(), []);
  return (
    <>
      <PageHead eyebrow="Overview" title="Dashboard"
        actions={<button type="button" className="pill pill--outline pill--sm" onClick={ov.reload} disabled={ov.loading}><Refresh className="pill__icon" />Refresh</button>}>
        What is in the database right now, and what needs attention.
      </PageHead>
      {ov.loading && !ov.data && <Loading />}
      {ov.error && <ErrorBox error={ov.error} onRetry={ov.reload} />}
      {ov.data && <Body d={ov.data} />}
    </>
  );
}

function Body({ d }: { d: Overview }) {
  const c = d.courses;
  const cities = [...d.demand.cities].sort((a, b) => b.roles_not_sampled - a.roles_not_sampled);
  return (
    <>
      <h2 style={{ marginTop: 0 }}>Courses</h2>
      <ul className="tiles">
        <Tile label="Courses (active)" value={fmt(c.active)} sub={`${fmt(c.total)} stored, ${fmt(c.inactive)} inactive`} />
        <Tile label="Recommendable" value={fmt(c.recommendable)} sub={c.active ? `${Math.round((100 * c.recommendable) / c.active)}% of active` : undefined} />
        <Tile label="Verified" value={fmt(c.verified)} sub={`${c.unverified_pct}% unverified`} />
        <Tile label="Free" value={fmt(c.free)} sub={`${fmt(c.paid)} paid`} />
        <Tile label="Hindi available" value={fmt(c.hindi)} />
        <Tile label="Admin overrides" value={fmt(c.overrides)} sub="edited in this admin" />
      </ul>
      <h2>Reference data &amp; demand</h2>
      <ul className="tiles">
        <Tile label="Roles" value={fmt(d.taxonomy.roles)} sub={`${fmt(d.taxonomy.fields)} fields`} />
        <Tile label="Skills" value={fmt(d.taxonomy.skills)} sub={`${fmt(d.taxonomy.onboarding_skills)} in onboarding`} />
        <Tile label="Cities" value={fmt(d.taxonomy.cities)} sub={`${d.demand.cities.length} with demand data`} />
        <Tile label="Job postings" value={fmt(d.demand.total_postings)} sub={d.demand.window_start ? `${d.demand.window_start} → ${d.demand.window_end}` : 'no demand data'} />
        <Tile label="Users" value={fmt(d.users.users)} sub="placeholder tables" />
        <Tile label="Outcomes" value={fmt(d.users.outcomes)} sub={`${fmt(d.users.progress_rows)} progress rows`} />
      </ul>

      <h2>Needs attention</h2>
      <div className="grid2">
        <section className="card" aria-labelledby="att-missing">
          <h2 id="att-missing">Incomplete courses (not recommendable)</h2>
          {Object.keys(d.attention.missing).length === 0 ? <Empty>Every active course has cost, hours, languages, device and skills.</Empty> : (
            <ul className="list-plain">
              {Object.entries(d.attention.missing).map(([k, ids]) => (
                <li key={k}>
                  <span><strong>{MISSING_LABEL[k] ?? k}</strong>: {fmt(c.missing[k])}</span>
                  <a href={`#/courses?status=incomplete`}>Open list</a>
                  <span className="muted mono" style={{ flexBasis: '100%', minWidth: 0, fontSize: '0.8125rem', overflowWrap: 'anywhere' }}>
                    {ids.slice(0, 6).map((id, i) => (
                      <span key={id}>{i > 0 && ', '}<a href={`#/courses?id=${encodeURIComponent(id)}&q=${encodeURIComponent(id)}`}>{id}</a></span>
                    ))}
                    {c.missing[k] > 6 && ' …'}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="card" aria-labelledby="att-unver">
          <h2 id="att-unver">Unverified courses</h2>
          <p><strong>{fmt(c.unverified)}</strong> of {fmt(c.active)} active courses ({c.unverified_pct}%) are not verified by a person.</p>
          <div className="score" aria-hidden="true" style={{ maxWidth: '24rem' }}>
            <div className="score__track"><div className="score__fill" style={{ width: `${100 - c.unverified_pct}%` }} /></div>
            <span className="score__val">{Math.round(100 - c.unverified_pct)}% ok</span>
          </div>
          <p style={{ marginTop: '0.75rem' }}><a href="#/courses?status=unverified">Review unverified courses</a></p>
        </section>
        <section className="card" aria-labelledby="att-cities">
          <h2 id="att-cities">Roles not yet searched per city</h2>
          {cities.length === 0 ? <Empty>No demand data loaded yet.</Empty> : (
            <div className="table-wrap">
              <table className="t">
                <thead><tr><th>City</th><th className="num">Postings</th><th className="num">Sampled</th><th className="num">Not sampled</th></tr></thead>
                <tbody>
                  {cities.map((x) => (
                    <tr key={x.city_id}>
                      <td><a href={`#/demand?city=${x.city_id}&only=unsampled`}>{x.name}</a></td>
                      <td className="num">{fmt(x.postings)}</td>
                      <td className="num">{x.roles_sampled}</td>
                      <td className="num">{x.roles_not_sampled > 0 ? <span className="chip chip--warn">{x.roles_not_sampled}</span> : 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        <section className="card" aria-labelledby="att-mode">
          <h2 id="att-mode">By delivery mode and source file</h2>
          <ul className="list-plain">
            {Object.entries(c.by_mode).map(([k, v]) => <li key={k}><span>{k}</span><strong>{fmt(v)}</strong></li>)}
          </ul>
          <ul className="list-plain" style={{ marginTop: '0.75rem' }}>
            {Object.entries(c.by_source_file).map(([k, v]) => <li key={k}><span className="mono">{k}</span><strong>{fmt(v)}</strong></li>)}
          </ul>
        </section>
      </div>

      <h2>Last data loads</h2>
      {d.data_loads.length === 0 ? <Empty>Nothing loaded yet. Run <span className="mono">coursedigi-backend load all</span>.</Empty> : (
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>When</th><th>Kind</th><th>Source</th><th className="num">Read</th><th className="num">Loaded</th><th className="num">Skipped</th><th className="num">Warnings</th></tr></thead>
            <tbody>
              {d.data_loads.map((l) => (
                <tr key={l.id}>
                  <td>{when(l.loaded_at)}</td><td>{l.kind}</td><td className="mono" style={{ maxWidth: '22rem', overflowWrap: 'anywhere' }}>{l.source_file}</td>
                  <td className="num">{fmt(l.rows_read)}</td><td className="num">{fmt(l.rows_loaded)}</td><td className="num">{fmt(l.rows_skipped)}</td><td className="num">{fmt(l.warnings)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
