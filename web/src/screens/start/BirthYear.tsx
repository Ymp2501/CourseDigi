import { useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../../i18n';
import { useSession } from '../../store/session';
import { navigate } from '../../lib/router';
import { ageFromYear, isMinor, MAX_AGE, MIN_AGE } from '../../lib/age';
import { PageTitle } from '../../components/PageTitle';
import { Pill, PillLink } from '../../components/PillButton';
import { BackButton, Eyebrow } from '../../components/Bits';
import { TextField } from '../../components/Form';
import { StateView } from '../../components/StateView';

/** Step 1 of 2. The year stays in memory; 18+ → privacy notice, under 18 → guest notice. */
export default function BirthYear() {
  const { t } = useI18n();
  const session = useSession();
  const [year, setYear] = useState(session.pendingYear ? String(session.pendingYear) : '');
  const [error, setError] = useState<string>();
  const input = useRef<HTMLInputElement>(null);

  if (session.status === 'adult')
    return (
      <div className="shell narrow page">
        <StateView
          kind="empty"
          title={t('start.exists.title')}
          body={t('start.exists.body')}
          showHome={false}
          actions={<><PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink><PillLink to="/start-over" variant="light">{t('startOver.cta')}</PillLink></>}
        />
      </div>
    );

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const y = Number(year.trim());
    let msg: string | undefined;
    if (!/^\d{4}$/.test(year.trim())) msg = t('start.year.badFormat');
    else if (ageFromYear(y) < MIN_AGE) msg = t('start.year.tooYoung', { age: MIN_AGE });
    else if (ageFromYear(y) > MAX_AGE) msg = t('start.year.tooOld');
    if (msg) {
      setError(msg);
      input.current?.focus();
      return;
    }
    session.setPendingYear(y);
    navigate(isMinor(y) ? '/guest' : '/privacy');
  };

  return (
    <section className="shell narrow page">
      <BackButton onClick={() => navigate('/start')} />
      <Eyebrow>{t('start.step', { n: 1, total: 2 })}</Eyebrow>
      <PageTitle>{t('start.year.title')}</PageTitle>
      <p className="lead">{t('start.year.lead')}</p>
      <form noValidate onSubmit={submit} className="stack panel">
        <TextField
          ref={input}
          label={t('start.year.label')}
          hint={t('start.year.hint')}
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
