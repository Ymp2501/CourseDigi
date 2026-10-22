// One question per screen, driven by config/questions.ts. #/onboarding/want is the first question, "What do you
// want?" (a job → these questions; a skill → the skill picker).
// ?plan=<id> = the answers of that job plan (default: my job plan); ?new=1 = start a NEW job plan (the answers of
// my job plan are filled in to save typing; the plan is created on the first save, then ?plan=<id> is used).
// ?return=plan|roadmap|settings = editing a single answer; after saving we go back there
// (or first to any newly-required question, e.g. subject after switching to Graduate).
import { useState, type FormEvent } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { navigate, useLocation } from '../lib/router';
import { useAsync } from '../lib/useAsync';
import * as api from '../api';
import type { Answers, JobPlan } from '../api';
import { QUESTIONS, firstUnanswered, questionOptions, sanitizeAnswers, visibleQuestions, type Question } from '../config/questions';
import { ProfileGate } from '../components/ProfileGate';
import { PageTitle } from '../components/PageTitle';
import { Pill } from '../components/PillButton';
import { BackButton, Eyebrow } from '../components/Bits';
import { SkillSwitch } from '../components/FlowSwitch';
import { ChoiceGroup, FieldError, type ChoiceOption } from '../components/Form';
import { CityPicker } from '../components/CityPicker';
import { BudgetSlider } from '../components/BudgetSlider';
import { ErrorState, StateView, errorMessageKey } from '../components/StateView';

type Value = string | string[] | undefined;

export default function Onboarding({ params }: { params: Record<string, string> }) {
  return (
    <ProfileGate>
      {params.qid === 'want' ? <WantQuestion /> : <QuestionScreen qid={params.qid} />}
    </ProfileGate>
  );
}

function QuestionScreen({ qid }: { qid: string }) {
  const { t } = useI18n();
  const session = useSession();
  const { query } = useLocation();
  const ret = query.get('return'); // 'plan' | 'roadmap' | 'settings' | null
  const isNew = query.get('new') === '1';
  const plan = session.plans.find((p): p is JobPlan => p.id === query.get('plan') && p.kind === 'job');
  const saved: Answers = plan ? plan.answers : session.answers;
  const ctx = plan ? `plan=${encodeURIComponent(plan.id)}` : isNew ? 'new=1' : '';
  const qs = (...parts: string[]) => (parts.filter(Boolean).length ? `?${parts.filter(Boolean).join('&')}` : '');
  const dest = (r: string, planId?: string) => (r === 'plan' && planId ? `/plans/${encodeURIComponent(planId)}` : r === 'settings' ? '/settings' : '/roadmap');
  const q = QUESTIONS.find((x) => x.id === qid);
  const [value, setValue] = useState<Value>(q ? (saved[q.id] as Value) : undefined);
  const [error, setError] = useState<string>();
  const [saveError, setSaveError] = useState<string>();
  const [busy, setBusy] = useState(false);

  if (!q) {
    const first = firstUnanswered(saved) ?? QUESTIONS[0];
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('notFound.title')} body={t('onboarding.unknown')} actions={<Pill onClick={() => navigate(`/onboarding/${first.id}${qs(ctx)}`)}>{t('common.continue')}</Pill>} />
      </div>
    );
  }

  // Live answers including the unsaved choice, so the "question X of Y" total updates
  // immediately (e.g. choosing Graduate adds the subject question).
  const live: Answers = { ...saved, [q.id]: value };
  const visible = visibleQuestions(live);
  const idx = visible.findIndex((x) => x.id === q.id);
  const retQuery = qs(ret ? `return=${ret}` : '', ctx);

  if (idx === -1) {
    // e.g. opened "subject" directly while the qualification is Class 12.
    const next = firstUnanswered(saved);
    return (
      <div className="shell narrow page">
        <StateView kind="empty" title={t('onboarding.notApplicable')} body={t('onboarding.notApplicableBody')} actions={<Pill onClick={() => navigate(next ? `/onboarding/${next.id}${retQuery}` : dest(ret ?? '', plan?.id))}>{t('common.continue')}</Pill>} />
      </div>
    );
  }

  const validate = (): string | undefined => {
    if (q.kind === 'single' && !value) return t('onboarding.pickOne');
    if (q.kind === 'city' && !value) return t('city.required');
    if (q.kind === 'budget' && !value) return t('onboarding.pickOne');
    if (q.id === 'teachingQuals' && (!Array.isArray(value) || !value.length)) return t('onboarding.pickAtLeastOne');
  };

  const save = async (v: Value) => {
    const merged = sanitizeAnswers({ ...saved, [q.id]: v ?? [] });
    setBusy(true);
    setSaveError(undefined);
    let id: string;
    try {
      id = isNew && !plan ? (await session.createPlan({ kind: 'job', answers: merged })).id : await session.saveAnswers(merged, plan?.id);
    } catch (e) {
      setSaveError(t(errorMessageKey(e)));
      setBusy(false);
      return;
    }
    const planQ = plan || isNew ? `plan=${encodeURIComponent(id)}` : '';
    if (ret) {
      const missing = firstUnanswered(merged);
      navigate(missing ? `/onboarding/${missing.id}${qs(`return=${ret}`, planQ)}` : dest(ret, id));
    } else {
      const vis = visibleQuestions(merged);
      const next = vis[vis.findIndex((x) => x.id === q.id) + 1];
      navigate(next ? `/onboarding/${next.id}${qs(planQ)}` : planQ ? `/plans/${encodeURIComponent(id)}` : '/roadmap');
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const err = validate();
    setError(err);
    if (err) {
      // Put focus on the first control so the error (linked via aria-describedby) is read out.
      (document.querySelector('.question input') as HTMLElement | null)?.focus();
      return;
    }
    save(value);
  };

  const back = () => {
    if (ret) navigate(dest(ret, plan?.id));
    else if (idx > 0) navigate(`/onboarding/${visible[idx - 1].id}${qs(ctx)}`);
    else navigate(`/onboarding/want${plan || isNew ? '?new=1' : ''}`); // the first question: job or skill
  };

  // e.g. the trade question is worded for ITI or for Diploma
  const variant = q.variant?.(live);
  const sfx = variant ? `_${variant}` : '';
  const title = <PageTitle className="question__title">{t(`q.${q.id}.title${sfx}`)}</PageTitle>;

  return (
    <section className="shell narrow page">
      <BackButton onClick={back} label={ret ? t('common.cancel') : undefined} />
      <div className="progress">
        <p className="progress__text">{t('onboarding.progress', { n: idx + 1, total: visible.length })}</p>
        <div className="progress__bar" aria-hidden="true">
          <span style={{ width: `${((idx + 1) / visible.length) * 100}%` }} />
        </div>
      </div>
      <form noValidate onSubmit={submit} className="stack question panel">
        <QuestionInput q={q} answers={live} help={t(`q.${q.id}.help${sfx}`)} title={title} value={value} error={error} onChange={(v) => { setValue(v); setError(undefined); }} />
        {saveError && <div role="alert"><FieldError>{saveError}</FieldError></div>}
        <Pill type="submit" arrow block disabled={busy} aria-busy={busy || undefined}>
          {busy ? t('common.saving') : ret ? t('onboarding.saveReturn') : idx === visible.length - 1 ? t('onboarding.seeRoadmap') : t('common.next')}
        </Pill>
        {q.skippable && (
          <Pill variant="light" block disabled={busy} onClick={() => save([])}>
            {t('common.skip')}
          </Pill>
        )}
      </form>
      {idx === 0 && !ret && <SkillSwitch />}
      {session.isGuest && <p className="muted">{t('onboarding.guestNote')}</p>}
    </section>
  );
}

/** The first question: a job (→ the job questions) or one skill (→ the skill picker). ?new=1 from "+ New plan". */
function WantQuestion() {
  const { t } = useI18n();
  const session = useSession();
  const { query } = useLocation();
  const isNew = query.get('new') === '1';
  const [value, setValue] = useState<string>();
  const [error, setError] = useState<string>();

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!value) {
      setError(t('onboarding.pickOne'));
      (document.querySelector('.question input') as HTMLElement | null)?.focus();
      return;
    }
    if (value === 'skill') navigate(`/skills?from=want${isNew ? '&new=1' : ''}`);
    else if (isNew && session.jobPlan) navigate(`/onboarding/${QUESTIONS[0].id}?new=1`);
    else navigate(`/onboarding/${(firstUnanswered(session.answers) ?? QUESTIONS[0]).id}`);
  };

  return (
    <section className="shell narrow page">
      {isNew && <BackButton onClick={() => navigate('/plans')} />}
      <Eyebrow>{t(isNew ? 'want.newEyebrow' : 'entry.eyebrow')}</Eyebrow>
      <form noValidate onSubmit={submit} className="stack question panel">
        <ChoiceGroup
          legend={<PageTitle className="question__title">{t('want.title')}</PageTitle>}
          hint={t('want.help')}
          type="radio"
          name="want"
          options={(['job', 'skill'] as const).map((o) => ({ value: o, label: t(`want.opt.${o}`), desc: t(`want.desc.${o}`) }))}
          value={value}
          onChange={(v) => { setValue(v); setError(undefined); }}
          error={error}
        />
        <Pill type="submit" arrow block>{t('common.next')}</Pill>
      </form>
      {session.isGuest && <p className="muted">{t('onboarding.guestNote')}</p>}
    </section>
  );
}

function QuestionInput({ q, answers, help, title, value, error, onChange }: { q: Question; answers: Answers; help: string; title: JSX.Element; value: Value; error?: string; onChange(v: Value): void }) {
  const { t, pick } = useI18n();
  const skills = useAsync(() => (q.kind === 'skills' ? api.getSkillsConfig() : Promise.resolve(null)), [q.kind]);

  if (q.kind === 'city') {
    return (
      <fieldset className="choices">
        <legend className="choices__legend">{title}</legend>
        <p className="field__hint">{help}</p>
        <CityPicker value={value as string | undefined} onChange={onChange} error={error} />
      </fieldset>
    );
  }

  if (q.kind === 'budget')
    return <BudgetSlider legend={title} hint={help} name={q.id} value={value as string | undefined} onChange={onChange} error={error} />;

  let options: ChoiceOption[];
  if (q.kind === 'skills') {
    if (skills.status === 'error')
      return (
        <fieldset className="choices">
          <legend className="choices__legend">{title}</legend>
          <ErrorState error={skills.error} onRetry={skills.retry} page={false} />
        </fieldset>
      );
    if (!skills.data)
      return (
        <fieldset className="choices">
          <legend className="choices__legend">{title}</legend>
          <StateView kind="loading" page={false} />
        </fieldset>
      );
    options = skills.data.skills.map((s) => ({ value: s.id, label: pick(s.label), desc: s.hint && pick(s.hint) }));
  } else {
    options = questionOptions(q, answers).map((o) => ({
      value: o,
      label: t(`q.${q.id}.opt.${o}`),
      desc: q.described || q.hints?.includes(o) ? t(`q.${q.id}.desc.${o}`) : undefined,
    }));
  }

  const multi = q.kind === 'multi' || q.kind === 'skills';
  const toggle = (v: string, checked: boolean) => {
    if (!multi) return onChange(v);
    let next = Array.isArray(value) ? value.filter((x) => x !== v) : [];
    if (checked) next = v === q.exclusive ? [v] : [...next.filter((x) => x !== q.exclusive), v];
    onChange(next);
  };

  return (
    <ChoiceGroup
      legend={title}
      hint={help}
      type={multi ? 'checkbox' : 'radio'}
      name={q.id}
      options={options}
      value={value}
      onChange={toggle}
      error={error}
    />
  );
}
