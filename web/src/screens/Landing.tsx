import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { PageTitle } from '../components/PageTitle';
import { Pill, PillLink } from '../components/PillButton';
import { Chip, Eyebrow } from '../components/Bits';
import { ArrowLeft, ArrowRight, ArrowUpRight, Spark } from '../components/Icons';
import { CountUp, WordReveal } from '../components/Motion';
import { CityScene } from '../components/CityScene';
import { Showcase3D } from '../components/Showcase3D';
import { City3D } from '../components/City3D';
import { StepArt } from '../components/StepArt';
import { Aurora } from '../components/Aurora';
import { useHeroFlag } from '../components/PageHero';
import { Link } from '../lib/router';
import { reducedMotion, useLive, useReveal } from '../lib/useReveal';
import { getFields, getStats, isMockApi, type FieldSummary, type SiteStats } from '../api';

// Stats panel: live numbers from GET /stats (hybrid mode). Mock mode shows these rough demo numbers
// instead, so the landing page never downloads the mock engine.
const STAT_KEYS = ['courses', 'skills', 'jobCities', 'jobPosts'] as const;
const DEMO_STATS: SiteStats = {
  courses: 470, freeCourses: 350, paidCourses: 120, hindiCourses: 200, skills: 210, roles: 75, fields: 24, jobCities: 20, jobPosts: 1800,
};
const STEPS = ['answer', 'roadmap', 'learn', 'job'] as const;
const STEP_TAGS = { answer: 2, roadmap: 1, learn: 1, job: 1 } as const;
// Six featured rows → real field ids (shared/taxonomy/roles.yaml; the mock data uses the same ids).
const FIELDS = [
  ['it', 'it_support'], ['office', 'data_entry_backoffice'], ['sales', 'sales_retail_ecommerce'],
  ['trades', 'electrical_electronics'], ['health', 'healthcare_support'], ['teach', 'education_teaching'],
] as const;
const CARD = ['city', 'free', 'lang'] as const;
// Not lazy-loaded: this is the first thing most people see, so it ships in the main chunk.
export default function Landing() {
  const { t, num } = useI18n();
  const { status, storageBlocked } = useSession();
  const wide = useWide();
  const [stepsRef, stepsIn] = useReveal<HTMLOListElement>();
  const howRef = useRef<HTMLHeadingElement>(null);
  useHeroFlag();
  // Hybrid mode: real course counts per field, and a row whose id the back end doesn't know links to the index.
  // (Mock mode skips this so the landing page never downloads the mock engine.)
  const [fields, setFields] = useState<Map<string, FieldSummary> | null>(null);
  const [stats, setStats] = useState<SiteStats | null>(isMockApi ? DEMO_STATS : null);
  useEffect(() => {
    if (isMockApi) return;
    let alive = true;
    getFields().then((fs) => alive && setFields(new Map(fs.map((f) => [f.id, f]))), () => undefined);
    getStats().then((st) => alive && setStats(st), () => undefined);
    return () => {
      alive = false;
    };
  }, []);
  useLive(stepsRef);
  const on = (shown: boolean) => (shown ? ' is-in' : '');

  const toHow = () => {
    const h = howRef.current;
    if (!h) return;
    h.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' });
    h.focus({ preventScroll: true });
  };

  return (
    <>
      <section className="lhero dark">
        <Aurora kind="hero" />
        <p className="lhero__mark" aria-hidden="true" data-px="">CourseDigi</p>
        <div className="shell lhero__grid">
          <div className="lhero__main">
            <div data-rv=""><Eyebrow>{t('landing.eyebrow')}</Eyebrow></div>
            <div data-rv="words">
              <PageTitle className="lhero__title">
                <WordReveal text={t('landing.title')} />
              </PageTitle>
            </div>
            <p className="lead" data-rv="">{t('landing.lead')}</p>
            <p className="trust" data-rv="">
              <span className="trust__stars" aria-hidden="true"><Spark /><Spark /><Spark /></span>
              {stats ? t('landing.trust', { courses: num(stats.courses), hindi: num(stats.hindiCourses) }) : t('landing.trustPlain')}
            </p>
            <div className="actions" data-rv="">
              {status === 'none' ? (
                <PillLink to="/start" arrow>{t('landing.cta')}</PillLink>
              ) : (
                <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>
              )}
              <PillLink to="/skills" variant="light">{t('landing.learnSkill')}</PillLink>
              {status !== 'none' && <PillLink to="/start-over" variant="outline">{t('startOver.cta')}</PillLink>}
              <Pill variant="outline" onClick={toHow}>{t('landing.how')}</Pill>
            </div>
            {status === 'none' && storageBlocked && <p>{t('landing.storageBlocked')}</p>}
          </div>
          <HeroCard />
        </div>
        <div className="shell lhero__bar" aria-hidden="true">
          <span>{stats ? t('landing.bar.cities', { n: num(stats.jobCities) }) : t('landing.bar.citiesPlain')}</span>
          <span className="lhero__bar-mid">{t('landing.bar.lang')}</span>
          <span>{t('landing.bar.scroll')} ↓</span>
        </div>
      </section>

      {wide ? <section className="section">{CITY_PREVIEW ? <City3D /> : <Showcase3D />}</section> : <CityScene />}

      <div className="zone">
      <section className="shell section" aria-labelledby="how">
        <div data-rv="words">
          <h2 id="how" ref={howRef} tabIndex={-1} className="sec-title"><WordReveal text={t('landing.howTitle')} /></h2>
        </div>
        <ol ref={stepsRef} className={`steps${on(stepsIn)}`}>
          {STEPS.map((s, i) => (
            <li key={s} className="scard" data-rv="" style={{ '--i': i } as CSSProperties}>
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
      </div>

      <div className="zone zone--alt">
      <section className="shell section" aria-labelledby="fields-title">
        <div data-rv="words">
          <h2 id="fields-title" className="sec-title"><WordReveal text={t('landing.fieldsTitle')} /></h2>
        </div>
        <ol className="frows">
          {FIELDS.map(([f, id], i) => {
            const known = !fields || fields.has(id);
            const count = fields?.get(id)?.courseCount;
            return (
              <li key={f} data-rv="">
                <Link to={known ? `/fields/${id}` : '/fields'} className="frow">
                  <span className="frow__num" aria-hidden="true">0{i + 1}</span>
                  <span className="frow__title">{t(`landing.field.${f}.name`)}</span>
                  <span className="frow__desc">
                    {t(`landing.field.${f}.desc`)}
                    {count !== undefined && <span className="frow__count">{t('fields.courseCount', { n: num(count) })}</span>}
                  </span>
                  <span className="frow__badge" aria-hidden="true"><ArrowRight /></span>
                </Link>
              </li>
            );
          })}
        </ol>
        <p data-rv="">
          <Link to="/fields" className="text-link">{(stats ? t('landing.fieldsMore', { n: num(stats.fields) }) : t('landing.fieldsAll'))} <ArrowRight /></Link>
        </p>
      </section>
      </div>

      <div className="zone">
      {stats && <StatsPanel stats={stats} />}
      </div>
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

/** Its own component so the reveal observer starts when the live numbers arrive. */
function StatsPanel({ stats }: { stats: SiteStats }) {
  const { t, num } = useI18n();
  const [statsRef, statsIn] = useReveal<HTMLUListElement>();
  const on = (shown: boolean) => (shown ? ' is-in' : '');
  return (
    <section className="shell section" aria-labelledby="stats-title">
      <div className="npanel dark" data-rv="">
        <Aurora kind="panel" follow={false} />
        <div data-rv="words">
          <h2 id="stats-title" className="sec-title"><WordReveal text={t('landing.statsTitle')} /></h2>
        </div>
        <ul ref={statsRef} className={`nums${on(statsIn)}`}>
          {STAT_KEYS.map((k) => (
            <li key={k} className="nums__item" data-rv="">
              <span className="nums__big">
                <CountUp value={stats[k]} shown={statsIn} format={num} />
              </span>
              <span>{t(`landing.stat.${k}`)}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

// Prototype under review: ?anim=city (before the #) shows the living 3D city instead of the phone showcase.
const CITY_PREVIEW = typeof window !== 'undefined' && new URLSearchParams(window.location.search).get('anim') === 'city';

/** Laptops and bigger (≥ 64rem): the 3D showcase; phones and tablets: the city drive. */
function useWide() {
  const q = '(min-width: 64rem)';
  const [wide, setWide] = useState(() => typeof window !== 'undefined' && window.matchMedia(q).matches);
  useEffect(() => {
    const m = window.matchMedia(q);
    const on = () => setWide(m.matches);
    m.addEventListener('change', on);
    return () => m.removeEventListener('change', on);
  }, []);
  return wide;
}
