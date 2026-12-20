// #/org: for organisations (NGOs, skill centres, self-help groups...). Staff sign in with their email + 6-digit code.
// No organisation yet: register one (it waits for the Raasta team's approval). Approved: the learners who picked this
// organisation or were added by staff, with their goal and progress; add a learner, help one on this device, reset a
// forgotten PIN, take someone off the list, download a report (CSV), and (admins) invite or remove staff.
import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import * as api from '../api';
import type { Bilingual } from '../api';
import { useAccount } from '../store/account';
import { isMinor } from '../lib/age';
import { ORG_KINDS, orgs, pinOk, prettyCode, type MyOrg, type NewOrg, type OrgKind, type OrgLearner, type OrgRole, type StaffRow } from '../lib/orgs';
import { reportCsv, summarise } from '../lib/learner-summary';
import { navigate } from '../lib/router';
import { PageTitle } from '../components/PageTitle';
import { Chip, Eyebrow } from '../components/Bits';
import { Pill, PillLink } from '../components/PillButton';
import { ChoiceGroup, FieldError, TextField } from '../components/Form';
import { StateView } from '../components/StateView';
import { EmailSignIn } from './Account';
import { orgErr } from './Card';

export default function Org() {
  const { t } = useI18n();
  const acc = useAccount();
  useEffect(() => acc.wake(), [acc]);
  if (!acc.enabled) return <div className="shell narrow page"><StateView kind="empty" title={t('account.offTitle')} body={t('account.offBody')} /></div>;
  if (!acc.ready) return <div className="shell narrow page"><p className="muted">{t('state.loading.title')}</p></div>;
  if (acc.card && !acc.helping)
    return (
      <section className="shell narrow page">
        <PageTitle>{t('org.title')}</PageTitle>
        <p className="lead">{t('org.cardFirst')}</p>
        <PillLink to="/card" arrow>{t('menu.card')}</PillLink>
      </section>
    );
  if (!acc.user)
    return (
      <section className="shell narrow page org">
        <Eyebrow>{t('org.eyebrow')}</Eyebrow>
        <PageTitle>{t('org.title')}</PageTitle>
        <p className="lead">{t('org.lead')}</p>
        <ul className="account__why">
          {(['w1', 'w2', 'w3', 'w4'] as const).map((k) => <li key={k}>{t(`org.why.${k}`)}</li>)}
        </ul>
        <h2 className="h3">{t('org.signInTitle')}</h2>
        <EmailSignIn staff />
      </section>
    );
  return <Portal />;
}

function Portal() {
  const { t } = useI18n();
  const acc = useAccount();
  const [list, setList] = useState<MyOrg[]>();
  const [err, setErr] = useState<string>();
  const [pick, setPick] = useState<string>();
  const [registering, setRegistering] = useState(false);
  const load = useCallback(async () => {
    setErr(undefined);
    try {
      const r = await orgs()!.myOrgs();
      setList(r);
      setPick((p) => p ?? r[0]?.id);
    } catch (x) {
      setErr(orgErr(t, x));
    }
  }, [t]);
  useEffect(() => void load(), [load]);

  const org = list?.find((o) => o.id === pick);
  return (
    <section className="shell page org">
      <Eyebrow>{t('org.eyebrow')}</Eyebrow>
      <PageTitle>{org && !registering ? org.name : t('org.title')}</PageTitle>
      <p className="muted">{t('org.signedInAs', { email: acc.user!.email })}</p>
      {err && <div role="alert" className="stack"><FieldError>{err}</FieldError><Pill variant="light" onClick={load}>{t('common.retry')}</Pill></div>}
      {!list && !err && <p className="muted">{t('state.loading.title')}</p>}
      {list && (registering || list.length === 0) && (
        <RegisterOrg onDone={async (id) => { setRegistering(false); setPick(id); await load(); }} onCancel={list.length ? () => setRegistering(false) : undefined} />
      )}
      {list && !registering && org && (
        <>
          {list.length > 1 && (
            <div className="actions" role="group" aria-label={t('org.switch')}>
              {list.map((o) => <Pill key={o.id} variant={o.id === pick ? 'dark' : 'light'} aria-pressed={o.id === pick} onClick={() => setPick(o.id)}>{o.name}</Pill>)}
            </div>
          )}
          {org.status === 'approved' ? <Dashboard org={org} onChanged={load} /> : <Waiting org={org} />}
          <p><button type="button" className="text-link" onClick={() => setRegistering(true)}>{t('org.registerAnother')}</button></p>
        </>
      )}
    </section>
  );
}

function Waiting({ org }: { org: MyOrg }) {
  const { t } = useI18n();
  return (
    <div className={`card stack ${org.status === 'suspended' ? 'card--danger' : 'card--accent'}`}>
      <p className="h3">{t(`org.status.${org.status}`)}</p>
      <p>{t(`org.status.${org.status}Body`)}</p>
    </div>
  );
}

function RegisterOrg({ onDone, onCancel }: { onDone(id: string): void; onCancel?(): void }) {
  const { t } = useI18n();
  const [f, setF] = useState<NewOrg>({ name: '', kind: 'ngo', city: '', contactName: '', contactPhone: '', regId: '', about: '' });
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  const set = (k: keyof NewOrg) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }));
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErr(undefined);
    if (f.name.trim().length < 2 || f.city.trim().length < 2 || f.contactName.trim().length < 2) return setErr(t('org.reg.err.fill'));
    if (!agree) return setErr(t('org.reg.err.agree'));
    setBusy(true);
    try {
      onDone(await orgs()!.registerOrg(f));
    } catch (x) {
      setErr(orgErr(t, x));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="stack narrow-block" noValidate onSubmit={submit}>
      <h2 className="h3">{t('org.reg.title')}</h2>
      <p>{t('org.reg.lead')}</p>
      <div className="card stack">
        <TextField label={t('org.reg.name')} value={f.name} maxLength={120} onChange={set('name')} />
        <ChoiceGroup legend={t('org.reg.kind')} type="radio" name="kind" value={f.kind}
          options={ORG_KINDS.map((k) => ({ value: k, label: t(`org.kind.${k}`) }))} onChange={(v) => setF((x) => ({ ...x, kind: v as OrgKind }))} />
        <TextField label={t('org.reg.city')} value={f.city} maxLength={80} onChange={set('city')} />
        <TextField label={t('org.reg.contact')} hint={t('org.reg.contactHint')} value={f.contactName} maxLength={80} onChange={set('contactName')} />
        <TextField label={t('org.reg.phone')} hint={t('org.reg.optional')} type="tel" inputMode="tel" value={f.contactPhone} maxLength={20} onChange={set('contactPhone')} />
        <TextField label={t('org.reg.regId')} hint={t('org.reg.regIdHint')} value={f.regId} maxLength={60} onChange={set('regId')} />
        <TextField label={t('org.reg.about')} hint={t('org.reg.aboutHint')} value={f.about} maxLength={500} onChange={set('about')} />
      </div>
      <div className="card stack">
        <p className="h3">{t('org.terms.title')}</p>
        <ul className="org__terms">
          {(['t1', 't2', 't3', 't4', 't5'] as const).map((k) => <li key={k}>{t(`org.terms.${k}`)}</li>)}
        </ul>
        <label className="choice">
          <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
          <span className="choice__text"><span className="choice__label">{t('org.terms.agree')}</span></span>
        </label>
      </div>
      {err && <div role="alert"><FieldError>{err}</FieldError></div>}
      <div className="actions">
        <Pill type="submit" arrow disabled={busy}>{t('org.reg.submit')}</Pill>
        {onCancel && <Pill variant="light" onClick={onCancel}>{t('common.cancel')}</Pill>}
      </div>
    </form>
  );
}

type Tab = 'learners' | 'add' | 'staff';

function Dashboard({ org, onChanged }: { org: MyOrg; onChanged(): void }) {
  const { t, pick, date } = useI18n();
  const acc = useAccount();
  const [tab, setTab] = useState<Tab>('learners');
  const [rows, setRows] = useState<OrgLearner[]>();
  const [roles, setRoles] = useState<Record<string, Bilingual>>({});
  const [err, setErr] = useState<string>();
  const [q, setQ] = useState('');

  const load = useCallback(async () => {
    setErr(undefined);
    try {
      setRows(await orgs()!.orgLearners(org.id));
    } catch (x) {
      setErr(orgErr(t, x));
    }
  }, [org.id, t]);
  useEffect(() => void load(), [load]);
  useEffect(() => {
    api.listRoles().then((r) => setRoles(Object.fromEntries(r.map((x) => [x.id, x.title])))).catch(() => undefined);
  }, []);
  const role = useCallback((id?: string) => (id && roles[id] ? pick(roles[id]) : id ?? ''), [roles, pick]);

  const shown = useMemo(() => {
    const s = q.trim().toLowerCase();
    return (rows ?? []).filter((l) => !s || l.firstName.toLowerCase().includes(s) || l.cardCode.toLowerCase().includes(s.replace(/[^a-z0-9]/g, '')));
  }, [rows, q]);
  const totals = useMemo(() => {
    const all = (rows ?? []).map((l) => summarise(l.data));
    return { n: all.length, finished: all.reduce((a, s) => a + s.finished, 0), jobs: all.filter((s) => s.gotJob).length };
  }, [rows]);

  const download = () => {
    const head = ['name', 'card', 'birthYear', 'age', 'joined', 'joinedBy', 'goal', 'plans', 'started', 'finished', 'stopped', 'studyDays', 'interview', 'job', 'jobRole', 'salary', 'updated']
      .map((k) => t(`org.csv.${k}`));
    const blob = new Blob([reportCsv(rows ?? [], role, head)], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `raasta-${org.name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };

  const help = async (s: Parameters<typeof acc.startHelping>[0], to: string) => {
    await acc.startHelping(s);
    navigate(to);
  };

  return (
    <div className="stack">
      <p>{org.city} · {t(`org.kind.${org.kind}`)} · {t(`org.role.${org.role}`)}</p>
      <ul className="org__stats">
        <li><b>{totals.n}</b><span>{t('org.stats.learners')}</span></li>
        <li><b>{totals.finished}</b><span>{t('org.stats.finished')}</span></li>
        <li><b>{totals.jobs}</b><span>{t('org.stats.jobs')}</span></li>
      </ul>
      <div className="actions" role="tablist" aria-label={t('org.tabs')}>
        {(['learners', 'add', ...(org.role === 'admin' ? ['staff'] : [])] as Tab[]).map((k) => (
          <Pill key={k} role="tab" aria-selected={tab === k} variant={tab === k ? 'dark' : 'light'} onClick={() => setTab(k)}>{t(`org.tab.${k}`)}</Pill>
        ))}
      </div>

      {tab === 'learners' && (
        <div className="stack">
          <p className="muted">{t('org.learnersLead')}</p>
          <div className="row-inline wrap">
            <TextField label={t('org.search')} value={q} onChange={(e) => setQ(e.target.value)} className="org__search" />
            <Pill variant="outline" disabled={!rows?.length} onClick={download}>{t('org.download')}</Pill>
          </div>
          {err && <div role="alert"><FieldError>{err}</FieldError></div>}
          {!rows && !err && <p className="muted">{t('state.loading.title')}</p>}
          {rows && rows.length === 0 && <div className="card card--soft"><p>{t('org.empty')}</p></div>}
          <ul className="org__learners">
            {shown.map((l) => (
              <LearnerRow key={l.id} l={l} role={role} date={date}
                onHelp={async () => help(await orgs()!.openLearner(l.id), '/plans')} onChanged={() => { load(); onChanged(); }} />
            ))}
          </ul>
        </div>
      )}
      {tab === 'add' && <AddLearner org={org} onAdded={(s) => help(s, '/onboarding/want')} />}
      {tab === 'staff' && <Staff org={org} />}
    </div>
  );
}

function LearnerRow({ l, role, date, onHelp, onChanged }: {
  l: OrgLearner; role(id?: string): string; date(iso: string): string; onHelp(): Promise<void>; onChanged(): void;
}) {
  const { t } = useI18n();
  const s = summarise(l.data);
  const [mode, setMode] = useState<'pin' | 'remove'>();
  const [pin, setPin] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string>();
  const [err, setErr] = useState<string>();
  const run = async (fn: () => Promise<void>, ok?: string) => {
    setBusy(true);
    setErr(undefined);
    try {
      await fn();
      if (ok) setMsg(ok);
      setMode(undefined);
    } catch (x) {
      setErr(orgErr(t, x));
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="card org__learner">
      <div className="org__lhead">
        <p className="h3">{l.firstName}</p>
        <p className="muted">{prettyCode(l.cardCode)} · {t('org.age', { n: new Date().getFullYear() - l.birthYear })}</p>
      </div>
      <p>{s.goalRoleId ? t('org.goal', { role: role(s.goalRoleId) }) : t('org.noGoal')}</p>
      <div className="chips">
        <Chip>{t('org.chip.started', { n: s.started })}</Chip>
        <Chip tone="free">{t('org.chip.finished', { n: s.finished })}</Chip>
        {s.gotJob && <Chip tone="accent">{t('org.chip.job', { role: s.jobOther || role(s.jobRoleId) || '—' })}</Chip>}
      </div>
      <p className="muted">
        {l.selfJoined ? t('org.joinedSelf', { date: l.joinedAt ? date(l.joinedAt) : '—' }) : t('org.addedBy', { email: l.addedByEmail ?? '—', date: l.joinedAt ? date(l.joinedAt) : '—' })}
        {' · '}{t('org.updated', { date: date(l.updatedAt) })}
      </p>
      {msg && <p className="account__ok" role="status">{msg}</p>}
      {err && <div role="alert"><FieldError>{err}</FieldError></div>}
      {mode === 'pin' ? (
        <div className="stack">
          <TextField label={t('org.newPin', { name: l.firstName })} hint={t('org.newPinHint')} type="password" inputMode="numeric" pattern="[0-9]*" maxLength={4}
            className="field--pin" value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, '').slice(0, 4))} />
          <div className="actions">
            <Pill disabled={busy} onClick={() => (pinOk(pin) ? run(() => orgs()!.resetPin(l.id, pin), t('org.pinDone')) : setErr(t('org.err.bad_pin')))}>{t('org.savePin')}</Pill>
            <Pill variant="light" onClick={() => setMode(undefined)}>{t('common.cancel')}</Pill>
          </div>
        </div>
      ) : mode === 'remove' ? (
        <div className="stack">
          <p><b>{t('org.removeConfirm', { name: l.firstName })}</b></p>
          <div className="actions">
            <Pill variant="danger" disabled={busy} onClick={() => run(async () => { await orgs()!.removeLearner(l.id); onChanged(); })}>{t('org.removeYes')}</Pill>
            <Pill variant="light" onClick={() => setMode(undefined)}>{t('common.cancel')}</Pill>
          </div>
        </div>
      ) : (
        <div className="actions">
          <Pill disabled={busy} onClick={() => run(onHelp)}>{t('org.help')}</Pill>
          <Pill variant="light" onClick={() => { setMode('pin'); setPin(''); setMsg(undefined); }}>{t('org.resetPin')}</Pill>
          <button type="button" className="text-link" onClick={() => setMode('remove')}>{t('org.remove')}</button>
        </div>
      )}
    </li>
  );
}

function AddLearner({ org, onAdded }: { org: MyOrg; onAdded(s: Awaited<ReturnType<NonNullable<ReturnType<typeof orgs>>['addLearner']>>): Promise<void> }) {
  const { t } = useI18n();
  const [name, setName] = useState('');
  const [year, setYear] = useState('');
  const [pin, setPin] = useState('');
  const [read, setRead] = useState(false);
  const [guardian, setGuardian] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  const y = Number(year);
  const minor = /^\d{4}$/.test(year) && isMinor(y);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErr(undefined);
    if (!name.trim()) return setErr(t('org.err.bad_name'));
    if (!/^\d{4}$/.test(year)) return setErr(t('org.err.bad_year'));
    if (!pinOk(pin)) return setErr(t('org.err.bad_pin'));
    if (!read) return setErr(t('org.add.err.read'));
    if (minor && !guardian) return setErr(t('org.err.need_guardian'));
    setBusy(true);
    try {
      await onAdded(await orgs()!.addLearner(org.id, name, y, pin, guardian));
    } catch (x) {
      setErr(orgErr(t, x));
      setBusy(false);
    }
  };
  return (
    <form className="stack narrow-block" noValidate onSubmit={submit}>
      <p>{t('org.add.lead')}</p>
      <div className="card stack">
        <TextField label={t('cardNew.nameLabel')} hint={t('cardNew.nameHint')} value={name} maxLength={40} onChange={(e) => setName(e.target.value)} />
        <TextField label={t('org.add.year')} inputMode="numeric" pattern="[0-9]*" maxLength={4} value={year} onChange={(e) => setYear(e.target.value.replace(/\D/g, '').slice(0, 4))} />
        <TextField label={t('org.add.pin')} hint={t('org.add.pinHint')} type="password" inputMode="numeric" pattern="[0-9]*" maxLength={4} autoComplete="off"
          className="field--pin" value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, '').slice(0, 4))} />
      </div>
      <div className="card stack">
        <p className="h3">{t('org.add.readTitle')}</p>
        <p className="org__readaloud">{t('org.add.readText', { org: org.name })}</p>
        <label className="choice">
          <input type="checkbox" checked={read} onChange={(e) => setRead(e.target.checked)} />
          <span className="choice__text"><span className="choice__label">{t('org.add.readTick')}</span></span>
        </label>
        {minor && (
          <label className="choice">
            <input type="checkbox" checked={guardian} onChange={(e) => setGuardian(e.target.checked)} />
            <span className="choice__text"><span className="choice__label">{t('org.add.guardian')}</span></span>
          </label>
        )}
      </div>
      {err && <div role="alert"><FieldError>{err}</FieldError></div>}
      <Pill type="submit" arrow disabled={busy}>{t('org.add.submit')}</Pill>
    </form>
  );
}

function Staff({ org }: { org: MyOrg }) {
  const { t } = useI18n();
  const [rows, setRows] = useState<StaffRow[]>();
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<OrgRole>('staff');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  const load = useCallback(async () => {
    try {
      setRows(await orgs()!.orgStaff(org.id));
    } catch (x) {
      setErr(orgErr(t, x));
    }
  }, [org.id, t]);
  useEffect(() => void load(), [load]);
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErr(undefined);
    try {
      await fn();
      await load();
    } catch (x) {
      setErr(orgErr(t, x));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="stack narrow-block">
      <p>{t('org.staff.lead')}</p>
      <ul className="org__staff">
        {(rows ?? []).map((s) => (
          <li key={s.email} className="card">
            <p><b>{s.email}</b>{s.isMe ? ` (${t('org.staff.you')})` : ''}</p>
            <p className="muted">{t(`org.role.${s.role}`)}{s.pending ? ` · ${t('org.staff.pending')}` : ''}</p>
            {!s.isMe && <button type="button" className="text-link" disabled={busy} onClick={() => run(() => orgs()!.removeStaff(org.id, s.email))}>{t(s.pending ? 'org.staff.cancel' : 'org.staff.remove')}</button>}
          </li>
        ))}
      </ul>
      <form className="card stack" noValidate onSubmit={(e) => { e.preventDefault(); run(async () => { await orgs()!.inviteStaff(org.id, email, role); setEmail(''); }); }}>
        <TextField label={t('org.staff.email')} hint={t('org.staff.emailHint')} type="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <ChoiceGroup legend={t('org.staff.roleQ')} type="radio" name="role" value={role}
          options={(['staff', 'admin'] as const).map((r) => ({ value: r, label: t(`org.role.${r}`), desc: t(`org.roleDesc.${r}`) }))} onChange={(v) => setRole(v as OrgRole)} />
        {err && <div role="alert"><FieldError>{err}</FieldError></div>}
        <Pill type="submit" disabled={busy}>{t('org.staff.invite')}</Pill>
      </form>
    </div>
  );
}
