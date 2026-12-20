// #/card: the Raasta card. Signed out: sign in with card code + PIN (or get a card). Signed in: the card (with
// print), the organisation that can see this learner's plans (join, change or leave), sign out, delete the card.
import { useEffect, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAccount } from '../store/account';
import { OrgError, isCardCode, type OrgHit } from '../lib/orgs';
import { navigate } from '../lib/router';
import { PageTitle } from '../components/PageTitle';
import { Eyebrow } from '../components/Bits';
import { Pill, PillLink } from '../components/PillButton';
import { FieldError, TextField } from '../components/Form';
import { StateView } from '../components/StateView';
import { RaastaCard } from '../components/RaastaCard';
import { OrgPicker } from '../components/OrgPicker';

export const orgErr = (t: (k: string) => string, e: unknown) => t(`org.err.${e instanceof OrgError ? e.code : 'server'}`);

export default function Card() {
  const { t } = useI18n();
  const acc = useAccount();
  useEffect(() => acc.wake(), [acc]);
  if (!acc.enabled) return <div className="shell narrow page"><StateView kind="empty" title={t('account.offTitle')} body={t('account.offBody')} /></div>;
  if (!acc.ready) return <div className="shell narrow page"><p className="muted">{t('state.loading.title')}</p></div>;
  if (acc.helping)
    return (
      <section className="shell narrow page">
        <PageTitle>{t('card.title')}</PageTitle>
        <p className="lead">{t('card.helpingNote', { name: acc.card!.firstName })}</p>
        <PillLink to="/org" arrow>{t('help.backToOrg')}</PillLink>
      </section>
    );
  return (
    <section className="shell narrow page card-page">
      <Eyebrow>{t('card.eyebrow')}</Eyebrow>
      <PageTitle>{t(acc.card ? 'card.titleIn' : 'card.title')}</PageTitle>
      {acc.card ? <MyCard /> : acc.user ? <EmailUser /> : <SignIn />}
    </section>
  );
}

function EmailUser() {
  const { t } = useI18n();
  return (
    <div className="card stack">
      <p>{t('card.emailUser')}</p>
      <PillLink to="/account" variant="outline">{t('menu.account')}</PillLink>
    </div>
  );
}

function SignIn() {
  const { t } = useI18n();
  const acc = useAccount();
  const session = useSession();
  const hasLocal = session.status === 'adult';
  const [code, setCode] = useState('');
  const [pin, setPin] = useState('');
  const [keep, setKeep] = useState<'keep' | 'drop' | ''>('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErr(undefined);
    if (!isCardCode(code)) return setErr(t('card.err.code'));
    if (!/^\d{4}$/.test(pin)) return setErr(t('card.err.pin'));
    if (hasLocal && !keep) return setErr(t('card.err.keep'));
    setBusy(true);
    try {
      await acc.cardSignIn(code, pin, { keepLocal: keep === 'keep' });
      navigate(session.intent ?? '/plans');
    } catch (x) {
      setErr(orgErr(t, x));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <p className="lead">{t('card.lead')}</p>
      <form className="card stack" noValidate onSubmit={submit}>
        <TextField label={t('card.codeLabel')} hint={t('card.codeHint')} value={code} autoComplete="off" autoCapitalize="characters" spellCheck={false}
          className="field--code" maxLength={8} onChange={(e) => setCode(e.target.value.toUpperCase())} />
        <TextField label={t('card.pinLabel')} type="password" inputMode="numeric" pattern="[0-9]*" maxLength={4} autoComplete="off" className="field--pin"
          value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, '').slice(0, 4))} />
        {hasLocal && (
          <fieldset className="choices">
            <legend className="choices__legend">{t('card.keepQ')}</legend>
            {(['keep', 'drop'] as const).map((k) => (
              <label key={k} className={`choice ${keep === k ? 'is-checked' : ''}`}>
                <input type="radio" name="keep" checked={keep === k} onChange={() => setKeep(k)} />
                <span className="choice__text"><span className="choice__label">{t(`card.keep.${k}`)}</span></span>
              </label>
            ))}
          </fieldset>
        )}
        {err && <div role="alert"><FieldError>{err}</FieldError></div>}
        <Pill type="submit" arrow block disabled={busy}>{t('card.signIn')}</Pill>
        <p className="muted">{t('card.forgot')}</p>
      </form>
      <div className="card card--soft stack">
        <p className="h3">{t('card.noCard')}</p>
        <p>{t('card.noCardBody')}</p>
        <PillLink to="/card/new" variant="light" arrow>{t('card.getOne')}</PillLink>
      </div>
    </>
  );
}

function MyCard() {
  const { t } = useI18n();
  const acc = useAccount();
  const c = acc.card!;
  const [pick, setPick] = useState<OrgHit | null>(null);
  const [joining, setJoining] = useState(false);
  const [confirm, setConfirm] = useState<'leave' | 'out' | 'delete'>();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  const run = async (fn: () => Promise<void>, then?: () => void) => {
    setBusy(true);
    setErr(undefined);
    try {
      await fn();
      then?.();
    } catch (x) {
      setErr(orgErr(t, x));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <RaastaCard firstName={c.firstName} cardCode={c.cardCode} orgName={c.orgName} orgCity={c.orgCity} />
      <p className={acc.syncError ? 'danger-text' : 'account__ok'}>
        {acc.syncError ? t('account.syncFailed') : acc.syncing ? t('account.syncing') : t('card.saved')}
      </p>

      <div className="card stack">
        <p className="h3">{t('card.orgTitle')}</p>
        {c.orgName ? (
          <>
            <p>{t('card.orgSees', { org: c.orgName })}</p>
            {confirm === 'leave' ? (
              <div className="actions">
                <Pill variant="danger" disabled={busy} onClick={() => run(acc.cardLeaveOrg, () => setConfirm(undefined))}>{t('card.leaveYes', { org: c.orgName })}</Pill>
                <Pill variant="light" onClick={() => setConfirm(undefined)}>{t('common.cancel')}</Pill>
              </div>
            ) : (
              <button type="button" className="text-link" onClick={() => setConfirm('leave')}>{t('card.leave')}</button>
            )}
          </>
        ) : joining ? (
          <>
            <OrgPicker value={pick} onChange={setPick} />
            {pick && <p>{t('card.joinConsent', { org: `${pick.name}, ${pick.city}` })}</p>}
            <div className="actions">
              <Pill disabled={!pick || busy} onClick={() => run(() => acc.cardJoinOrg(pick!.id), () => { setJoining(false); setPick(null); })}>{t('card.joinYes')}</Pill>
              <Pill variant="light" onClick={() => { setJoining(false); setPick(null); }}>{t('common.cancel')}</Pill>
            </div>
          </>
        ) : (
          <>
            <p>{t('card.noOrg')}</p>
            <button type="button" className="text-link" onClick={() => setJoining(true)}>{t('card.join')}</button>
          </>
        )}
      </div>

      <div className="actions">
        <PillLink to="/plans" arrow>{t('card.toPlans')}</PillLink>
      </div>
      {err && <div role="alert"><FieldError>{err}</FieldError></div>}
      {confirm === 'out' || confirm === 'delete' ? (
        <div className="card card--accent stack">
          <p><b>{t(confirm === 'out' ? 'card.outConfirm' : 'card.deleteConfirm')}</b></p>
          <div className="actions">
            <Pill variant={confirm === 'delete' ? 'danger' : 'dark'} disabled={busy}
              onClick={() => run(confirm === 'out' ? acc.cardSignOut : acc.cardDelete, () => navigate('/'))}>
              {t(confirm === 'out' ? 'card.signOut' : 'card.deleteYes')}
            </Pill>
            <Pill variant="light" onClick={() => setConfirm(undefined)}>{t('common.cancel')}</Pill>
          </div>
        </div>
      ) : (
        <div className="actions">
          <Pill variant="outline" onClick={() => setConfirm('out')}>{t('card.signOut')}</Pill>
          <Pill variant="danger" onClick={() => setConfirm('delete')}>{t('card.delete')}</Pill>
        </div>
      )}
    </div>
  );
}

