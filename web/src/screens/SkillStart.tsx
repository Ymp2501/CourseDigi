// #/skills/:skillId/start?step=1..5 — the five "learn a skill" questions, one step per screen, in the onboarding
// style (level · goal · device · language · time and money). The answers stay in this screen until the last step,
// then the plan is saved and opened. ?plan=<id> edits that skill plan (&return=plan: save one step and go back).
// With no profile yet, a short gate sends the learner through "year of birth" and comes back here afterwards.
import { useEffect, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { useAsync } from '../lib/useAsync';
import { Link, navigate, useLocation } from '../lib/router';
import { findSkill, loadSkillCatalog } from '../lib/skillCatalog';
import type { SkillAnswers, SkillPlan } from '../api';
import { SKILL_STEPS, firstOpenStep, sanitizeSkillAnswers, skillText, type SkillField } from '../config/skill-questions';
import { PageTitle } from '../components/PageTitle';
import { Pill } from '../components/PillButton';
import { BackButton, Eyebrow } from '../components/Bits';
import { ChoiceGroup, FieldError } from '../components/Form';
import { BudgetSlider } from '../components/BudgetSlider';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';
import { Skeleton } from '../components/Skeleton';
import { JobSwitch } from '../components/FlowSwitch';
import { ArrowRight } from '../components/Icons';

export default function SkillStart({ params }: { params: Record<string, string> }) {
  const { t } = useI18n();
  const session = useSession();
  const skillId = params.skillId;
  if (session.status === 'none')
    return (
      <div className="shell narrow page">
        <StateView
          kind="empty" showHome={false}
          title={t('skillStart.gate.title')} body={t('skillStart.gate.body')}
          actions={
            <Pill arrow onClick={() => {
              session.setIntent(`/skills/${encodeURIComponent(skillId)}/start`);
              navigate('/birth-year');
            }}>{t('common.continue')}</Pill>
          }
        />
      </div>
    );
  return <SkillQuestions skillId={skillId} />;
}

type Errors = Partial<Record<keyof SkillAnswers, string>>;

function SkillQuestions({ skillId }: { skillId: string }) {
  const { t, pick } = useI18n();
  const session = useSession();
  const { query } = useLocation();
  const planId = query.get('plan');
  const plan = session.plans.find((p): p is SkillPlan => p.id === planId && p.kind === 'skill' && p.skillId === skillId);
  const ret = !!plan && query.get('return') === 'plan';
  const jobDevice = session.jobPlan?.answers.device;
  const [draft, setDraft] = useState<SkillAnswers>(() => (plan ? { ...plan.answers } : { device: jobDevice }));
  const [errors, setErrors] = useState<Errors>({});
  const [saveError, setSaveError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const cat = useAsync(loadSkillCatalog, []);
  const stepParam = query.get('step');
  // Braces matter: newer Chrome returns a Promise from scrollTo, and React would call it as the cleanup.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [stepParam]); // steps change only the query, so App doesn't scroll

  if (!cat.data) {
    if (cat.status === 'error') return <div className="shell narrow page"><ErrorState error={cat.error} onRetry={cat.retry} /></div>;
    return <div className="shell narrow page"><Skeleton label={t('common.loading')} kind="box" n={1} /></div>;
  }
  const found = findSkill(cat.data, skillId);
  if (!found)
    return (
      <div className="shell narrow page">
        <StateView kind="empty" art="lost" title={t('skillPath.unknown.title')} body={t('skillPath.unknown.body')} showHome={false} actions={<Pill arrow onClick={() => navigate('/skills')}>{t('skills.pickAnother')}</Pill>} />
      </div>
    );
  const skill = pick(found.skill.label);

  const total = SKILL_STEPS.length;
  const open = firstOpenStep(draft);
  // A reload loses unsaved answers: never show a step after the first unanswered one.
  const stepNo = Math.min(Math.max(1, Number(query.get('step')) || 1), open === -1 ? total : open + 1);
  const step = SKILL_STEPS[stepNo - 1];
  const base = `/skills/${encodeURIComponent(skillId)}/start`;
  const keep = plan ? `&plan=${encodeURIComponent(plan.id)}` : '';
  const existing = !plan && session.plans.find((p) => p.kind === 'skill' && p.skillId === skillId);

  const finish = async (answers: SkillAnswers) => {
    setBusy(true);
    setSaveError(undefined);
    try {
      if (plan) {
        await session.saveSkillAnswers(plan.id, answers);
        navigate(`/plans/${encodeURIComponent(plan.id)}`);
      } else {
        const made = await session.createPlan({ kind: 'skill', skillId, skillLabel: found.skill.label, answers });
        navigate(`/plans/${encodeURIComponent(made.id)}`, { replace: true });
      }
    } catch (e) {
      setSaveError(t(errorMessageKey(e)));
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const missing: Errors = {};
    for (const f of step.fields) if (!draft[f.key]) missing[f.key] = t('onboarding.pickOne');
    setErrors(missing);
    const first = step.fields.find((f) => missing[f.key]);
    if (first) {
      (document.querySelector(`.question input[name="${first.key}"]`) as HTMLElement | null)?.focus();
      return;
    }
    if (ret || stepNo === total) finish(sanitizeSkillAnswers(draft));
    else navigate(`${base}?step=${stepNo + 1}${keep}`);
  };

  const back = () => {
    if (ret) navigate(`/plans/${encodeURIComponent(plan!.id)}`);
    else if (stepNo > 1) navigate(`${base}?step=${stepNo - 1}${keep}`);
    else navigate(plan ? `/plans/${encodeURIComponent(plan.id)}` : '/skills');
  };

  const pickValue = (f: SkillField, v: string) => {
    setDraft((d) => ({ ...d, [f.key]: v }));
    setErrors((er) => ({ ...er, [f.key]: undefined }));
  };
  const field = (f: SkillField, legend: JSX.Element | string, hint?: string) => f.key === 'budget' ? (
    <BudgetSlider key={f.key} legend={legend} hint={hint} name={f.key} value={draft[f.key]} onChange={(v) => pickValue(f, v)} error={errors[f.key]} />
  ) : (
    <ChoiceGroup
      key={f.key}
      legend={legend}
      hint={hint}
      type="radio"
      name={f.key}
      options={f.options.map((o) => ({ value: o, label: t(skillText(f, `opt.${o}`)), desc: f.described ? t(skillText(f, `desc.${o}`)) : undefined }))}
      value={draft[f.key]}
      onChange={(v) => {
        setDraft((d) => ({ ...d, [f.key]: v }));
        setErrors((er) => ({ ...er, [f.key]: undefined }));
      }}
      error={errors[f.key]}
    />
  );

  let inputs: JSX.Element;
  if (step.fields.length === 1) {
    const f = step.fields[0];
    const prefilled = f.key === 'device' && !plan && !!jobDevice && draft.device === jobDevice;
    const help = t(skillText(f, 'help'), { skill }) + (prefilled ? ` ${t('skillStart.prefilled')}` : '');
    inputs = field(f, <PageTitle className="question__title">{t(skillText(f, 'title'), { skill })}</PageTitle>, help);
  } else {
    inputs = (
      <>
        <PageTitle className="question__title">{t('skillStart.timeTitle')}</PageTitle>
        <p className="field__hint">{t('skillStart.timeHelp')}</p>
        {step.fields.map((f) => field(f, t(skillText(f, 'title')), t(skillText(f, 'help'))))}
      </>
    );
  }

  return (
    <section className="shell narrow page">
      <BackButton onClick={back} label={ret ? t('common.cancel') : undefined} />
      <Eyebrow>{t('skillStart.for', { skill })}</Eyebrow>
      <div className="progress">
        <p className="progress__text">{t('onboarding.progress', { n: stepNo, total })}</p>
        <div className="progress__bar" aria-hidden="true">
          <span style={{ width: `${(stepNo / total) * 100}%` }} />
        </div>
      </div>
      <form key={stepNo} noValidate onSubmit={submit} className="stack question panel">
        {inputs}
        {saveError && <div role="alert"><FieldError>{saveError}</FieldError></div>}
        <Pill type="submit" arrow block disabled={busy} aria-busy={busy || undefined}>
          {busy ? t('common.saving') : ret ? t('onboarding.saveReturn') : stepNo === total ? t('skillStart.seePath') : t('common.next')}
        </Pill>
      </form>
      {stepNo === 1 && existing && (
        <p className="switch">
          <span>{t('skillStart.existing')}</span>{' '}
          <Link className="text-link" to={`/plans/${encodeURIComponent(existing.id)}`}>{t('skillStart.openExisting')} <ArrowRight /></Link>
        </p>
      )}
      {stepNo === 1 && !plan && <JobSwitch />}
      {session.isGuest && <p className="muted">{t('onboarding.guestNote')}</p>}
    </section>
  );
}
