import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useMeta } from '../App';
import { api, ApiError } from '../api';
import { Badge, Empty, ErrorBox, InlineLoading, MultiSelect, PageHead, inr } from '../components/ui';
import { useDebounced } from '../hooks';
import type { Answers, City, DebugResult, DebugRole } from '../types';

const DEFAULTS: Answers = {
  qualification: 'class12', english: 'medium', device: 'phone', cityId: 'jaipur', relocation: 'city', hours: '5to10',
  budget: '0', skills: [], interests: [], teachingQuals: [],
};
const LABELS: Record<string, string> = {
  class12: 'Class 12', iti: 'ITI', diploma: 'Diploma', graduate: 'Graduate', engineering: 'Engineering', postgraduate: 'Postgraduate',
  other: 'Other', lt5: 'under 5 h/week', '5to10': '5–10 h/week', '10to20': '10–20 h/week', '20plus': '20+ h/week',
  '0': '₹0 (free only)', '2000': 'up to ₹2,000', '5000': 'up to ₹5,000', '10000': 'up to ₹10,000', more: 'more than ₹10,000',
  shared_computer: 'shared computer', own_computer: 'own computer',
};
const lab = (v: string) => LABELS[v] ?? v.replace(/_/g, ' ');
const STORE = 'cd_admin_rec_answers';

function loadSaved(): Answers {
  try {
    const raw = localStorage.getItem(STORE);
    return raw ? { ...DEFAULTS, ...JSON.parse(raw) } : DEFAULTS;
  } catch {
    return DEFAULTS;
  }
}

export function Recommender() {
  const meta = useMeta();
  const [a, setA] = useState<Answers>(loadSaved);
  const [roleId, setRoleId] = useState('');
  const [allSkills, setAllSkills] = useState(false);
  const [res, setRes] = useState<DebugResult | null>(null);
  const [err, setErr] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  const set = <K extends keyof Answers>(k: K, v: Answers[K]) => setA((x) => ({ ...x, [k]: v }));
  const trades = meta.answers.trades[a.qualification ?? ''] ?? [];
  const degree = ['graduate', 'postgraduate'].includes(a.qualification ?? '');

  const run = async (e?: FormEvent) => {
    e?.preventDefault();
    setBusy(true);
    setErr(null);
    const answers: Answers = { ...a };
    if (!degree) delete answers.subject;
    if (!trades.length) delete answers.trade;
    try { localStorage.setItem(STORE, JSON.stringify(a)); } catch { /* private mode */ }
    try {
      setRes(await api.debug(answers, roleId || undefined));
    } catch (ex) {
      if (!(ex instanceof ApiError && ex.status === 401)) setErr(ex as Error);
    } finally {
      setBusy(false);
    }
  };

  const sel = (k: keyof Answers, label: string, options: string[], optional = false) => (
    <div className="field">
      <label className="field__label" htmlFor={`a-${k}`}>{label}</label>
      <select id={`a-${k}`} className="input input--sm select" value={(a[k] as string) ?? ''} onChange={(e) => set(k, (e.target.value || undefined) as never)}>
        {optional && <option value="">— not answered —</option>}
        {options.map((o) => <option key={o} value={o}>{lab(o)}</option>)}
      </select>
    </div>
  );
  const checks = (k: 'interests' | 'teachingQuals', label: string, options: string[]) => (
    <div className="field">
      <span className="field__label" id={`a-${k}`}>{label}</span>
      <div role="group" aria-labelledby={`a-${k}`}>
        {options.map((o) => {
          const cur = (a[k] as string[]) ?? [];
          return (
            <label key={o} className="check">
              <input type="checkbox" checked={cur.includes(o)} onChange={(e) => set(k, e.target.checked ? [...cur, o] : cur.filter((x) => x !== o))} /> {lab(o)}
            </label>
          );
        })}
      </div>
    </div>
  );

  return (
    <>
      <PageHead eyebrow="Diagnostics" title="Recommender tester">
        Runs the real recommender on any answers and shows why each role ranked where it did. Nothing is saved.
      </PageHead>
      <form className="card card--soft" onSubmit={run} aria-labelledby="ans-h">
        <h2 id="ans-h">Answers</h2>
        <div className="form-grid" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(12rem, 1fr))' }}>
          {sel('qualification', 'Qualification', meta.answers.qualification)}
          {trades.length > 0 && sel('trade', a.qualification === 'iti' ? 'ITI trade' : 'Diploma branch', trades, true)}
          {degree && sel('subject', 'Degree subject', meta.answers.subject, true)}
          {sel('english', 'English', meta.answers.english)}
          {sel('device', 'Device', meta.answers.device)}
          <CityPicker value={a.cityId ?? ''} onChange={(id) => set('cityId', id)} />
          {sel('relocation', 'Can move to', meta.answers.relocation)}
          {sel('hours', 'Hours a week', meta.answers.hours)}
          {sel('budget', 'Budget', meta.answers.budget)}
          <div className="field">
            <label className="field__label" htmlFor="a-role">Selected role (roleId)</label>
            <select id="a-role" className="input input--sm select" value={roleId} onChange={(e) => setRoleId(e.target.value)}>
              <option value="">— top role —</option>
              {meta.roles.map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
            </select>
          </div>
        </div>
        <div className="form-grid" style={{ marginTop: '1rem' }}>
          {checks('interests', 'Interests', meta.answers.interests)}
          {checks('teachingQuals', 'Teaching qualifications', meta.answers.teaching_quals)}
          <div className="span2">
            <MultiSelect
              label="Skills already held" value={a.skills ?? []} onChange={(v) => set('skills', v)}
              hint={allSkills ? 'All skills (learners only see the onboarding checklist).' : 'Onboarding checklist skills.'}
              options={meta.skills.filter((s) => allSkills || s.onboarding).map((s) => ({ id: s.id, label: s.label }))}
            />
            <label className="check"><input type="checkbox" checked={allSkills} onChange={(e) => setAllSkills(e.target.checked)} /> Show all skills</label>
          </div>
        </div>
        <div className="actions">
          <button type="submit" className="pill pill--dark" disabled={busy || !a.cityId}><span className="pill__label">{busy ? 'Running…' : 'Run recommender'}</span><Badge /></button>
          <button type="button" className="pill pill--light" onClick={() => { setA(DEFAULTS); setRoleId(''); }}>Reset answers</button>
          {busy && <InlineLoading label="Running" />}
        </div>
      </form>
      {err && <ErrorBox error={err} />}
      {res && <Results res={res} onPickRole={(id) => { setRoleId(id); }} />}
    </>
  );
}

function CityPicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const [q, setQ] = useState('');
  const dq = useDebounced(q, 250);
  const [items, setItems] = useState<City[]>([]);
  const [status, setStatus] = useState('');
  useEffect(() => {
    if (!dq.trim()) { setItems([]); setStatus(''); return; }
    let live = true;
    setStatus('Searching…');
    api.cities(dq).then((r) => { if (live) { setItems(r); setStatus(r.length ? `${r.length} cities` : 'No city found'); } }, () => live && setStatus('Search failed'));
    return () => { live = false; };
  }, [dq]);
  return (
    <div className="field" style={{ position: 'relative' }}>
      <label className="field__label" htmlFor="a-city">City <span className="muted mono">{value}</span></label>
      <input id="a-city" className="input input--sm" type="search" value={q} placeholder="Type to search (e.g. jai)" autoComplete="off"
        onChange={(e) => setQ(e.target.value)} aria-describedby="a-city-s" />
      <span id="a-city-s" className="visually-hidden" aria-live="polite">{status}</span>
      {items.length > 0 && (
        <ul className="combo__list" aria-label="Matching cities" style={{ position: 'absolute', top: '100%', left: 0, right: 0, zIndex: 5 }}>
          {items.map((c) => (
            <li key={c.id}>
              <button type="button" className="combo__opt" style={{ width: '100%', border: 0, background: 'none', textAlign: 'left' }}
                onClick={() => { onChange(c.id); setQ(''); setItems([]); }}>
                {c.name.en}, <span className="muted">&nbsp;{c.state.en}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Results({ res, onPickRole }: { res: DebugResult; onPickRole: (id: string) => void }) {
  const { roadmap: r, debug: d } = res;
  const [open, setOpen] = useState<string | null>(r.selectedRoleId);
  useEffect(() => {
    setOpen(r.selectedRoleId);
  }, [r.selectedRoleId]);
  const maxScore = useMemo(() => Math.max(0.0001, ...d.roles.map((x) => Math.abs(x.score))), [d.roles]);
  const maxComp = useMemo(() => Math.max(0.0001, ...d.roles.flatMap((x) => x.components.map((c) => Math.abs(c.contribution)))), [d.roles]);
  const openRole = d.roles.find((x) => x.role_id === open);
  return (
    <section aria-labelledby="res-h">
      <h2 id="res-h">Result</h2>
      <ul className="tiles">
        <li className="tile"><div className="tile__label">Selected role</div><div className="tile__value" style={{ fontSize: '1.125rem' }}>{r.roles.find((x) => x.roleId === r.selectedRoleId)?.title.en ?? '—'}</div></li>
        <li className="tile"><div className="tile__label">Total weeks</div><div className="tile__value">{r.totalWeeks}</div><div className="tile__sub">{r.weeklyHours} h/week</div></li>
        <li className="tile"><div className="tile__label">Total cost</div><div className="tile__value">{inr(r.totalCostInr)}</div><div className="tile__sub">budget cap {inr(d.budget_cap_inr)}</div></li>
        <li className="tile"><div className="tile__label">Roles</div><div className="tile__value">{r.roles.length}</div><div className="tile__sub">shown of {d.roles.length} eligible, {d.excluded.length} excluded</div></li>
      </ul>
      {r.notes.length > 0 && (
        <div className="alert alert--info"><strong>Notes shown to the learner</strong><ul>{r.notes.map((n, i) => <li key={i}>{n.en}</li>)}</ul></div>
      )}
      <div className="grid2">
        <div className="card">
          <h2>Skills held</h2>
          <dl className="kv">
            <dt>Ticked</dt><dd>{d.held_skills.ticked.join(', ') || '—'}</dd>
            {d.held_skills.ignored_ticked.length > 0 && <><dt>Ignored</dt><dd>{d.held_skills.ignored_ticked.join(', ')}</dd></>}
            <dt>Implied</dt><dd>{d.held_skills.implied_rules.length ? d.held_skills.implied_rules.map((x) => `${x.rule} → ${x.skills.join(', ') || '(none known)'}`).join('; ') : '—'}</dd>
            <dt>All (with prerequisites)</dt><dd>{d.held_skills.all.join(', ') || '—'}</dd>
          </dl>
        </div>
        <div className="card">
          <h2>Area &amp; budget</h2>
          <dl className="kv">
            <dt>Area</dt><dd>{d.area.label} ({d.area.cities} cities{d.area.widened ? ', widened' : ''})</dd>
            <dt>Demand data</dt><dd>{d.area.has_data ? `${d.area.data_cities.join(', ')} · ${d.area.window_days}-day window` : 'none (demand is neutral 0.5)'}</dd>
            <dt>Weekly hours</dt><dd>{d.weekly_hours}</dd>
            <dt>Weights</dt><dd className="mono">{Object.entries(d.config.weights).map(([k, v]) => `${k} ${v}`).join(' · ')}</dd>
            <dt>Penalties</dt><dd className="mono">{Object.entries(d.config.penalties).map(([k, v]) => `${k} ${v}`).join(' · ')}</dd>
          </dl>
        </div>
      </div>

      <h2>Eligible roles, ranked</h2>
      <p className="muted" style={{ marginTop: 0 }}>Score = sum of weighted components. Pick a role to see its breakdown and course path.</p>
      <div className="table-wrap">
        <table className="t">
          <thead><tr><th className="num">#</th><th>Role</th><th>Fit</th><th>Score</th><th>Demand</th><th>Gap</th><th className="num">Weeks</th><th className="num">Cost</th></tr></thead>
          <tbody>
            {d.roles.map((x) => (
              <tr key={x.role_id} className={x.role_id === open ? 'is-selected' : undefined}>
                <td className="num">{x.rank}</td>
                <td>
                  <button type="button" className="rowbtn" aria-expanded={x.role_id === open} onClick={() => setOpen(x.role_id === open ? null : x.role_id)}>{x.title}</button>
                  <span className="sub">
                    {x.shown ? (x.selected ? 'selected · shown' : 'shown') : 'not shown'}
                    {x.blocked_required.length > 0 && ` · blocked: ${x.blocked_required.join(', ')}`}
                    {x.subject_match && ` · subject ${x.subject_match}`}{x.trade_match && ` · trade ${x.trade_match}`}
                  </span>
                </td>
                <td>{x.fit === 'good' ? <span className="chip chip--ok">good</span> : <span className="chip chip--warn">stretch</span>}</td>
                <td>
                  <div className="score" title={x.components.map((c) => `${c.name}: ${c.contribution}`).join('\n')}>
                    <div className="score__track"><div className="score__fill" style={{ width: `${Math.max(0, (100 * x.score) / maxScore)}%`, background: x.score < 0 ? 'var(--danger)' : undefined }} /></div>
                    <span className="score__val">{x.score.toFixed(3)}</span>
                  </div>
                </td>
                <td style={{ maxWidth: '16rem' }}><span className="sub" style={{ color: 'var(--fg)' }}>{x.demand.text}</span>{!x.demand.sampled && <span className="chip chip--warn">not sampled</span>}</td>
                <td>{x.need.length} to learn</td>
                <td className="num">{x.plan.total_weeks}</td>
                <td className="num">{inr(x.plan.total_cost_inr)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {openRole && <RoleDetail role={openRole} maxComp={maxComp} onUse={() => onPickRole(openRole.role_id)} />}

      <h2>Excluded roles</h2>
      {d.excluded.length === 0 ? <Empty>No role was excluded for these answers.</Empty> : (
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>Role</th><th>Rule</th><th>Detail</th></tr></thead>
            <tbody>
              {d.excluded.map((x) => (
                <tr key={x.role_id}><td>{x.title}<span className="sub mono">{x.role_id}</span></td><td>{x.reason_text}<span className="sub mono">{x.reason}</span></td><td>{x.detail}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function RoleDetail({ role, maxComp, onUse }: { role: DebugRole; maxComp: number; onUse: () => void }) {
  const p = role.plan;
  return (
    <section className="card" style={{ marginTop: '1rem' }} aria-labelledby="rd-h">
      <div className="panel__head">
        <h2 id="rd-h">{role.title} <span className="muted mono" style={{ fontSize: '0.875rem' }}>{role.role_id}</span></h2>
        {!role.selected && <button type="button" className="pill pill--outline pill--sm" onClick={onUse}>Use as roleId</button>}
      </div>
      <div className="grid2">
        <div>
          <h3 className="h3">Score components</h3>
          <div role="table" aria-label="Score components">
            {role.components.map((c) => {
              const w = (50 * Math.abs(c.contribution)) / maxComp;
              return (
                <div key={c.name} className="comp" role="row">
                  <span className="comp__name" role="cell">{c.name}</span>
                  <span className="comp__axis" role="cell" title={`value ${c.value} × weight ${c.weight}`}>
                    {c.contribution !== 0 && <span className={`comp__bar comp__bar--${c.contribution > 0 ? 'pos' : 'neg'}`} style={{ width: `${w}%` }} />}
                  </span>
                  <span className="comp__num" role="cell">{c.contribution > 0 ? '+' : ''}{c.contribution.toFixed(3)}</span>
                </div>
              );
            })}
            <div className="comp" role="row"><strong role="cell">total</strong><span role="cell" /><strong className="comp__num" role="cell">{role.score.toFixed(3)}</strong></div>
          </div>
          <p className="muted" style={{ fontSize: '0.875rem', marginTop: '0.5rem' }}>Value × weight; penalties are negative. Hover a bar for the raw value.</p>
        </div>
        <div>
          <h3 className="h3">Demand &amp; gap</h3>
          <dl className="kv">
            <dt>Postings</dt><dd>local {role.demand.local} · area {role.demand.total} · weighted {role.demand.weighted} · normalised {role.demand.normalised}</dd>
            <dt>Sampled</dt><dd>{role.demand.sampled ? 'yes' : 'no (neutral demand used)'}{role.demand.home_sampled ? '' : ' · home city not searched'}</dd>
            <dt>Has</dt><dd>{role.have.join(', ') || '—'}</dd>
            <dt>Needs</dt><dd>{role.need.join(', ') || '—'}</dd>
            <dt>Hours</dt><dd>{p.total_hours} h (readiness target {p.readiness_target_hours} h, budget {p.max_training_hours || 'none'} h)</dd>
            {p.trimmed.length > 0 && <><dt>Trimmed</dt><dd>{p.trimmed.join(', ')}</dd></>}
            {p.uncovered.length > 0 && <><dt>Uncovered</dt><dd>{p.uncovered.join(', ')}</dd></>}
            {p.schedule_blocked.length > 0 && <><dt>Schedule-blocked</dt><dd>{p.schedule_blocked.join(', ')}</dd></>}
            {p.constrained.length > 0 && <><dt>Constrained</dt><dd>{p.constrained.join(', ')}</dd></>}
          </dl>
        </div>
      </div>
      <h3 className="h3" style={{ marginTop: '1rem' }}>Course path</h3>
      {p.courses.length === 0 ? <Empty>No courses on this path.</Empty> : (
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th className="num">#</th><th>Course</th><th className="num">Hours</th><th className="num">Weeks</th><th className="num">Cost</th><th>Notes</th></tr></thead>
            <tbody>
              {p.courses.map((c, i) => (
                <tr key={c.id}>
                  <td className="num">{i + 1}</td>
                  <td><a href={`#/courses?id=${encodeURIComponent(c.id)}&q=${encodeURIComponent(c.id)}`}>{c.title}</a><span className="sub">{c.provider} · {c.mode} · {c.languages.join('/')} · {c.device} · {c.recognition ?? 'completion'}</span></td>
                  <td className="num">{c.total_hours}</td>
                  <td className="num">{c.weeks}</td>
                  <td className="num">{inr(c.cost_inr)}</td>
                  <td style={{ fontSize: '0.875rem' }}>
                    {c.topup && <span className="chip chip--accent">top-up</span>}{' '}
                    {c.after.length > 0 && <>after {c.after.join(', ')}. </>}
                    {c.why_paid && <>Why paid: {c.why_paid} </>}
                    {c.free_alternative_id && <>Free alternative: <span className="mono">{c.free_alternative_id}</span></>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {p.notes.length > 0 && <ul>{p.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
      <details className="more" style={{ marginTop: '0.75rem' }}>
        <summary>Course-selection trace ({p.trace.length} steps)</summary>
        <ol className="trace">{p.trace.map((t, i) => <li key={i} className="mono">{t}</li>)}</ol>
      </details>
    </section>
  );
}
