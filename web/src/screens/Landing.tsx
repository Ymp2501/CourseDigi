import { useRef, useState, type CSSProperties } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { PageTitle } from '../components/PageTitle';
import { Pill, PillLink } from '../components/PillButton';
import { Chip, Eyebrow } from '../components/Bits';
import { ArrowLeft, ArrowRight, ArrowUpRight, Spark } from '../components/Icons';
import { CountUp, LineReveal, SplitWord } from '../components/Motion';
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
// Job finale sparks: direction (unit x/y from the pill's outline), distance and spin. Shapes/colours are CSS.
const BURST = [0, 32, 62, 96, 124, 152, 184, 214, 238, 268, 302, 332].map((deg, i) => {
  const r = (deg * Math.PI) / 180;
  return {
    '--x': Math.cos(r).toFixed(2), '--y': Math.sin(r).toFixed(2),
    '--d': `${(0.7 + ((i * 7) % 5) * 0.16).toFixed(2)}em`, '--r': `${(i % 2 ? 1 : -1) * (90 + i * 25)}deg`,
  } as CSSProperties;
});

// Not lazy-loaded: this is the first thing most people see, so it ships in the main chunk.
export default function Landing() {
  const { t, num, lang } = useI18n();
  const { status, storageBlocked } = useSession();
  const [heroRef, heroIn] = useReveal<HTMLDivElement>();
  const sceneRef = useRef<HTMLDivElement>(null);
  const bandRef = useRef<HTMLDivElement>(null);
  const [stepsRef, stepsIn] = useReveal<HTMLOListElement>();
  const [fieldsRef, fieldsIn] = useReveal<HTMLOListElement>();
  const [statsRef, statsIn] = useReveal<HTMLUListElement>();
  const howRef = useRef<HTMLHeadingElement>(null);
  useJourney(sceneRef, bandRef, lang);
  const whole = lang === 'hi'; // Devanagari: animate whole words, never split letters
  const roles = t('landing.band.roles').split(/\s*·\s*/);
  const half = Math.ceil(roles.length / 2);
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

      {/* Template's "We / Build / → / Better" pill band, told as a pinned scroll story (useJourney + CSS "Journey scene") */}
      <div ref={sceneRef} className="jscene section">
        <p className="visually-hidden">{t('landing.band.sr')}</p>
        <div className="jscene__stage" aria-hidden="true">
          <div className="jmq">
            {[roles.slice(0, half), roles.slice(half)].map((row, i) => {
              const text = row.join('\u00a0· ') + '\u00a0·\u00a0';
              return <div key={i} className="jmq__track"><span>{text}</span><span>{text}</span></div>;
            })}
          </div>
          <div className="shell">
            <div ref={bandRef} className="pband">
              <svg className="pband__path" focusable="false"><path className="pband__track" /><path className="pband__line" /></svg>
              <span className="pband__comet" />
              <div className="pband__row">
                <span className="pband__pill pband__pill--light"><SplitWord text={t('landing.band.a')} whole={whole} /></span>
                <span className="pband__pill pband__pill--accent">
                  <SplitWord text={t('landing.band.b')} whole={whole} />
                  <span className="pband__liq pband__wave"><span><i /><i /></span></span>
                  <span className="pband__liq pband__fill"><span className="pband__txt"><SplitWord text={t('landing.band.b')} whole={whole} /></span></span>
                </span>
                <span className="pband__pill pband__pill--dark">
                  <span className="pband__mv"><span className="pband__arrow"><i /><i /><i /><ArrowRight /></span></span>
                </span>
                <span className="pband__pill pband__pill--job">
                  <span className="pband__flip">
                    <span className="pband__face"><SplitWord text={t('landing.band.c')} whole={whole} /></span>
                    <span className="pband__face pband__face--back">{t('landing.band.c')}</span>
                  </span>
                  <span className="pband__burst">{BURST.map((st, i) => <i key={i} style={st} />)}</span>
                </span>
              </div>
              <span className="pband__glow" />
            </div>
          </div>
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
