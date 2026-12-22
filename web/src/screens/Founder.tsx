// #/founder: "From the founder's desk": the founder's full photo as a taped print (fixed in place) beside a short letter on a paper card
// with a handwritten signature (photo on top on phones), then the co-founder's letter laid out the same way (photo on the right
// on wide screens), then the vision and mission statements. Plain text in both languages (i18n keys founder.*).
// The handwriting fonts (Caveat, Kalam for Devanagari) are only loaded on this page.
// Background: a real 3D wooden tabletop (Desk3D) in soft morning light, with nothing on it. While it loads, or without
// WebGL, a drawn CSS wood shows instead.
import { useEffect } from 'react';
import { useI18n } from '../i18n';
import { PageTitle } from '../components/PageTitle';
import { Eyebrow } from '../components/Bits';
import { Desk3D } from '../components/Desk3D';
import { RaastaHand } from '../components/Icons';
import photo640 from '../assets/founder-640.webp';
import photo1024 from '../assets/founder-1024.webp';
import coPhoto640 from '../assets/cofounder-640.webp';
import coPhoto1024 from '../assets/cofounder-1024.webp';

const FONTS_ID = 'founder-fonts';

export default function Founder() {
  const { t } = useI18n();
  useEffect(() => {
    if (document.getElementById(FONTS_ID)) return;
    const l = document.createElement('link');
    l.id = FONTS_ID;
    l.rel = 'stylesheet';
    l.href = 'https://fonts.googleapis.com/css2?family=Caveat:wght@600&family=Kalam:wght@400&display=swap';
    document.head.appendChild(l);
  }, []);

  return (
    <div className="desk">
      <Desk3D />
      <section className="shell page founder">
        <Eyebrow>{t('founder.eyebrow')}</Eyebrow>
        <PageTitle>{t('founder.title')}</PageTitle>

        <div className="founder__top">
        <figure className="founder__portrait">
          <span className="letter__tape" aria-hidden="true" />
          <img
            src={photo1024}
            srcSet={`${photo640} 640w, ${photo1024} 1024w`}
            sizes="(min-width: 56rem) 22rem, min(82vw, 20rem)"
            width="1024"
            height="1536"
            alt={t('founder.name')}
            decoding="async"
          />
          {/* the hand (our logo) points at the letter beside the photo */}
          <figcaption className="founder__caption"><span>{t('founder.name')}</span><RaastaHand /></figcaption>
        </figure>
        <article className="letter">
          <p>{t('founder.p1')}</p>
          <p>{t('founder.p2')}</p>
          <p>{t('founder.p3')}</p>
          <p>{t('founder.hopeLead')}</p>
          <ul className="letter__hopes">
            {(['h1', 'h2', 'h3'] as const).map((k) => (
              <li key={k}>
                <strong>{t(`founder.${k}`)}</strong>
                {k !== 'h3' && <span> {t(`founder.${k}b`)}</span>}
              </li>
            ))}
          </ul>
          <p>{t('founder.close')}</p>
          <footer className="letter__sign">
            <span className="letter__hand">{t('founder.name')}</span>
            <span className="letter__role">{t('founder.role')}</span>
          </footer>
        </article>
        </div>

        {/* The co-founder's letter: the same taped photo + paper letter, photo on the right on wide screens. */}
        <section className="founder__top founder__top--co" aria-labelledby="co-title">
        <figure className="founder__portrait">
          <span className="letter__tape" aria-hidden="true" />
          <img
            src={coPhoto1024}
            srcSet={`${coPhoto640} 640w, ${coPhoto1024} 1024w`}
            sizes="(min-width: 56rem) 22rem, min(82vw, 20rem)"
            width="1024"
            height="1536"
            alt={t('cofounder.name')}
            loading="lazy"
            decoding="async"
          />
        </figure>
        <article className="letter">
          <h2 id="co-title" className="founder__h letter__title">{t('cofounder.title')}</h2>
          <p>{t('cofounder.p1')}</p>
          <p>{t('cofounder.p2')}</p>
          <p>{t('cofounder.p3')}</p>
          <p>{t('cofounder.hopeLead')}</p>
          <ul className="letter__hopes">
            {(['h1', 'h2', 'h3'] as const).map((k) => (
              <li key={k}>
                <strong>{t(`cofounder.${k}`)}</strong>
                <span> {t(`cofounder.${k}b`)}</span>
              </li>
            ))}
          </ul>
          <p>{t('cofounder.close')}</p>
          <footer className="letter__sign">
            <span className="letter__hand">{t('cofounder.name')}</span>
            <span className="letter__role">{t('cofounder.role')}</span>
          </footer>
        </article>
        </section>

        <div className="founder__more">
          <section className="founder__card founder__card--vision" aria-labelledby="f-vision">
            <span className="founder__icon" aria-hidden="true">🔭</span>
            <h2 id="f-vision" className="founder__h">{t('founder.visionLabel')}</h2>
            <p className="founder__statement">{t('founder.vision')}</p>
          </section>
          <section className="founder__card founder__card--note" aria-labelledby="f-mission">
            <span className="founder__icon" aria-hidden="true">🎯</span>
            <h2 id="f-mission" className="founder__h">{t('founder.missionLabel')}</h2>
            <p className="founder__statement">{t('founder.mission')}</p>
          </section>
        </div>
      </section>
    </div>
  );
}
