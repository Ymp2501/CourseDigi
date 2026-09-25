import { useRef, useState, type CSSProperties } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { PageTitle } from '../components/PageTitle';
import { Pill, PillLink } from '../components/PillButton';
import { Chip, Eyebrow } from '../components/Bits';
import { ArrowLeft, ArrowRight, ArrowUpRight, Spark } from '../components/Icons';
import { CountUp, LineReveal } from '../components/Motion';
import { StepArt } from '../components/StepArt';
import { reducedMotion, useReveal } from '../lib/useReveal';
import { useJourney, useLive } from '../lib/useJourney';

// Catalogue facts shown in the stats panel. Not imported at build time (the catalogue lives in shared/,
// outside the web bundle); keep in sync with: shared/curated/courses*.yaml (421 courses, 308 with
// cost_inr 0) and shared/taxonomy/roles.yaml (75 roles in 24 fields). See also the root README.
const STATS = [['courses', 421], ['free', 308], ['roles', 75], ['fields', 24]] as const;
const STEPS = ['answer', 'roadmap', 'learn', 'job'] as const;
const STEP_TAGS = { answer: 2, roadmap: 1, learn: 1, job: 1 } as const;
const FIELDS = ['it', 'office', 'sales', 'trades', 'health', 'teach'] as const;
const CARD = ['city', 'free', 'lang'] as const;

// Not lazy-loaded: this is the first thing most people see, so it ships in the main chunk.
export default function Landing() {
  const { t, num } = useI18n();
  const { status, storageBlocked } = useSession();
  const [heroRef, heroIn] = useReveal<HTMLDivElement>();
  const [bandRef, bandIn] = useReveal<HTMLDivElement>();
  const [stepsRef, stepsIn] = useReveal<HTMLOListElement>();
  const [fieldsRef, fieldsIn] = useReveal<HTMLOListElement>();
  const [statsRef, statsIn] = useReveal<HTMLUListElement>();
  const howRef = useRef<HTMLHeadingElement>(null);
  useJourney(bandRef);
  useLive(stepsRef);
  const on = (shown: boolean) => (shown ? ' rvp is-in' : ' rvp');

  const toHow = () => {
    const h = howRef.current;
    if (!h) return;
    h.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' });
    h.focus({ preventScroll: true });
  };

  return (
    <>
      <section className="lhero">
        <p className="lhero__mark" aria-hidden="true">CourseDigi</p>
        <div className="shell lhero__grid">
          <div ref={heroRef} className={`lhero__main${on(heroIn)}`}>
            <Eyebrow>{t('landing.eyebrow')}</Eyebrow>
            <PageTitle className="lhero__title">
              <LineReveal text={t('landing.title')} />
            </PageTitle>
            <p className="lead rv">{t('landing.lead')}</p>
            <p className="trust rv">
              <span className="trust__stars" aria-hidden="true"><Spark /><Spark /><Spark /></span>
              {t('landing.trust')}
            </p>
            <div className="actions rv">
              {status === 'none' ? (
                <PillLink to="/start" arrow>{t('landing.cta')}</PillLink>
              ) : (
                <>
                  <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>
                  <PillLink to="/start-over" variant="light">{t('startOver.cta')}</PillLink>
                </>
              )}
              <Pill variant="outline" onClick={toHow}>{t('landing.how')}</Pill>
            </div>
            {status === 'none' && storageBlocked && <p>{t('landing.storageBlocked')}</p>}
          </div>
          <HeroCard />
        </div>
        <div className="shell lhero__bar" aria-hidden="true">
          <span>{t('landing.bar.cities')}</span>
          <span className="lhero__bar-mid">{t('landing.bar.lang')}</span>
          <span>{t('landing.bar.scroll')} ↓</span>
        </div>
      </section>

      {/* Template's "We / Build / → / Better" pill band, as a scroll-linked journey (useJourney + CSS) */}
      <div className="shell section">
        <p className="visually-hidden">{t('landing.band.sr')}</p>
        <div ref={bandRef} className={`pband${on(bandIn)}`} aria-hidden="true">
          <div className="pband__row">
            <span className="rv pband__pill pband__pill--light">{t('landing.band.a')}</span>
            <span className="rv pband__pill pband__pill--accent">
              {t('landing.band.b')}
              <span className="pband__fill"><span className="pband__shine" /><span className="pband__txt">{t('landing.band.b')}</span></span>
            </span>
            <span className="rv pband__pill pband__pill--dark">
              <span className="pband__mv"><span className="pband__arrow"><ArrowRight /></span></span>
            </span>
            <span className="rv pband__pill pband__pill--ghost">
              {t('landing.band.c')}
              <span className="pband__fill"><span className="pband__txt">{t('landing.band.c')}</span></span>
              <span className="pband__burst">{[0, 1, 2, 3, 4, 5].map((i) => <i key={i} style={{ '--a': `${[-20, 0, 20, 160, 180, 200][i]}deg` } as CSSProperties} />)}</span>
            </span>
          </div>
          <span className="rv pband__rail"><span /></span>
          <span className="pband__glow" />
        </div>
      </div>

      <section className="shell section" aria-labelledby="how">
        <Eyebrow>{t('landing.howEyebrow')}</Eyebrow>
        <h2 id="how" ref={howRef} tabIndex={-1} className="sec-title">{t('landing.howTitle')}</h2>
        <ol ref={stepsRef} className={`steps${on(stepsIn)}`}>
          {STEPS.map((s, i) => (
            <li key={s} className="scard rv" style={{ '--i': i } as CSSProperties}>
              <div className="scard__meta" aria-hidden="true">
                <span>0{i + 1}</span>
                <span className="scard__badge"><ArrowUpRight /></span>
              </div>
              <StepArt step={s} />
              <div>
                <h3 className="scard__title">{t(`landing.step.${s}`)}</h3>
                <p>{t(`landing.stepDesc.${s}`)}</p>
                <ul className="chips">
                  {Array.from({ length: STEP_TAGS[s] }, (_, k) => (
                    <li key={k}><Chip>{t(`landing.stepTag.${s}${k + 1}`)}</Chip></li>
                  ))}
                </ul>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="shell section" aria-labelledby="fields-title">
        <Eyebrow>{t('landing.fieldsEyebrow')}</Eyebrow>
        <h2 id="fields-title" className="sec-title">{t('landing.fieldsTitle')}</h2>
        <ol ref={fieldsRef} className={`frows${on(fieldsIn)}`}>
          {FIELDS.map((f, i) => (
            <li key={f} className="frow rv" style={{ animationDelay: `${i * 80}ms` }}>
              <span className="frow__num" aria-hidden="true">0{i + 1}</span>
              <span className="frow__title">{t(`landing.field.${f}.name`)}</span>
              <span className="frow__desc">{t(`landing.field.${f}.desc`)}</span>
              <span className="frow__badge" aria-hidden="true"><ArrowRight /></span>
            </li>
          ))}
        </ol>
        <p className="muted">{t('landing.fieldsMore')}</p>
      </section>

      <section className="shell section" aria-labelledby="stats-title">
        <div className="npanel">
          <Eyebrow>{t('landing.statsEyebrow')}</Eyebrow>
          <h2 id="stats-title" className="sec-title">{t('landing.statsTitle')}</h2>
          <ul ref={statsRef} className={`nums${on(statsIn)}`}>
            {STATS.map(([k, v]) => (
              <li key={k} className="nums__item rv">
                <span className="nums__big">
                  <CountUp value={v} shown={statsIn} format={num} />
                </span>
                <span>{t(`landing.stat.${k}`)}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </>
  );
}

/** Template's small hero carousel card. Manual only (no auto-rotate), announced politely, no focus trap. */
function HeroCard() {
  const { t } = useI18n();
  const [i, setI] = useState(0);
  const go = (d: number) => setI((i + d + CARD.length) % CARD.length);
  return (
    <div className="hcard" role="group" aria-label={t('landing.card.label')}>
      <div className="hcard__tile" aria-hidden="true"><Spark /></div>
      <div className="hcard__body">
        <div aria-live="polite" aria-atomic="true">
          <p className="hcard__count">{i + 1} / {CARD.length}</p>
          <p className="hcard__title">{t(`landing.card.${CARD[i]}.title`)}</p>
          <p className="hcard__text">{t(`landing.card.${CARD[i]}.text`)}</p>
        </div>
        <div className="hcard__nav">
          <span className="hcard__dots" aria-hidden="true">
            {CARD.map((c, k) => <span key={c} className={k === i ? 'is-on' : ''} />)}
          </span>
          <button type="button" className="hcard__btn" aria-label={t('landing.card.prev')} onClick={() => go(-1)}><ArrowLeft /></button>
          <button type="button" className="hcard__btn" aria-label={t('landing.card.next')} onClick={() => go(1)}><ArrowRight /></button>
        </div>
      </div>
    </div>
  );
}
