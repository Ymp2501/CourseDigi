// Landing, laptops: the 3D phone (scene code: lib/phone3d.ts, loaded on demand so Three.js never reaches phones).
// Runs only while ≥40% on screen, the tab is visible and it isn't paused; the mouse tilts the scene.
// Reduced motion: one still frame of the finished story. No WebGL (or the chunk fails): the light CSS version
// (Showcase3D). The canvas is aria-hidden; captions are real text.
import { useEffect, useRef, useState } from 'react';
import { useI18n } from '../i18n';
import { reducedMotion } from '../lib/useReveal';
import type { PhoneHandle } from '../lib/phone3d';
import { Showcase3D } from './Showcase3D';

const PAUSE_KEY = 'cd.show.paused';
const CAPS = ['landing.city.s1', 'landing.city.s2', 'landing.city.s3'] as const;

export function Phone3D() {
  const { t } = useI18n();
  const still = typeof window !== 'undefined' && reducedMotion();
  const wrapRef = useRef<HTMLDivElement>(null);
  const hostRef = useRef<HTMLDivElement>(null);
  const handle = useRef<PhoneHandle | null>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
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
    import('../lib/phone3d')
      .then(({ createPhone }) => {
        if (dead) return;
        const kinds = (free: boolean, rest: [string, 'lang' | 'cert' | 'plain'][]) => [[free ? t('landing.show.free') : '₹531', free ? 'free' : 'paid'] as [string, 'free' | 'paid'], ...rest];
        handle.current = createPhone(
          host,
          {
            q1: t('landing.show.q1'), a: [t('landing.show.a1'), t('landing.show.a2'), t('landing.show.a3')],
            q2: t('landing.show.q2'), b: [t('landing.show.b1'), t('landing.show.b2')],
            roadmap: t('landing.show.roadmap'), roadmapSub: t('landing.show.roadmapSub'), ready: t('landing.show.ready'), congrats: t('landing.show.congrats'),
            courses: [
              { title: t('landing.show.c1'), by: 'PMKVY · Skill India', tags: kinds(true, [[t('landing.show.hindi'), 'lang'], [t('landing.show.weeks', { n: 3 }), 'plain']]) },
              { title: t('landing.show.c2'), by: 'Microsoft Learn', tags: kinds(true, [[t('landing.show.weeks', { n: 4 }), 'plain']]) },
              { title: t('landing.show.c3'), by: 'NIELIT', tags: kinds(false, [[t('landing.show.cert'), 'cert'], [t('landing.show.weeks', { n: 6 }), 'plain']]) },
            ],
            jobKick: t('landing.show.jobKick'), job: t('landing.show.job'), jobMeta: t('landing.show.jobMeta'),
            pay: t('landing.show.pay'), fresher: t('landing.show.fresher'), hired: t('landing.city.hired'),
          },
          { still, onCap: setCap, onFade: (o) => host.style.setProperty('--fade', o.toFixed(3)) },
        );
        if (import.meta.env.DEV) (window as unknown as { __phone3d?: PhoneHandle }).__phone3d = handle.current;
        setReady(true);
      })
      .catch(() => {
        if (!dead) setFailed(true); // no WebGL, or the chunk failed: show the light CSS version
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

  if (failed) return <Showcase3D />;
  return (
    <div ref={wrapRef} className="s3d-wrap p3d-wrap" data-running={running ? '' : undefined}>
      <p className="visually-hidden">{t('landing.city.sr')}</p>
      {!still && (
        <button type="button" className="s3d__pause" aria-pressed={paused} aria-label={t(paused ? 'landing.city.play' : 'landing.city.pause')} onClick={() => setPaused((v) => !v)}>
          <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">
            {paused ? <path d="M4 2.5v11l9.5-5.5z" /> : <path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z" />}
          </svg>
        </button>
      )}
      <div ref={hostRef} className={`p3d${ready ? ' is-ready' : ''}`} aria-hidden="true" />
      <ol className="s3d__caps">
        {CAPS.map((k, i) => (
          <li key={k} className={`s3d__cap${cap === i ? ' is-on' : ''}`}><span className="s3d__n">{i + 1}</span>{t(k)}</li>
        ))}
      </ol>
    </div>
  );
}
