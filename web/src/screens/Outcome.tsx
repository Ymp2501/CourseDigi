import { useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useLocation } from '../lib/router';
import { useAsync } from '../lib/useAsync';
import * as api from '../api';
import { AuthGate } from '../components/AuthGate';
import { PageTitle } from '../components/PageTitle';
import { Pill, PillLink } from '../components/PillButton';
import { Eyebrow } from '../components/Bits';
import { ChoiceGroup, FieldError, TextField } from '../components/Form';
import { StateView, errorMessageKey } from '../components/StateView';

export default function OutcomeScreen() {
  return (
    <AuthGate>
      <OutcomeView />
    </AuthGate>
  );
}

type YesNo = 'yes' | 'no';

function OutcomeView() {
  const { t, pick } = useI18n();
  const session = useSession();
  const { query } = useLocation();
  const roles = useAsync(() => api.listRoles(), []);
  const [interview, setInterview] = useState<YesNo | undefined>(query.get('from') === 'job' ? 'yes' : undefined);
  const [job, setJob] = useState<YesNo | undefined>(query.get('from') === 'job' ? 'yes' : undefined);
  const [roleId, setRoleId] = useState('');
  const [otherRole, setOtherRole] = useState('');
  const [salary, setSalary] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  if (session.isGuest)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('progress.guest.title')} body={t('outcome.guest')} showHome={false} actions={<PillLink to="/consent" arrow>{t('guest.link')}</PillLink>} />
      </div>
    );

  if (done)
    return (
      <div className="shell narrow page">
        <StateView
          kind="empty"
          title={t('outcome.thanks.title')}
          body={t(job === 'yes' ? 'outcome.thanks.job' : 'outcome.thanks.body')}
          showHome={false}
          actions={<><PillLink to="/roadmap" arrow>{t('menu.roadmap')}</PillLink><PillLink to="/progress" variant="light">{t('menu.progress')}</PillLink></>}
        />
      </div>
    );

  const yesNo = [
    { value: 'yes', label: t('common.yes') },
    { value: 'no', label: t('common.no') },
  ];

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!interview) errs.interview = t('onboarding.pickOne');
    if (!job) errs.job = t('onboarding.pickOne');
    if (job === 'yes' && !roleId) errs.role = t('outcome.roleRequired');
    if (job === 'yes' && roleId === 'other' && !otherRole.trim()) errs.other = t('outcome.otherRequired');
    const pay = salary.trim() ? Number(salary.replace(/[,\s]/g, '')) : undefined;
    if (pay !== undefined && (!Number.isFinite(pay) || pay < 500 || pay > 1000000)) errs.salary = t('outcome.salaryBad');
    setErrors(errs);
    if (Object.keys(errs).length) {
      (document.querySelector('[aria-invalid="true"], fieldset[aria-describedby*="err"] input') as HTMLElement | null)?.focus();
      return;
    }
    setBusy(true);
    setApiError(undefined);
    try {
      await api.submitOutcome({
        gotInterview: interview === 'yes',
        gotJob: job === 'yes',
        roleId: job === 'yes' && roleId !== 'other' ? roleId : undefined,
        otherRole: job === 'yes' && roleId === 'other' ? otherRole.trim() : undefined,
        monthlySalaryInr: job === 'yes' ? pay : undefined,
      });
      setDone(true);
    } catch (err) {
      setApiError(t(errorMessageKey(err)));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="shell narrow page">
      <Eyebrow>{t('outcome.eyebrow')}</Eyebrow>
      <PageTitle>{t('outcome.title')}</PageTitle>
      <p className="lead">{t('outcome.lead')}</p>
      <form noValidate onSubmit={submit} className="stack">
        <ChoiceGroup legend={<span className="h3">{t('outcome.interview')}</span>} type="radio" name="interview" className="choices--segmented" value={interview} onChange={(v) => setInterview(v as YesNo)} options={yesNo} error={errors.interview} />
        <ChoiceGroup legend={<span className="h3">{t('outcome.job')}</span>} type="radio" name="job" className="choices--segmented" value={job} onChange={(v) => setJob(v as YesNo)} options={yesNo} error={errors.job} />
        {job === 'yes' && (
          <>
            <div className="field">
              <label htmlFor="outcome-role" className="field__label">{t('outcome.role')}</label>
              {roles.status === 'error' ? (
                <FieldError>{t(errorMessageKey(roles.error))} <button type="button" className="text-link" onClick={roles.retry}>{t('common.retry')}</button></FieldError>
              ) : (
                <select id="outcome-role" className="input select" value={roleId} onChange={(e) => setRoleId(e.target.value)} aria-invalid={errors.role ? true : undefined} aria-describedby={errors.role ? 'outcome-role-err' : undefined}>
                  <option value="">{roles.data ? t('outcome.choose') : t('common.loading')}</option>
                  {roles.data?.map((r) => <option key={r.id} value={r.id}>{pick(r.title)}</option>)}
                  <option value="other">{t('outcome.other')}</option>
                </select>
              )}
              {errors.role && <FieldError id="outcome-role-err">{errors.role}</FieldError>}
            </div>
            {roleId === 'other' && (
              <TextField label={t('outcome.otherLabel')} value={otherRole} onChange={(e) => setOtherRole(e.target.value)} error={errors.other} maxLength={80} />
            )}
            <TextField
              label={t('outcome.salary')}
              hint={t('outcome.salaryHint')}
              inputMode="numeric"
              value={salary}
              onChange={(e) => setSalary(e.target.value.replace(/[^\d,]/g, ''))}
              error={errors.salary}
              className="field--short"
            />
          </>
        )}
        {apiError && <div role="alert"><FieldError>{apiError}</FieldError></div>}
        <Pill type="submit" arrow block disabled={busy} aria-busy={busy || undefined}>
          {busy ? t('common.saving') : t('outcome.submit')}
        </Pill>
      </form>
    </section>
  );
}
