import { useEffect, useState } from 'react';
import { useMeta } from '../App';
import { api } from '../api';
import { Download } from '../components/Icons';
import { Badge, Empty, ErrorBox, InlineLoading, Loading, PageHead, inr, useToast } from '../components/ui';
import { useAsync, useDebounced } from '../hooks';
import { setQuery, useLoc } from '../router';
import { CourseEditor } from './CourseEditor';

const STATUS = [
  ['', 'Any status'], ['incomplete', 'Incomplete (not recommendable)'], ['unverified', 'Unverified'], ['paid', 'Paid'],
  ['free', 'Free'], ['hindi', 'Hindi available'], ['inactive', 'Inactive'], ['overridden', 'Edited here (override)'],
] as const;

export function Courses() {
  const meta = useMeta();
  const toast = useToast();
  const { query } = useLoc();
  const editing = query.get('id');
  const [q, setQ] = useState(query.get('q') ?? '');
  const dq = useDebounced(q, 300);
  const params = {
    q: dq, provider: query.get('provider') ?? '', field: query.get('field') ?? '', status: query.get('status') ?? '',
    mode: query.get('mode') ?? '', page: Number(query.get('page') || 1), page_size: 25,
  };
  useEffect(() => { if ((query.get('q') ?? '') !== dq) setQuery({ q: dq, page: null }); }, [dq]); // eslint-disable-line react-hooks/exhaustive-deps
  const list = useAsync(() => api.courses(params), [params.q, params.provider, params.field, params.status, params.mode, params.page]);
  const [exporting, setExporting] = useState(false);

  const filter = (k: string) => (e: { target: { value: string } }) => setQuery({ [k]: e.target.value, page: null });

  const exportYaml = async () => {
    setExporting(true);
    try {
      const { text, count } = await api.exportOverrides();
      const url = URL.createObjectURL(new Blob([text], { type: 'application/x-yaml' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `course_overrides_${new Date().toISOString().slice(0, 10)}.yaml`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      toast(count ? `Exported ${count} edited course${count > 1 ? 's' : ''}.` : 'No edited courses yet: the file only has a header.');
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Export failed', 'error');
    } finally {
      setExporting(false);
    }
  };

  const [publishing, setPublishing] = useState(false);
  const publish = async () => {
    setPublishing(true);
    try {
      const { count } = await api.publishOverrides();
      toast(`Saved ${count} edited course${count === 1 ? '' : 's'} to shared/curated/admin_overrides.yaml. Commit and push it to update the live site.`);
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Publish failed', 'error');
    } finally {
      setPublishing(false);
    }
  };

  const data = list.data;
  return (
    <>
      <PageHead eyebrow="Catalogue" title="Courses" actions={<>
        <button type="button" className="pill pill--dark pill--sm" onClick={publish} disabled={publishing}
          title="Writes shared/curated/admin_overrides.yaml in your repo folder. Then commit and push.">
          <span className="pill__label">{publishing ? 'Saving…' : 'Save edits for the live site'}</span><Badge />
        </button>
        <button type="button" className="pill pill--outline pill--sm" onClick={exportYaml} disabled={exporting}>
          <Download className="pill__icon" />{exporting ? 'Exporting…' : 'Download YAML'}
        </button>
      </>}>
        Search, check and fix course records. Edits are saved as overrides and survive data reloads.
      </PageHead>
      <form className="filters" role="search" onSubmit={(e) => e.preventDefault()}>
        <div className="field field--grow">
          <label className="field__label" htmlFor="cq">Search</label>
          <input id="cq" className="input input--sm" type="search" placeholder="Title (English or Hindi), provider or id" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="field">
          <label className="field__label" htmlFor="cs">Status</label>
          <select id="cs" className="input input--sm select" value={params.status} onChange={filter('status')}>
            {STATUS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="cf">Field</label>
          <select id="cf" className="input input--sm select" value={params.field} onChange={filter('field')}>
            <option value="">Any field</option>
            {meta.fields.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
          </select>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="cp">Provider</label>
          <select id="cp" className="input input--sm select" value={params.provider} onChange={filter('provider')}>
            <option value="">Any provider</option>
            {(data?.providers ?? []).map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="cm">Mode</label>
          <select id="cm" className="input input--sm select" value={params.mode} onChange={filter('mode')}>
            <option value="">Any mode</option>
            {meta.course_enums.mode.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
      </form>

      <div className={`split${editing ? ' has-panel' : ''}`}>
        <div>
          {list.error && <ErrorBox error={list.error} onRetry={list.reload} />}
          {list.loading && !data && <Loading label="Loading courses…" />}
          {data && (
            <>
              <p className="muted" aria-live="polite" style={{ margin: '0 0 0.5rem' }}>
                {data.total.toLocaleString('en-IN')} course{data.total === 1 ? '' : 's'} {list.loading && <InlineLoading label="updating" />}
              </p>
              {data.items.length === 0 ? <Empty>No courses match these filters.</Empty> : (
                <div className="table-wrap">
                  <table className="t">
                    <caption className="visually-hidden">Courses, page {data.page} of {data.pages}</caption>
                    <thead>
                      <tr><th>Course</th><th className="num">Cost</th><th className="num">Hours</th><th>Lang</th><th>Device</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                      {data.items.map((c) => (
                        <tr key={c.id} className={c.id === editing ? 'is-selected' : undefined}>
                          <td style={{ minWidth: '14rem' }}>
                            <button type="button" className="rowbtn" onClick={() => setQuery({ id: c.id })} aria-current={c.id === editing ? 'true' : undefined}>
                              {c.title_en}
                            </button>
                            <span className="sub">{c.provider} · <span className="mono">{c.id}</span></span>
                            <span className="sub mono">{c.source_file}{c.mode !== 'online' ? ` · ${c.mode}` : ''}</span>
                          </td>
                          <td className="num">
                            {c.cost_inr === 0 ? <span className="chip chip--free">Free</span> : <>{c.cost_estimate ? '≈ ' : ''}{inr(c.cost_inr)}</>}
                            {(c.cost_inr ?? 0) > 0 && <span className="sub">{c.cost_type ? c.cost_type.replace('_', ' ') : 'type not set'}{c.cost_estimate ? ' · estimate' : ''}</span>}
                          </td>
                          <td className="num">{c.total_hours ?? '–'}</td>
                          <td>{c.languages?.join(', ') ?? '–'}</td>
                          <td>{c.device ?? '–'}</td>
                          <td>
                            <div className="chips" style={{ display: 'flex', flexWrap: 'wrap' }}>
                              {c.recommendable ? <span className="chip chip--ok">ok</span> : <span className="chip chip--danger">{c.active ? 'incomplete' : 'inactive'}</span>}
                              {c.missing.map((m) => <span key={m} className="chip chip--warn">{m}</span>)}
                              {!c.verified && <span className="chip">unverified</span>}
                              {c.has_override && <span className="chip chip--dark">edited</span>}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <nav className="pager" aria-label="Pages">
                <button type="button" className="pill pill--outline pill--sm" disabled={data.page <= 1} onClick={() => setQuery({ page: String(data.page - 1) })}>Previous</button>
                <span>Page {data.page} of {data.pages}</span>
                <button type="button" className="pill pill--outline pill--sm" disabled={data.page >= data.pages} onClick={() => setQuery({ page: String(data.page + 1) })}>Next</button>
              </nav>
            </>
          )}
        </div>
        {editing && <CourseEditor id={editing} onClose={() => setQuery({ id: null })} onSaved={list.reload} />}
      </div>
    </>
  );
}
