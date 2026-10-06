// Landing, laptops: the "living 3D city" (scene code: lib/city3d.ts, loaded on demand so Three.js never reaches phones).
// Runs only while ≥40% on screen, the tab is visible and it isn't paused; the mouse steers the camera a little.
// Reduced motion: one still frame of the finished drive. The canvas is aria-hidden; captions are real text.
import { useEffect, useRef, useState } from 'react';
import { useI18n } from '../i18n';
import { reducedMotion } from '../lib/useReveal';
import type { CityHandle } from '../lib/city3d';

const PAUSE_KEY = 'cd.city3d.paused';
const CAPS = ['landing.city.s1', 'landing.city.s2', 'landing.city.s3'] as const;

export function City3D() {
  const { t } = useI18n();
  const still = typeof window !== 'undefined' && reducedMotion();
  const wrapRef = useRef<HTMLDivElement>(null);
  const hostRef = useRef<HTMLDivElement>(null);
  const handle = useRef<CityHandle | null>(null);
  const [ready, setReady] = useState(false);
  const [cap, setCap] = useState(still ? 2 : 0);
  const [paused, setPaused] = useState(() => {
    try {
      return sessionStorage.getItem(PAUSE_KEY) === '1';
    } catch {
      return false;
    }
  });
  const [visible, setVisible] = useState(false);
  const [tabOn, setTabOn] = useState(true);

  // build the scene (texts in the current language; rebuilt when the language changes)
  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    let dead = false;
    import('../lib/city3d')
      .then(({ createCity }) => {
        if (dead) return;
        handle.current = createCity(
          host,
          {
            gates: [t('landing.city.s1'), t('landing.city.s2'), t('landing.city.s3')],
            courses: [
              { title: t('landing.show.c1'), by: 'PMKVY · Skill India', tags: [t('landing.show.free'), t('landing.show.hindi'), t('landing.show.weeks', { n: 3 })] },
              { title: t('landing.show.c2'), by: 'Microsoft Learn', tags: [t('landing.show.free'), t('landing.show.weeks', { n: 4 })] },
              { title: t('landing.show.c3'), by: 'NIELIT', tags: ['₹531', t('landing.show.cert'), t('landing.show.weeks', { n: 6 })] },
            ],
            hired: t('landing.city.hired'),
            job: t('landing.show.job'),
            jobMeta: t('landing.show.jobKick'),
          },
          { still, onCap: setCap, onFade: (o) => host.style.setProperty('--fade', o.toFixed(3)) },
        );
        if (import.meta.env.DEV) (window as unknown as { __city3d?: CityHandle }).__city3d = handle.current;
        setReady(true);
      })
      .catch(() => {
        /* no WebGL or the chunk failed: the captions still tell the story */
      });
    return () => {
      dead = true;
      handle.current?.dispose();
      handle.current = null;
      setReady(false);
    };
  }, [t, still]);

  useEffect(() => {
    try {
      sessionStorage.setItem(PAUSE_KEY, paused ? '1' : '0');
    } catch {
      /* storage blocked */
    }
  }, [paused]);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el || still || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(([e]) => setVisible(e.intersectionRatio >= 0.4), { threshold: [0, 0.4, 1] });
    io.observe(el);
    const vis = () => setTabOn(document.visibilityState === 'visible');
    document.addEventListener('visibilitychange', vis);
    const move = (ev: PointerEvent) => {
      const r = el.getBoundingClientRect();
      handle.current?.setPointer((ev.clientX - r.left) / r.width - 0.5, (ev.clientY - r.top) / r.height - 0.5);
    };
    const leave = () => handle.current?.setPointer(0, 0);
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerleave', leave);
    return () => {
      io.disconnect();
      document.removeEventListener('visibilitychange', vis);
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerleave', leave);
    };
  }, [still]);

  const running = ready && !still && visible && tabOn && !paused;
  useEffect(() => {
    handle.current?.setRunning(running);
  }, [running]);

  return (
    <div ref={wrapRef} className="s3d-wrap c3d-wrap" data-running={running ? '' : undefined}>
      <p className="visually-hidden">{t('landing.city.sr')}</p>
      {!still && (
        <button type="button" className="s3d__pause" aria-pressed={paused} aria-label={t(paused ? 'landing.city.play' : 'landing.city.pause')} onClick={() => setPaused((v) => !v)}>
          <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">
            {paused ? <path d="M4 2.5v11l9.5-5.5z" /> : <path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z" />}
          </svg>
        </button>
      )}
      <div ref={hostRef} className={`c3d${ready ? ' is-ready' : ''}`} aria-hidden="true" />
      <ol className="s3d__caps">
        {CAPS.map((k, i) => (
          <li key={k} className={`s3d__cap${cap === i ? ' is-on' : ''}`}><span className="s3d__n">{i + 1}</span>{t(k)}</li>
        ))}
      </ol>
    </div>
  );
}
