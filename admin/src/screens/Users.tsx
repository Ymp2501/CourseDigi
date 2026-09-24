import { api } from '../api';
import { ErrorBox, Loading, Tile, fmt } from '../components/ui';
import { useAsync } from '../hooks';

export function Users() {
  const res = useAsync(() => api.usersSummary(), []);
  const d = res.data;
  return (
    <>
      <div className="page-head">
        <div>
          <h1 tabIndex={-1}>Users &amp; outcomes</h1>
          <p className="muted">Aggregates only. No individual learner data is shown in the admin.</p>
        </div>
      </div>
      {res.loading && !d && <Loading />}
      {res.error && <ErrorBox error={res.error} onRetry={res.reload} />}
      {d && (
        <>
          {d.placeholder && (
            <div className="alert alert--info">
              <strong>Placeholder.</strong> {d.note} Real learner accounts, progress and job outcomes will fill this page
              once sign-in and progress sync are built; until then the web app keeps them in the browser only.
            </div>
          )}
          <ul className="tiles">
            <Tile label="Accounts" value={fmt(d.counts.users)} />
            <Tile label="With saved answers" value={fmt(d.counts.users_with_answers)} />
            <Tile label="Course progress rows" value={fmt(d.counts.progress_rows)} />
            <Tile label="Outcome reports" value={fmt(d.counts.outcomes)} sub={`${fmt(d.outcomes.got_interview)} interviews · ${fmt(d.outcomes.got_job)} jobs`} />
          </ul>
          <div className="grid2">
            <section className="card"><h2>Progress by status</h2>
              <ul className="list-plain">{Object.entries(d.progress_by_status).map(([k, v]) => <li key={k}><span>{k.replace(/_/g, ' ')}</span><strong>{fmt(v)}</strong></li>)}</ul>
            </section>
            <section className="card"><h2>Parental consent</h2>
              <ul className="list-plain">{Object.entries(d.consent_by_status).map(([k, v]) => <li key={k}><span>{k.replace(/_/g, ' ')}</span><strong>{fmt(v)}</strong></li>)}</ul>
            </section>
          </div>
        </>
      )}
    </>
  );
}
