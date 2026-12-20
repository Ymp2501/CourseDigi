// Landing, laptops: "3D product showcase" (styles: "Showcase 3D"). Phones keep the city drive (CityScene).
// A real-looking phone floats in 3D space. Two questions get answered on its screen → it switches to "Your roadmap" and
// three course cards fly out of the phone and fan out in an arc, joined by a marigold path → ticks land on each card →
// the cards sweep back together and become a job post: "Hired!".
// Pure CSS 3D (preserve-3d + perspective), no WebGL library: a few KB. The timeline is a list of stage times; JS adds
// cumulative classes (is-1 … is-8) on the stage and CSS transitions animate between them. It runs only while ≥40% on
// screen, the tab is visible and it isn't paused (button, remembered for the session); the mouse tilts the scene.
// Reduced motion: the finished roadmap is shown still. The picture is aria-hidden; captions are real text.
import { RaastaHand } from './Icons';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { useI18n } from '../i18n';
import { reducedMotion } from '../lib/useReveal';

// stage start times (ms): 1 phone in · 2 tap Q1 · 3 tap Q2 · 4 roadmap screen · 5 cards fly out · 6 path · 7 ticks · 8 job · 9 hired
const T = [0, 300, 1500, 2700, 3900, 4500, 6000, 7200, 10200, 11300];
const LOOP = 14500;
const FADE = 600;
const PAUSE_KEY = 'cd.show.paused';
const CAPS = ['landing.city.s1', 'landing.city.s2', 'landing.city.s3'] as const;
const capFor = (stage: number) => (stage >= 8 ? 2 : stage >= 4 ? 1 : 0);
const CONFETTI = Array.from({ length: 22 }, (_, i) => ({
  '--x': `${Math.round(Math.cos(i * 0.29 - 0.2) * (80 + (i % 5) * 30))}px`,
  '--y': `${Math.round(-Math.abs(Math.sin(i * 0.29 - 0.2)) * (70 + (i % 4) * 30) - 30)}px`,
  '--r': `${(i % 2 ? 1 : -1) * (160 + i * 23)}deg`,
  '--c': ['#ffb020', '#2f6bff', '#22d3ee', '#ef6f8b', '#0e6b3b'][i % 5],
  '--d': `${(i % 6) * 40}ms`,
} as CSSProperties));

export function Showcase3D() {
  const { t } = useI18n();
  const still = typeof window !== 'undefined' && reducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const [stage, setStage] = useState(still ? 7 : 0);
  const [fading, setFading] = useState(false);
  const [paused, setPaused] = useState(() => {
    try {
      return sessionStorage.getItem(PAUSE_KEY) === '1';
    } catch {
      return false;
    }
  });
  const [visible, setVisible] = useState(false);
  const [tabOn, setTabOn] = useState(true);

  useEffect(() => {
    try {
      sessionStorage.setItem(PAUSE_KEY, paused ? '1' : '0');
    } catch {
      /* storage blocked */
    }
  }, [paused]);

  useEffect(() => {
    const el = ref.current;
    if (!el || still || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(([e]) => setVisible(e.intersectionRatio >= 0.4), { threshold: [0, 0.4, 1] });
    io.observe(el);
    const vis = () => setTabOn(document.visibilityState === 'visible');
    document.addEventListener('visibilitychange', vis);
    // mouse tilt (fine pointers only)
    const fine = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
    let raf = 0;
    const move = (ev: PointerEvent) => {
      const r = el.getBoundingClientRect();
      const x = (ev.clientX - r.left) / r.width - 0.5, y = (ev.clientY - r.top) / r.height - 0.5;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        el.style.setProperty('--mx', x.toFixed(3));
        el.style.setProperty('--my', y.toFixed(3));
      });
    };
    const leave = () => {
      el.style.setProperty('--mx', '0');
      el.style.setProperty('--my', '0');
    };
    if (fine) {
      el.addEventListener('pointermove', move);
      el.addEventListener('pointerleave', leave);
    }
    return () => {
      io.disconnect();
      document.removeEventListener('visibilitychange', vis);
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerleave', leave);
      cancelAnimationFrame(raf);
    };
  }, [still]);

  // the timeline: one timer to the next stage time; after the last, hold, fade and start again
  const running = !still && visible && tabOn && !paused;
  useEffect(() => {
    if (!running) return;
    const next = stage + 1;
    if (next < T.length) {
      const id = window.setTimeout(() => setStage(next), T[next] - T[stage]);
      return () => window.clearTimeout(id);
    }
    const id = window.setTimeout(() => {
      setFading(true);
      window.setTimeout(() => {
        setStage(0);
        setFading(false);
      }, FADE);
    }, LOOP - T[T.length - 1] - FADE);
    return () => window.clearTimeout(id);
  }, [running, stage]);

  const cls = ['s3d', still && 's3d--still', fading && 'is-fading', ...Array.from({ length: stage }, (_, i) => `is-${i + 1}`)].filter(Boolean).join(' ');
  const cap = capFor(stage);
  const courses = [
    { title: t('landing.show.c1'), by: 'PMKVY · Skill India', tags: [['free', t('landing.show.free')], ['lang', t('landing.show.hindi')], ['plain', t('landing.show.weeks', { n: 3 })]] },
    { title: t('landing.show.c2'), by: 'Microsoft Learn', tags: [['free', t('landing.show.free')], ['plain', t('landing.show.weeks', { n: 4 })]] },
    { title: t('landing.show.c3'), by: 'NIELIT', tags: [['paid', '₹531'], ['cert', t('landing.show.cert')], ['plain', t('landing.show.weeks', { n: 6 })]] },
  ];

  return (
    <div ref={ref} className="s3d-wrap" data-running={running ? '' : undefined}>
      <p className="visually-hidden">{t('landing.city.sr')}</p>
      {!still && (
        <button type="button" className="s3d__pause" aria-pressed={paused} aria-label={t(paused ? 'landing.city.play' : 'landing.city.pause')} onClick={() => setPaused((v) => !v)}>
          <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">
            {paused ? <path d="M4 2.5v11l9.5-5.5z" /> : <path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z" />}
          </svg>
        </button>
      )}
      <div className={cls} aria-hidden="true">
        <div className="s3d__orb s3d__orb--a" /><div className="s3d__orb s3d__orb--b" /><div className="s3d__orb s3d__orb--c" />
        <div className="s3d__floor" />
        <div className="s3d__world">
          {/* the phone: a front (screen) and four edges, so it has real thickness when it turns */}
          <div className="s3d__phone">
            <div className="s3d__edge s3d__edge--l" /><div className="s3d__edge s3d__edge--r" /><div className="s3d__edge s3d__edge--t" /><div className="s3d__edge s3d__edge--b" />
            <div className="s3d__back" />
            <div className="s3d__front">
              <div className="s3d__notch" />
              <div className="s3d__screen">
                {/* questions */}
                <div className="s3d__qs">
                  <div className="s3d__brand"><span><RaastaHand /></span> Raasta</div>
                  <div className="s3d__prog"><span /></div>
                  <p className="s3d__qtitle">{t('landing.show.q1')}</p>
                  {[t('landing.show.a1'), t('landing.show.a2'), t('landing.show.a3')].map((a, i) => (
                    <div key={a} className={`s3d__opt${i === 1 ? ' s3d__opt--pick1' : ''}`}><span className="s3d__radio" />{a}</div>
                  ))}
                  <p className="s3d__qtitle s3d__q2">{t('landing.show.q2')}</p>
                  <div className="s3d__q2opts">
                    {[t('landing.show.b1'), t('landing.show.b2')].map((a, i) => (
                      <div key={a} className={`s3d__opt${i === 0 ? ' s3d__opt--pick2' : ''}`}><span className="s3d__radio" />{a}</div>
                    ))}
                  </div>
                </div>
                {/* roadmap screen */}
                <div className="s3d__rm">
                  <div className="s3d__brand"><span><RaastaHand /></span> Raasta</div>
                  <p className="s3d__rmtitle">{t('landing.show.roadmap')}</p>
                  <p className="s3d__rmsub">{t('landing.show.roadmapSub')}</p>
                  <div className="s3d__ring"><svg viewBox="0 0 36 36"><circle cx="18" cy="18" r="15" /><circle className="s3d__ringv" cx="18" cy="18" r="15" /></svg><b>{t('landing.show.ready')}</b></div>
                  {[0, 1, 2].map((i) => <div key={i} className="s3d__ghost" />)}
                </div>
                {/* job screen */}
                <div className="s3d__js">
                  <div className="s3d__party">🎉</div>
                  <p className="s3d__rmtitle">{t('landing.show.congrats')}</p>
                </div>
              </div>
              <div className="s3d__sheen" />
            </div>
          </div>
          {/* course cards that fly out of the phone */}
          <svg className="s3d__path" viewBox="0 0 600 400" preserveAspectRatio="none"><path d="M-60 380 C 40 380, 60 330, 120 330 S 260 230, 330 230 S 470 120, 560 80" /></svg>
          {courses.map((c, i) => (
            <div key={i} className={`s3d__card s3d__card--${i}`}>
              <span className="s3d__step">{i + 1}</span>
              <div className="s3d__cbody">
                <p className="s3d__ctitle">{c.title}</p>
                <p className="s3d__cby">{c.by}</p>
                <div className="s3d__chips">{c.tags.map(([k, v]) => <span key={v} className={`s3d__chip s3d__chip--${k}`}>{v}</span>)}</div>
              </div>
              <span className="s3d__tick">
                <svg viewBox="0 0 16 16"><path d="M3 8.5l3.2 3.2L13 5" /></svg>
              </span>
            </div>
          ))}
        </div>
        {/* the job post they become: its own 3D context, drawn over the first, so the phone's planes can never slice it */}
        <div className="s3d__world">
          <div className="s3d__job">
            <p className="s3d__jkick">{t('landing.show.jobKick')}</p>
            <p className="s3d__jtitle">{t('landing.show.job')}</p>
            <p className="s3d__jmeta">{t('landing.show.jobMeta')}</p>
            <div className="s3d__chips"><span className="s3d__chip s3d__chip--pay">{t('landing.show.pay')}</span><span className="s3d__chip s3d__chip--plain">{t('landing.show.fresher')}</span></div>
            <span className="s3d__hired">✓ {t('landing.city.hired')}</span>
            <div className="s3d__confetti">{CONFETTI.map((st, i) => <i key={i} style={st} />)}</div>
          </div>
        </div>
      </div>
      <ol className="s3d__caps">
        {CAPS.map((k, i) => (
          <li key={k} className={`s3d__cap${cap === i || still ? ' is-on' : ''}`}><span className="s3d__n">{i + 1}</span>{t(k)}</li>
        ))}
      </ol>
    </div>
  );
}
