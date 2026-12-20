// #/card/new: get a Raasta card (no phone number or email needed). Optionally pick the organisation that helps you,
// by its name; it then sees your plans and progress (you can leave it any time). Needs a profile on this device
// first (year of birth + privacy notice): without one, it sends the learner through "Get started" and comes back.
import { useEffect, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAccount } from '../store/account';
import { isMinor } from '../lib/age';
import { pinOk, type CardSession, type OrgHit } from '../lib/orgs';
import { navigate } from '../lib/router';
import { PageTitle } from '../components/PageTitle';
import { Eyebrow } from '../components/Bits';
import { Pill, PillLink } from '../components/PillButton';
import { FieldError, TextField } from '../components/Form';
import { StateView } from '../components/StateView';
import { RaastaCard } from '../components/RaastaCard';
import { OrgPicker } from '../components/OrgPicker';
import { orgErr } from './Card';

export default function CardNew() {
  const { t } = useI18n();
  const acc = useAccount();
  const session = useSession();
  const [made, setMade] = useState<CardSession>();
  useEffect(() => acc.wake(), [acc]);

  if (!acc.enabled) return <div className="shell narrow page"><StateView kind="empty" title={t('account.offTitle')} body={t('account.offBody')} /></div>;
  if (!acc.ready) return <div className="shell narrow page"><p className="muted">{t('state.loading.title')}</p></div>;

  if (made)
    return (
      <section className="shell narrow page card-page">
        <Eyebrow>{t('card.eyebrow')}</Eyebrow>
        <PageTitle>{t('cardNew.doneTitle', { name: made.firstName })}</PageTitle>
        <p className="lead">{t('cardNew.doneLead')}</p>
        <RaastaCard firstName={made.firstName} cardCode={made.cardCode} orgName={made.orgName} orgCity={made.orgCity} />
        <div className="card card--accent stack">
          <p><b>{t('cardNew.rememberTitle')}</b></p>
          <p>{t('cardNew.rememberBody')}</p>
        </div>
        <PillLink to={session.jobPlan || session.plans.length ? '/plans' : '/onboarding/want'} arrow block>
          {t(session.jobPlan || session.plans.length ? 'cardNew.toPlans' : 'cardNew.toQuestions')}
        </PillLink>
      </section>
    );

  if (acc.card || acc.user)
    return (
      <section className="shell narrow page">
        <PageTitle>{t('cardNew.title')}</PageTitle>
        <p className="lead">{t(acc.card ? 'cardNew.haveCard' : 'card.emailUser')}</p>
        <PillLink to={acc.card ? '/card' : '/account'} arrow>{t(acc.card ? 'menu.card' : 'menu.account')}</PillLink>
      </section>
    );

  if (session.status !== 'adult')
    return (
      <section className="shell narrow page">
        <Eyebrow>{t('card.eyebrow')}</Eyebrow>
        <PageTitle>{t('cardNew.title')}</PageTitle>
        <p className="lead">{t('cardNew.lead')}</p>
        <div className="card stack">
          <p>{t('cardNew.firstProfile')}</p>
          <Pill arrow block onClick={() => { session.setIntent('/card/new'); navigate('/birth-year'); }}>{t('cardNew.startProfile')}</Pill>
        </div>
      </section>
    );

  return <Form onMade={setMade} />;
}

function Form({ onMade }: { onMade(s: CardSession): void }) {
  const { t } = useI18n();
  const acc = useAccount();
  const session = useSession();
  const minor = isMinor(session.profile!.yearOfBirth);
  const [withOrg, setWithOrg] = useState<'yes' | 'no' | ''>('');
  const [org, setOrg] = useState<OrgHit | null>(null);
  const [name, setName] = useState('');
  const [pin, setPin] = useState('');
  const [pin2, setPin2] = useState('');
  const [agree, setAgree] = useState(false);
  const [guardian, setGuardian] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErr(undefined);
    if (!withOrg) return setErr(t('cardNew.err.orgQ'));
    if (withOrg === 'yes' && !org) return setErr(t('cardNew.err.pickOrg'));
    if (!name.trim()) return setErr(t('org.err.bad_name'));
    if (!pinOk(pin)) return setErr(t('org.err.bad_pin'));
    if (pin !== pin2) return setErr(t('cardNew.err.pinMatch'));
    if (!agree) return setErr(t('cardNew.err.agree'));
    if (minor && !guardian) return setErr(t('org.err.need_guardian'));
    setBusy(true);
    try {
      const s = await acc.cardRegister({
        firstName: name, birthYear: session.profile!.yearOfBirth, pin, orgId: withOrg === 'yes' ? org!.id : null, guardianConsent: guardian,
      });
      session.setIntent(undefined);
      onMade(s);
    } catch (x) {
      setErr(orgErr(t, x));
    } finally {
      setBusy(false);
    }
  };

  const orgLabel = org ? `${org.name}, ${org.city}` : '';
  return (
    <section className="shell narrow page card-page">
      <Eyebrow>{t('card.eyebrow')}</Eyebrow>
      <PageTitle>{t('cardNew.title')}</PageTitle>
      <p className="lead">{t('cardNew.lead')}</p>
      <form className="stack" noValidate onSubmit={submit}>
        <div className="card stack">
          <fieldset className="choices">
            <legend className="choices__legend">{t('cardNew.orgQ')}</legend>
            {(['yes', 'no'] as const).map((k) => (
              <label key={k} className={`choice ${withOrg === k ? 'is-checked' : ''}`}>
                <input type="radio" name="withOrg" checked={withOrg === k} onChange={() => { setWithOrg(k); setErr(undefined); }} />
                <span className="choice__text"><span className="choice__label">{t(`cardNew.org.${k}`)}</span></span>
              </label>
            ))}
          </fieldset>
          {withOrg === 'yes' && <OrgPicker value={org} onChange={setOrg} />}
        </div>
        <div className="card stack">
          <TextField label={t('cardNew.nameLabel')} hint={t('cardNew.nameHint')} value={name} maxLength={40} autoComplete="given-name" onChange={(e) => setName(e.target.value)} />
          <TextField label={t('cardNew.pinLabel')} hint={t('cardNew.pinHint')} type="password" inputMode="numeric" pattern="[0-9]*" maxLength={4} autoComplete="new-password"
            className="field--pin" value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, '').slice(0, 4))} />
          <TextField label={t('cardNew.pin2Label')} type="password" inputMode="numeric" pattern="[0-9]*" maxLength={4} autoComplete="new-password"
            className="field--pin" value={pin2} onChange={(e) => setPin2(e.target.value.replace(/\D/g, '').slice(0, 4))} />
        </div>
        <div className="card stack">
          <label className="choice">
            <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            <span className="choice__text">
              <span className="choice__label">{withOrg === 'yes' && org ? t('cardNew.agreeOrg', { org: orgLabel }) : t('cardNew.agree')}</span>
              <span className="choice__hint">{t('cardNew.agreeHint')}</span>
            </span>
          </label>
          {minor && (
            <label className="choice">
              <input type="checkbox" checked={guardian} onChange={(e) => setGuardian(e.target.checked)} />
              <span className="choice__text"><span className="choice__label">{t('cardNew.guardian')}</span></span>
            </label>
          )}
        </div>
        {err && <div role="alert"><FieldError>{err}</FieldError></div>}
        <Pill type="submit" arrow block disabled={busy}>{t('cardNew.submit')}</Pill>
        <p className="muted">{t('cardNew.privacy')}</p>
      </form>
    </section>
  );
}
