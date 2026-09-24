import { useI18n } from '../i18n';
import { useSession } from '../store/session';
import { PageTitle } from '../components/PageTitle';
import { PillLink } from '../components/PillButton';
import { Eyebrow } from '../components/Bits';
import { ArrowRight } from '../components/Icons';

// Not lazy-loaded: this is the first thing most people see, so it ships in the main chunk.
export default function Landing() {
  const { t } = useI18n();
  const { status, storageBlocked } = useSession();
  const steps = ['answer', 'roadmap', 'learn', 'job'] as const;
  return (
    <>
      <section className="shell hero">
        <div className="hero__panel">
          <Eyebrow>{t('landing.eyebrow')}</Eyebrow>
          <PageTitle className="hero__title">{t('landing.title')}</PageTitle>
          <p className="lead">{t('landing.lead')}</p>
          <div className="actions">
            {status === 'none' ? (
              <PillLink to="/start" arrow>{t('landing.cta')}</PillLink>
            ) : (
              <>
                <PillLink to="/roadmap" arrow>{t('landing.continue')}</PillLink>
                <PillLink to="/start-over" variant="light">{t('startOver.cta')}</PillLink>
              </>
            )}
          </div>
          {status === 'none' && storageBlocked && <p className="muted">{t('landing.storageBlocked')}</p>}
        </div>
      </section>

      <section className="shell section" aria-labelledby="how-title">
        <h2 id="how-title">{t('landing.howTitle')}</h2>
        {/* Template's "We / Build / → / Better" pill band, re-used as the 4 steps. */}
        <ol className="band">
          {steps.map((s, i) => (
            <li key={s} className={`band__pill band__pill--${i}`}>
              <span className="band__num" aria-hidden="true">{i + 1}</span>
              <span>{t(`landing.step.${s}`)}</span>
              {i < steps.length - 1 && <ArrowRight className="band__arrow" />}
            </li>
          ))}
        </ol>
      </section>

      <section className="shell section" aria-labelledby="why-title">
        <h2 id="why-title" className="visually-hidden">{t('landing.whyTitle')}</h2>
        <ul className="stats">
          {(['free', 'lang', 'phone'] as const).map((k) => (
            <li key={k} className="stats__item">
              <span className="stats__big">{t(`landing.stat.${k}.big`)}</span>
              <span className="stats__text">{t(`landing.stat.${k}.text`)}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
