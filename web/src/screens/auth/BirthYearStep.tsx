import { useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { navigate } from '../../lib/router';
import { ageFromYear, MAX_AGE, MIN_AGE } from '../../lib/age';
import { PageTitle } from '../../components/PageTitle';
import { Pill, PillLink } from '../../components/PillButton';
import { BackButton, Eyebrow } from '../../components/Bits';
import { TextField } from '../../components/Form';
import { StateView } from '../../components/StateView';

export default function BirthYearStep() {
  const { t } = useI18n();
  const session = useSession();
  const { flow } = session;
  const [year, setYear] = useState(flow.yearOfBirth ? String(flow.yearOfBirth) : '');
  const [error, setError] = useState<string>();
  const input = useRef<HTMLInputElement>(null);

  if (!flow.verificationToken) {
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('auth.otp.noContact')} body={t('auth.otp.noContactBody')} actions={<PillLink to="/signup" arrow>{t('common.startAgain')}</PillLink>} />
      </div>
    );
  }

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const y = Number(year.trim());
    let msg: string | undefined;
    if (!/^\d{4}$/.test(year.trim())) msg = t('auth.birth.badFormat');
    else if (ageFromYear(y) < MIN_AGE) msg = t('auth.birth.tooYoung', { age: MIN_AGE });
    else if (ageFromYear(y) > MAX_AGE) msg = t('auth.birth.tooOld');
    if (msg) {
      setError(msg);
      input.current?.focus();
      return;
    }
    session.setFlow({ ...flow, yearOfBirth: y });
    navigate('/privacy');
  };

  return (
    <section className="shell narrow page">
      <BackButton onClick={() => navigate('/verify')} />
      <Eyebrow>{t('auth.step', { n: 3, total: 4 })}</Eyebrow>
      <PageTitle>{t('auth.birth.title')}</PageTitle>
      <p className="lead">{t('auth.birth.lead')}</p>
      <form noValidate onSubmit={submit} className="stack">
        <TextField
          ref={input}
          label={t('auth.birth.label')}
          hint={t('auth.birth.hint')}
          inputMode="numeric"
          autoComplete="bday-year"
          maxLength={4}
          className="field--short"
          value={year}
          onChange={(e) => setYear(e.target.value.replace(/\D/g, ''))}
          error={error}
        />
        <Pill type="submit" arrow block>{t('common.next')}</Pill>
      </form>
    </section>
  );
}
