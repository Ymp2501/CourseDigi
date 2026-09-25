import { useMemo, useState } from 'react';
import { api } from '../api';
import { Refresh } from '../components/Icons';
import { Empty, ErrorBox, Loading, PageHead, when } from '../components/ui';
import { useAsync } from '../hooks';

export function Audit() {
  const [limit, setLimit] = useState(200);
  const res = useAsync(() => api.audit(limit), [limit]);
  const [action, setAction] = useState('');
  const actions = useMemo(() => [...new Set((res.data ?? []).map((a) => a.action))].sort(), [res.data]);
  const rows = (res.data ?? []).filter((a) => !action || a.action === action);
  return (
    <>
      <PageHead eyebrow="Security" title="Audit log"
        actions={<button type="button" className="pill pill--outline pill--sm" onClick={res.reload} disabled={res.loading}><Refresh className="pill__icon" />Refresh</button>}>
        Sign-ins, course edits and account changes, newest first.
      </PageHead>
      <div className="filters">
        <div className="field">
          <label className="field__label" htmlFor="aa">Action</label>
          <select id="aa" className="input input--sm select" value={action} onChange={(e) => setAction(e.target.value)}>
            <option value="">All actions</option>
            {actions.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="al">Rows</label>
          <select id="al" className="input input--sm select" value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
            {[50, 200, 500].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
      </div>
      {res.loading && !res.data && <Loading />}
      {res.error && <ErrorBox error={res.error} onRetry={res.reload} />}
      {res.data && (rows.length === 0 ? <Empty>No audit entries yet.</Empty> : (
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Target</th><th>Change</th></tr></thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id}>
                  <td style={{ whiteSpace: 'nowrap' }}>{when(a.at)}</td>
                  <td>{a.username ?? <span className="muted">cli / unknown</span>}</td>
                  <td className="mono">{a.action}</td>
                  <td>{a.entity === 'course' && a.entity_id ? <a href={`#/courses?id=${encodeURIComponent(a.entity_id)}&q=${encodeURIComponent(a.entity_id)}`} className="mono">{a.entity_id}</a> : <span className="mono">{a.entity_id ?? '—'}</span>}</td>
                  <td style={{ fontSize: '0.875rem' }}>
                    {a.entity === 'course' && a.after ? Object.keys(a.after).map((k) => (
                      <div key={k}><span className="mono">{k}</span>: <span className="muted">{JSON.stringify(a.before?.[k] ?? null)}</span> → {JSON.stringify(a.after?.[k])}</div>
                    )) : a.after ? <span className="muted mono">{JSON.stringify(a.after)}</span> : a.before ? <span className="muted">removed: {Object.keys(a.before).join(', ')}</span> : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </>
  );
}
