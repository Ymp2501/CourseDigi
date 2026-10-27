// #/founder: "From the founder's desk": the founder's full photo as a taped print beside a short letter on a paper card
// with a handwritten signature (photo on top on phones), then the vision and mission statements. Plain text in both languages (i18n keys founder.*).
// The handwriting fonts (Caveat, Kalam for Devanagari) are only loaded on this page.
// Background: a real 3D desk (Desk3D) in morning window light with chai, a plant, a pen, a pencil and a notebook.
// While it loads, or without WebGL, a drawn CSS + SVG desk (DeskProps) shows instead.
import { useEffect } from 'react';
import { useI18n } from '../i18n';
import { PageTitle } from '../components/PageTitle';
import { Eyebrow } from '../components/Bits';
import { Desk3D } from '../components/Desk3D';
import photo640 from '../assets/founder-640.webp';
import photo1024 from '../assets/founder-1024.webp';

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
      <DeskProps />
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

/** The things lying on the desk (decorative). Top-down views, so they sit flat around the letter. */
function DeskProps() {
  return (
    <div className="desk__props" aria-hidden="true">
      {/* chai: saucer, cup, handle, a little foam */}
      <svg className="desk__chai" viewBox="0 0 220 200">
        <defs>
          <radialGradient id="dk-tea" cx="45%" cy="40%" r="60%"><stop offset="0" stopColor="#d39a5c" /><stop offset="0.7" stopColor="#b0713a" /><stop offset="1" stopColor="#8f5527" /></radialGradient>
          <radialGradient id="dk-cer" cx="40%" cy="35%" r="70%"><stop offset="0" stopColor="#ffffff" /><stop offset="1" stopColor="#e9e2d4" /></radialGradient>
        </defs>
        <circle cx="100" cy="100" r="92" fill="url(#dk-cer)" />
        <circle cx="100" cy="100" r="66" fill="#efe8da" />
        <rect x="150" y="86" width="56" height="28" rx="14" fill="none" stroke="#f6f1e7" strokeWidth="11" />
        <circle cx="100" cy="100" r="58" fill="url(#dk-cer)" />
        <circle cx="100" cy="100" r="47" fill="url(#dk-tea)" />
        <ellipse cx="86" cy="86" rx="16" ry="9" fill="rgba(255,240,215,0.45)" transform="rotate(-30 86 86)" />
        <circle cx="100" cy="100" r="47" fill="none" stroke="rgba(255,235,200,0.55)" strokeWidth="3" />
      </svg>
      {/* plant: terracotta pot seen from above, leaves fanning out */}
      <svg className="desk__plant" viewBox="0 0 240 240">
        <circle cx="120" cy="120" r="70" fill="#c4643a" />
        <circle cx="120" cy="120" r="60" fill="#5a3a22" />
        {Array.from({ length: 11 }, (_, i) => {
          const a = (i / 11) * 360;
          return <ellipse key={i} cx="120" cy="68" rx="20" ry={i % 2 ? 50 : 60} fill={['#3f9a4c', '#55b25c', '#2f7f3f'][i % 3]} transform={`rotate(${a} 120 120)`} />;
        })}
        {Array.from({ length: 6 }, (_, i) => <ellipse key={i} cx="120" cy="92" rx="11" ry="28" fill="#7cc66f" transform={`rotate(${i * 60 + 20} 120 120)`} />)}
      </svg>
      {/* fountain pen */}
      <svg className="desk__pen" viewBox="0 0 320 30">
        <defs><linearGradient id="dk-pen" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3b5bd6" /><stop offset="0.45" stopColor="#1e3a8a" /><stop offset="1" stopColor="#0f1f55" /></linearGradient></defs>
        <path d="M30 6 h230 a9 9 0 0 1 0 18 h-230 z" fill="url(#dk-pen)" />
        <path d="M30 6 L4 15 L30 24 z" fill="#d9b25a" />
        <rect x="150" y="5" width="8" height="20" fill="#d9b25a" />
        <rect x="200" y="2" width="70" height="5" rx="2.5" fill="#e3c27a" />
      </svg>
      {/* a red-and-black striped pencil, like the ones from school */}
      <svg className="desk__pencil" viewBox="0 0 300 24">
        <path d="M34 4 h236 v16 h-236 z" fill="#c62828" />
        {Array.from({ length: 12 }, (_, i) => <rect key={i} x={40 + i * 19} y="4" width="9" height="16" fill="#1a1a1a" />)}
        <path d="M34 4 L6 12 L34 20 z" fill="#f2d2a2" />
        <path d="M14 9.6 L6 12 L14 14.4 z" fill="#333" />
        <rect x="270" y="3" width="10" height="18" fill="#c9c9c9" />
        <rect x="280" y="3" width="16" height="18" rx="3" fill="#f48aa0" />
      </svg>
    </div>
  );
}
