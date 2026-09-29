import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { useMeta } from '../App';
import { api, ApiError } from '../api';
import { Badge, ErrorBox, Field, InlineLoading, Loading, MultiSelect, useToast, when } from '../components/ui';
import { useAsync } from '../hooks';
import type { CourseDetail, CourseRecord } from '../types';

type FormVal = string | boolean | string[];
type Form = Record<string, FormVal>;

const TEXT = ['title_en', 'title_hi', 'url', 'cost_note_en', 'cost_note_hi', 'credential_en', 'credential_hi', 'why_paid_en', 'why_paid_hi', 'notes', 'free_alternative_id', 'verified_at'];
const INT = ['cost_inr', 'level', 'monthly_inr', 'yearly_inr', 'years', 'free_trial_days'];
const FLOAT = ['total_hours', 'schedule_hours_per_week'];
const SELECT = ['device', 'mode', 'recognition', 'cost_type'];
const BOOL = ['verified', 'active'];
/** true / false / empty (= not set) */
const TRI = ['cost_estimate', 'financial_aid', 'audit_free'];
const LIST = ['languages', 'skills', 'fields'];
const ALL = [...TEXT, ...INT, ...FLOAT, ...SELECT, ...BOOL, ...TRI, ...LIST, 'prerequisites', 'months'];

function toForm(c: CourseRecord): Form {
  const f: Form = {};
  for (const k of ALL) {
    const v = c[k];
    if (BOOL.includes(k)) f[k] = Boolean(v);
    else if (LIST.includes(k)) f[k] = Array.isArray(v) ? (v as string[]) : [];
    else if (TRI.includes(k)) f[k] = v == null ? '' : v ? 'yes' : 'no';
    else if (k === 'prerequisites') f[k] = ((v as string[]) || []).join(', ');
    else if (k === 'months') f[k] = Array.isArray(v) ? v.join('–') : '';
    else f[k] = v == null ? '' : String(v);
  }
  return f;
}

function toApi(k: string, v: FormVal): unknown {
  if (BOOL.includes(k)) return Boolean(v);
  if (k === 'languages') {
    const arr = v as string[];
    return arr.length ? ['hi', 'en'].filter((x) => arr.includes(x)) : null;
  }
  if (LIST.includes(k)) return [...(v as string[])].sort();
  if (k === 'prerequisites') return String(v).split(/[\s,]+/).map((x) => x.trim()).filter(Boolean).sort();
  if (TRI.includes(k)) return v === '' ? null : v === 'yes';
  if (k === 'months') {
    const s = String(v).trim();
    if (!s) return null;
    const parts = s.split(/\s*(?:–|-|,|to)\s*/).filter(Boolean);
    return parts.length === 2 && parts.every((p) => /^\d+$/.test(p)) ? parts.map(Number) : s; // the server explains a bad value
  }
  const s = String(v).trim();
  if (INT.includes(k) || FLOAT.includes(k)) return s === '' ? null : Number(s);
  return s === '' ? null : s;
}

function diff(orig: Form, cur: Form): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const k of ALL) {
    const a = toApi(k, orig[k]);
    const b = toApi(k, cur[k]);
    if (JSON.stringify(a) !== JSON.stringify(b)) out[k] = b;
  }
  return out;
}

export function CourseEditor({ id, onClose, onSaved }: { id: string; onClose: () => void; onSaved: () => void }) {
  const detail = useAsync(() => api.course(id), [id]);
  const headRef = useRef<HTMLHeadingElement>(null);
  useEffect(() => { headRef.current?.focus(); }, [id]);
  return (
    <aside className="panel" aria-labelledby="edit-title">
      <div className="panel__head">
        <div>
          <span className="eyebrow"><span className="eyebrow__dot" aria-hidden="true" />Course record</span>
          <h2 id="edit-title" ref={headRef} tabIndex={-1}>Edit course</h2>
        </div>
        <button type="button" className="pill pill--outline pill--sm" onClick={onClose}>Close</button>
      </div>
      {detail.loading && !detail.data && <Loading />}
      {detail.error && <ErrorBox error={detail.error} onRetry={detail.reload} />}
      {detail.data && (
        <EditorBody key={`${detail.data.course.id}:${detail.data.course.updated_at}`} detail={detail.data} setDetail={detail.setData} onSaved={onSaved} reload={detail.reload} />
      )}
    </aside>
  );
}

function EditorBody({ detail, setDetail, onSaved, reload }: { detail: CourseDetail; setDetail: (d: CourseDetail) => void; onSaved: () => void; reload: () => void }) {
  const meta = useMeta();
  const toast = useToast();
  const c = detail.course;
  const orig = useMemo(() => toForm(c), [c]);
  const [form, setForm] = useState<Form>(orig);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [warnings, setWarnings] = useState<string[]>(detail.warnings ?? []);
  const [saving, setSaving] = useState(false);
  const [topError, setTopError] = useState<string | null>(null);
  const changes = diff(orig, form);
  const dirty = Object.keys(changes).length > 0;

  const set = (k: string) => (v: FormVal) => setForm((f) => ({ ...f, [k]: v }));
  const err = (k: string) => errors[k]?.join(' ');
  const mark = (k: string) => (k in changes ? <span className="changed-dot" title="changed" aria-label="(changed)" /> : null);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    if (!dirty) return;
    setSaving(true);
    setErrors({});
    setTopError(null);
    try {
      const res = await api.patchCourse(c.id, changes);
      setWarnings(res.warnings ?? []);
      setDetail(res);
      toast(res.changed && res.changed.length ? `Saved ${c.id}: ${res.changed.join(', ')}` : 'Nothing changed.');
      onSaved();
    } catch (ex) {
      if (ex instanceof ApiError && ex.status === 422) {
        setErrors(ex.errors);
        setTopError('Some fields need fixing (see below).');
      } else if (ex instanceof ApiError && ex.status === 401) {
        /* App shows the login screen */
      } else {
        setTopError(ex instanceof Error ? ex.message : 'Save failed.');
        toast('Save failed.', 'error');
      }
    } finally {
      setSaving(false);
    }
  };

  const removeOverride = async () => {
    if (!window.confirm('Stop re-applying the admin edits for this course? The file values come back on the next `load courses`.')) return;
    try {
      const r = await api.deleteOverride(c.id);
      toast(r.note);
      reload();
      onSaved();
    } catch (ex) {
      toast(ex instanceof Error ? ex.message : 'Failed', 'error');
    }
  };

  const text = (k: string, label: string, opts: { hint?: string; lang?: string; area?: boolean; span2?: boolean; type?: string } = {}) => (
    <Field label={label} error={err(k)} hint={opts.hint} className={opts.span2 ? 'span2' : undefined}>
      {(fid, desc) => opts.area ? (
        <textarea id={fid} className="input" lang={opts.lang} value={form[k] as string} onChange={(e) => set(k)(e.target.value)} aria-invalid={!!err(k)} aria-describedby={desc} />
      ) : (
        <input id={fid} className="input input--sm" type={opts.type ?? 'text'} lang={opts.lang} value={form[k] as string} onChange={(e) => set(k)(e.target.value)} aria-invalid={!!err(k)} aria-describedby={desc} />
      )}
    </Field>
  );
  const num = (k: string, label: string, hint?: string) => (
    <Field label={label} error={err(k)} hint={hint}>
      {(fid, desc) => <input id={fid} className="input input--sm" inputMode="decimal" value={form[k] as string} onChange={(e) => set(k)(e.target.value)} aria-invalid={!!err(k)} aria-describedby={desc} />}
    </Field>
  );
  const select = (k: string, label: string, options: (string | number)[], empty = 'unknown') => (
    <Field label={label} error={err(k)}>
      {(fid, desc) => (
        <select id={fid} className="input input--sm select" value={form[k] as string} onChange={(e) => set(k)(e.target.value)} aria-invalid={!!err(k)} aria-describedby={desc}>
          {empty && <option value="">— {empty} —</option>}
          {options.map((o) => <option key={o} value={String(o)}>{o}</option>)}
        </select>
      )}
    </Field>
  );
  const group = (legend: string, keys: string[], children: ReactNode) => (
    <fieldset className="fieldset">
      <legend>{legend}{keys.some((k) => k in changes) && <span className="changed-dot" aria-label="(has changes)" />}</legend>
      <div className="form-grid">{children}</div>
    </fieldset>
  );

  return (
    <>
      <p style={{ margin: '0.5rem 0 0' }}><strong>{c.title_en}</strong> <span className="muted">· {c.provider}</span></p>
      <div className="chips" style={{ marginTop: '0.5rem', display: 'flex', flexWrap: 'wrap' }}>
        {detail.recommendable ? <span className="chip chip--ok">Recommendable</span> : <span className="chip chip--danger">Not recommendable</span>}
        {detail.missing.map((m) => <span key={m} className="chip chip--warn">missing {m}</span>)}
        {!c.active && <span className="chip chip--danger">inactive</span>}
        {detail.override && <span className="chip chip--dark">has admin override</span>}
      </div>
      <dl className="kv">
        <dt>ID</dt><dd className="mono">{c.id}</dd>
        <dt>Source file</dt><dd className="mono">{c.origin}</dd>
        <dt>Source</dt><dd>{c.source}{c.source_url && <> · <a href={c.source_url} target="_blank" rel="noreferrer noopener">source page</a></>}</dd>
        <dt>Link</dt><dd><a href={c.url} target="_blank" rel="noreferrer noopener" className="break">{c.url}</a></dd>
        {detail.override && <><dt>Override</dt><dd>{Object.keys(detail.override.fields).join(', ')} · by {detail.override.updated_by ?? '?'} · {when(detail.override.updated_at)}</dd></>}
      </dl>
      {warnings.length > 0 && (
        <div className="alert alert--warn" role="status" style={{ marginTop: '1rem' }}>
          <strong>Warnings</strong>
          <ul>{warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        </div>
      )}
      <form onSubmit={save} noValidate>
        {topError && <p className="alert alert--error" role="alert" style={{ marginTop: '1rem' }}>{topError}</p>}
        {Object.entries(errors).filter(([k]) => !ALL.includes(k)).map(([k, v]) => (
          <p key={k} className="alert alert--error">{k}: {v.join(' ')}</p>
        ))}
        {group('Title & link', ['title_en', 'title_hi', 'url', 'active'], <>
          {text('title_en', 'Title (English)', { lang: 'en' })}
          {text('title_hi', 'Title (Hindi)', { lang: 'hi', hint: 'May repeat the English title if none exists' })}
          {text('url', 'Course URL', { span2: true, type: 'url' })}
          <label className="check span2"><input type="checkbox" checked={form.active as boolean} onChange={(e) => set('active')(e.target.checked)} /> Active (inactive courses are never recommended){mark('active')}</label>
        </>)}
        {group('Cost', ['cost_inr', 'cost_note_en', 'cost_note_hi', 'free_alternative_id', 'why_paid_en', 'why_paid_hi'], <>
          {num('cost_inr', 'Total cost (₹)', '0 = free, empty = unknown. Always the TOTAL for the whole course')}
          {text('free_alternative_id', 'Free alternative (course id)', { hint: 'For paid courses: closest free course' })}
          {text('cost_note_en', 'Cost note (English)', { lang: 'en' })}
          {text('cost_note_hi', 'Cost note (Hindi)', { lang: 'hi' })}
          {text('why_paid_en', 'Why paid (English)', { lang: 'en', area: true })}
          {text('why_paid_hi', 'Why paid (Hindi)', { lang: 'hi', area: true })}
        </>)}
        {group('How the total is made up (paid courses)', ['cost_type', 'cost_estimate', 'monthly_inr', 'months', 'yearly_inr', 'years', 'free_trial_days', 'financial_aid', 'audit_free'], <>
          {select('cost_type', 'Cost type', meta.course_enums.cost_type ?? ['one_time', 'subscription', 'per_exam', 'per_year'], 'one_time (default)')}
          {select('cost_estimate', 'Total is an estimate?', ['yes', 'no'], 'not set')}
          {num('monthly_inr', 'Monthly price (₹)', 'subscription only')}
          {text('months', 'Months (min–max)', { hint: 'subscription only, e.g. 3–6. Total ≈ monthly × months' })}
          {num('yearly_inr', 'Fee per year (₹)', 'per_year only')}
          {num('years', 'Years', 'per_year only. Total ≈ fee per year × years')}
          {num('free_trial_days', 'Free trial (days)', '“Enroll for free” trial length, if any')}
          {select('financial_aid', 'Financial aid can make it free?', ['yes', 'no'], 'not set')}
          {select('audit_free', 'Free to watch without certificate?', ['yes', 'no'], 'not set')}
        </>)}
        {group('Format', ['total_hours', 'languages', 'device', 'mode', 'schedule_hours_per_week', 'level'], <>
          {num('total_hours', 'Total hours', 'Empty = unknown')}
          {select('level', 'Level', meta.course_enums.level, '')}
          {select('device', 'Device', meta.course_enums.device)}
          {select('mode', 'Mode', meta.course_enums.mode, 'online (default)')}
          {num('schedule_hours_per_week', 'Centre hours / week', 'in_person / blended only (0–60]')}
          <div className="field">
            <span className="field__label" id="lang-l">Languages{mark('languages')}</span>
            <div role="group" aria-labelledby="lang-l">
              {meta.course_enums.languages.map((l) => (
                <label key={l} className="check">
                  <input type="checkbox" checked={(form.languages as string[]).includes(l)}
                    onChange={(e) => set('languages')(e.target.checked ? [...(form.languages as string[]), l] : (form.languages as string[]).filter((x) => x !== l))} />
                  {l === 'hi' ? 'Hindi' : 'English'}
                </label>
              ))}
            </div>
            {err('languages') && <p className="field__error">{err('languages')}</p>}
          </div>
        </>)}
        {group('Credential', ['credential_en', 'credential_hi', 'recognition'], <>
          {text('credential_en', 'Credential (English)', { lang: 'en' })}
          {text('credential_hi', 'Credential (Hindi)', { lang: 'hi' })}
          {select('recognition', 'Recognition', meta.course_enums.recognition)}
        </>)}
        {group('Skills, fields & prerequisites', ['skills', 'fields', 'prerequisites'], <>
          <div className="span2">
            <MultiSelect label="Skills taught" value={form.skills as string[]} onChange={set('skills')} error={err('skills')}
              options={meta.skills.map((s) => ({ id: s.id, label: s.name }))} />
          </div>
          <div className="span2">
            <MultiSelect label="Fields" value={form.fields as string[]} onChange={set('fields')} error={err('fields')}
              options={meta.fields.map((f) => ({ id: f.id, label: f.name }))} />
          </div>
          {text('prerequisites', 'Prerequisite course ids', { span2: true, hint: 'Comma-separated course ids' })}
        </>)}
        {group('Verification', ['verified', 'verified_at', 'notes'], <>
          <label className="check"><input type="checkbox" checked={form.verified as boolean} onChange={(e) => set('verified')(e.target.checked)} /> Verified by a person{mark('verified')}</label>
          {text('verified_at', 'Verified on', { type: 'date' })}
          {text('notes', 'Notes', { area: true, span2: true, hint: 'Unverified courses must say what needs checking' })}
        </>)}
        <div className="sticky-actions">
          <button type="submit" className="pill pill--dark" disabled={!dirty || saving}><span className="pill__label">{saving ? 'Saving…' : dirty ? `Save ${Object.keys(changes).length} change${Object.keys(changes).length > 1 ? 's' : ''}` : 'No changes'}</span>{dirty && <Badge />}</button>
          {dirty && <button type="button" className="pill pill--light" onClick={() => { setForm(orig); setErrors({}); setTopError(null); }}>Discard</button>}
          {saving && <InlineLoading label="Saving" />}
        </div>
      </form>

      <section aria-labelledby="hist" style={{ marginTop: '1.5rem' }}>
        <h3 id="hist" className="h3">Edit history</h3>
        {detail.audit.length === 0 ? <p className="muted">No admin edits yet.</p> : (
          <ul className="list-plain">
            {detail.audit.map((a) => (
              <li key={a.id} style={{ display: 'block' }}>
                <div><strong>{a.action}</strong> by {a.username ?? 'unknown'} · <span className="muted">{when(a.at)}</span></div>
                {a.after && Object.keys(a.after).map((k) => (
                  <div key={k} style={{ fontSize: '0.875rem' }}>
                    <span className="mono">{k}</span>: <span className="muted">{JSON.stringify(a.before?.[k] ?? null)}</span> → {JSON.stringify(a.after?.[k])}
                  </div>
                ))}
                {!a.after && a.before && <div className="muted" style={{ fontSize: '0.875rem' }}>removed override of {Object.keys(a.before).join(', ')}</div>}
              </li>
            ))}
          </ul>
        )}
        {detail.override && (
          <div className="actions">
            <button type="button" className="pill pill--danger-outline pill--outline pill--sm" onClick={removeOverride}>Remove override…</button>
          </div>
        )}
      </section>
    </>
  );
}
