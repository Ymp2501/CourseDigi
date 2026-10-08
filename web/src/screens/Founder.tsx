// #/founder: "From the founder's desk": a short letter on a paper card with a pinned photo and a handwritten
// signature, then the journey so far and what's next. Plain text in both languages (i18n keys founder.*).
// The handwriting fonts (Caveat, Kalam for Devanagari) are only loaded on this page.
import { useEffect } from 'react';
import { useI18n } from '../i18n';
import { PageTitle } from '../components/PageTitle';
import { Eyebrow } from '../components/Bits';

// Set to the photo's path (e.g. '/founder.jpg' in web/public) once it's added; until then the initials show.
const PHOTO: string | undefined = undefined;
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
    <section className="shell narrow page founder">
      <Eyebrow>{t('founder.eyebrow')}</Eyebrow>
      <PageTitle>{t('founder.title')}</PageTitle>

      <article className="letter">
        <figure className="letter__photo">
          <span className="letter__tape" aria-hidden="true" />
          {PHOTO ? <img src={PHOTO} alt={t('founder.name')} width="160" height="160" /> : <span className="letter__initials" aria-hidden="true">VP</span>}
        </figure>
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

      <div className="founder__more">
        <div>
          <h2 className="founder__h">{t('founder.journey')}</h2>
          <ol className="founder__timeline">
            {(['j1', 'j2'] as const).map((k) => (
              <li key={k}>
                <span className="founder__when">{t(`founder.${k}d`)}</span>
                <span>{t(`founder.${k}`)}</span>
              </li>
            ))}
          </ol>
        </div>
        <div>
          <h2 className="founder__h">{t('founder.next')}</h2>
          <ul className="founder__next">
            {(['n1', 'n2', 'n3'] as const).map((k) => <li key={k}>{t(`founder.${k}`)}</li>)}
          </ul>
        </div>
      </div>
    </section>
  );
}
