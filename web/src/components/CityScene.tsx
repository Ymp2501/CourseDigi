// Landing "Night-city journey": a self-playing 2.5D scene (styles: "City scene").
// A night skyline in parallax layers, a glowing road running to the horizon and three lit gates the camera
// drives through: Questions (cards float up and tick) → Roadmap (course cards fan out like signposts, a progress
// bar fills) → Job (an office at the end of the road lights up, "Hired" pops with sparks).
//
// Geometry: the road and every object on it share one projection. `u` is depth in stage heights (P = stage
// height is also the CSS perspective), s = 1/(1+u) is the scale at that depth, the ground at depth u is s·E below
// the horizon (E = stage height below the horizon) and the road centre is xr(u)·s stage widths off-centre.
// Objects are real CSS 3D (translate3d with a negative Z under `perspective`), so the browser projects them; the
// road is a static SVG drawn with the same formula, so the two always line up.
//   - Render: every object gets its resting position for a fixed camera (STILL) as CSS variables, which is the
//     picture people see with reduced motion (no pinning, all three moments finished, all captions shown).
//   - JS (useCity): time moves the camera 0 → END over ~12 s, holds on "Hired", fades and starts again. One rAF
//     loop runs only while the scene is on screen, the tab is visible and the user hasn't paused it (pause button,
//     remembered for the session); it writes transforms/opacity (and a few custom properties) straight to
//     elements, only when a value changed. Fine pointers get a slight camera parallax.
// The whole picture is aria-hidden; captions are real text and a visually hidden sentence tells the story.
import { useEffect, useRef, useState, type CSSProperties, type MutableRefObject, type RefObject } from 'react';
import { useI18n } from '../i18n';
import { reducedMotion } from '../lib/useReveal';

interface Geo { h0: number; B: number; hw: number }
const DESK: Geo = { h0: 0.44, B: 0.45, hw: 0.2 }; // horizon (fraction of height), road bend, road half-width
const MOB: Geo = { h0: 0.36, B: 0.12, hw: 0.3 }; // portrait: the road comes (almost) straight up the screen
const xr = (g: Geo, u: number) => g.B * u * (u - 0.7) * Math.exp(-u / 1.2);

const G1 = 1.1, G2 = 2.2, OFFICE = 4.0, END = 3.3, STILL = 0.75; // world depths; camera end; reduced-motion camera
const DASH = 0.4, DASH_L = 0.13, NDASH = 12, LAMP = 0.8, NLAMP = 6;
const dashK = (u: number) => (DASH_L / Math.max(0.05, 1 + u + DASH_L)).toFixed(4);
const SIGNS: Array<[number, number]> = [[1.4, -1], [1.6, 1], [1.8, -1], [2.0, 1]]; // [depth, side]
const WEEKS = [3, 2, 4, 6];
const CAPS = ['landing.city.s1', 'landing.city.s2', 'landing.city.s3'] as const;
const PAUSE_KEY = 'cd.city.paused';

const c01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const seg = (p: number, a: number, b: number) => c01((p - a) / (b - a));
const eOut = (t: number) => 1 - (1 - t) ** 3;
const eBack = (t: number) => (t <= 0 ? 0 : 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2);
const wrap = (x: number, span: number) => ((x % span) + span) % span;

/** Sign angle (deg) at relative depth r: edge-on far away, turned towards the road as it comes near. */
const signAngle = (side: number, r: number) => side * (85 - 60 * eOut(seg(1.5 - r, 0, 0.7)));

// ---------- Skyline (generated once, deterministic) ----------
function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
interface Sky { body: string; win: [string, string, string] }
function skyline(seed: number, h: number, min: number, max: number, wmin: number, wmax: number, extra: string, winP: number): Sky {
  const r = rng(seed);
  let body = extra;
  const win = ['', '', ''] as [string, string, string];
  for (let x = -10; x < 1210; ) {
    const w = wmin + r() * (wmax - wmin), bh = min + r() * (max - min), top = h - bh;
    body += `M${x.toFixed(0)} ${h}V${top.toFixed(0)}h${w.toFixed(0)}V${h}z`;
    if (r() < 0.3) body += `M${(x + w * 0.3).toFixed(0)} ${top.toFixed(0)}v-${(6 + r() * 10).toFixed(0)}h2v${(6 + r() * 10).toFixed(0)}z`; // antenna
    for (let wy = top + 6; wy < h - 8; wy += 9)
      for (let wx = x + 4; wx < x + w - 5; wx += 7) {
        if (r() > winP) continue;
        win[Math.floor(r() * 3)] += `M${wx.toFixed(0)} ${wy.toFixed(0)}h3v4h-3z`;
      }
    x += w + r() * 4;
  }
  return { body, win };
}
// A dome with two minarets (far) and a water tank on legs (mid): generic Indian-city silhouettes.
const DOME = 'M780 200V150h80v50zM790 150a30 30 0 0 1 60 0zM818 120h4v-8h-4zM770 200V96h8v104zM862 200V96h8v104zM769 96a5 6 0 0 1 10 0zM861 96a5 6 0 0 1 10 0z';
const TANK = 'M260 240V150h4v90zM296 240V150h4v90zM262 190l36-30v4l-36 30zM252 150h56v-30h-56zM250 120a30 8 0 0 1 60 0z';
const FAR = skyline(7, 200, 30, 110, 22, 48, DOME, 0.12);
const MID = skyline(21, 240, 40, 150, 40, 90, TANK, 0.3);

function Layer({ cls, sky, h }: { cls: string; sky: Sky; h: number }) {
  return (
    <div className={`cs__sky ${cls}`}>
      <svg viewBox={`0 0 1200 ${h}`} preserveAspectRatio="xMidYMax slice" focusable="false">
        <path className="cs__bld" d={sky.body} />
        {sky.win.map((d, i) => <path key={i} className={`cs__win cs__win--${i}`} d={d} />)}
      </svg>
    </div>
  );
}

// Near buildings flanking the road (mirrored on the right).
const FLANK = (() => {
  const r = rng(3);
  let win = '';
  const body = 'M0 600V120h70v-20h40v500zM110 600V260h90v340zM200 600V380h60v220z';
  const rects: Array<[number, number, number, number]> = [[0, 120, 110, 480], [110, 260, 90, 340], [200, 380, 60, 220]];
  for (const [x, y, w, h] of rects)
    for (let wy = y + 14; wy < y + h - 20; wy += 22)
      for (let wx = x + 10; wx < x + w - 14; wx += 18) if (r() < 0.45) win += `M${wx} ${wy}h8v10h-8z`;
  return { body, win };
})();
function Flank({ side }: { side: 'l' | 'r' }) {
  return (
    <div className={`cs__flank cs__flank--${side}`}>
      <svg viewBox="0 0 260 600" preserveAspectRatio={side === 'l' ? 'xMinYMax meet' : 'xMaxYMax meet'} focusable="false">
        <g transform={side === 'r' ? 'matrix(-1 0 0 1 260 0)' : undefined}>
          <path className="cs__near" d={FLANK.body} />
          <path className="cs__win cs__win--n" d={FLANK.win} />
        </g>
      </svg>
    </div>
  );
}

/** Road outline for a geometry, in a 1000×1000 box spanning horizon → bottom (y = s, x = 0.5 + xr·s). */
function roadPath(g: Geo) {
  const L: string[] = [], R: string[] = [];
  for (let i = 0; i <= 40; i++) {
    const u = -0.25 + (Math.exp(i / 9.5) - 1) * 1.1;
    const s = 1 / (1 + u), c = 0.5 + xr(g, u) * s;
    const y = (s * 1000).toFixed(1);
    L.push(`${((c - g.hw * s) * 1000).toFixed(1)} ${y}`);
    R.push(`${((c + g.hw * s) * 1000).toFixed(1)} ${y}`);
  }
  return { fill: `M${L.join('L')}L${R.reverse().join('L')}Z`, l: `M${L.join('L')}`, r: `M${R.reverse().join('L')}` };
}
const ROADS = [MOB, DESK].map(roadPath);

/** Lateral position (stage widths) of something at depth u: on the road (side 0) or `off` beyond its left/right edge. */
const lat = (g: Geo, u: number, side: number, off: number) => xr(g, u) + (side ? side * (g.hw + off) : 0);
const LAMP_OFF = 0.035, POST_OFF = 0.1;

/** CSS variables that place an object at depth `u` (relative to the camera): the reduced-motion picture. */
function place(u: number, side = 0, off = 0, extra?: Record<string, string | number>): CSSProperties {
  const x = (g: Geo) => lat(g, u, side, off).toFixed(4);
  return { '--u': u.toFixed(3), '--xm': x(MOB), '--xd': x(DESK), ...extra } as CSSProperties;
}

const BURST = Array.from({ length: 12 }, (_, i) => {
  const a = ((i * 30 + (i % 3) * 7) * Math.PI) / 180;
  return { '--x': Math.cos(a).toFixed(2), '--y': Math.sin(a).toFixed(2), '--d': `${(1.3 + (i % 4) * 0.35).toFixed(2)}em`, '--r': `${(i % 2 ? 1 : -1) * (90 + i * 25)}deg` } as CSSProperties;
});

export function CityScene() {
  const { t, num } = useI18n();
  const ref = useRef<HTMLDivElement>(null);
  const [paused, setPaused] = useState(() => {
    try {
      return sessionStorage.getItem(PAUSE_KEY) === '1';
    } catch {
      return false;
    }
  });
  const pausedRef = useRef(paused);
  pausedRef.current = paused;
  useCity(ref, pausedRef);
  useEffect(() => {
    try {
      sessionStorage.setItem(PAUSE_KEY, paused ? '1' : '0');
    } catch {
      /* storage blocked: the choice lasts until reload */
    }
    ref.current?.dispatchEvent(new Event('cs-kick'));
  }, [paused]);
  const dashes = Array.from({ length: NDASH }, (_, i) => wrap(i * DASH - STILL, NDASH * DASH) - 0.35);
  const lamps = Array.from({ length: NLAMP }, (_, i) => wrap(i * LAMP + 0.35 - STILL, NLAMP * LAMP) - 0.35);
  return (
    <div ref={ref} className="city">
      <p className="visually-hidden">{t('landing.city.sr')}</p>
      <div className="cs" data-paused={paused ? '' : undefined}>
        <button type="button" className="cs__pause" aria-pressed={paused} aria-label={t(paused ? 'landing.city.play' : 'landing.city.pause')} onClick={() => setPaused((v) => !v)}>
          <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">
            {paused ? <path d="M4 2.5v11l9.5-5.5z" /> : <path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z" />}
          </svg>
        </button>
        <div className="cs__view" aria-hidden="true">
          <div className="cs__stars" />
          <div className="cs__moon" />
          <div className="cs__glow" />
          <Layer cls="cs__far" sky={FAR} h={200} />
          <Layer cls="cs__mid" sky={MID} h={240} />
          <div className="cs__metro"><span className="cs__train" /></div>
          <div className="cs__ground" />
          <div className="cs__road">
            {ROADS.map((r, i) => (
              <svg key={i} className={`cs__roadsvg cs__roadsvg--${i ? 'd' : 'm'}`} viewBox="0 0 1000 1000" preserveAspectRatio="none" focusable="false">
                <defs>
                  <linearGradient id={`csa${i}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1c2d78" /><stop offset=".75" stopColor="#0f1846" /></linearGradient>
                  <linearGradient id={`cse${i}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2f6bff" /><stop offset=".7" stopColor="#22d3ee" /></linearGradient>
                </defs>
                <path d={r.fill} fill={`url(#csa${i})`} />
                {[r.l, r.r].map((d) => <path key={d} className="cs__edge cs__edge--glow" d={d} stroke={`url(#cse${i})`} />)}
                {[r.l, r.r].map((d) => <path key={d} className="cs__edge" d={d} stroke={`url(#cse${i})`} />)}
              </svg>
            ))}
          </div>
          <Flank side="l" />
          <Flank side="r" />
          <div className="cs__world">
            {dashes.map((u, i) => <i key={`d${i}`} className="co cs__dash" style={place(u, 0, 0, { '--k': dashK(u), opacity: u > OFFICE - STILL ? 0 : 1 })} />)}
            {lamps.map((u, i) => <i key={`l${i}`} className="co cs__lamp" style={place(u, i % 2 ? 1 : -1, LAMP_OFF)} />)}
            {/* still picture: the office is drawn nearer than it really is, so its "Hired" moment reads */}
            <div className="co cs__office" style={place(1.9)}>
              <span className="cs__pool" />
              <span className="cs__sign" />
              <span className="cs__rows" />
              <span className="cs__shop"><span className="cs__lit" /></span>
              <span className="cs__door" />
              <span className="cs__badge">
                <span className="cs__badge-in">
                  <svg viewBox="0 0 16 16" focusable="false"><path d="M3 8.5l3.2 3.2L13 5" /></svg>
                  {t('landing.city.hired')}
                </span>
                <span className="cs__burst">{BURST.map((st, i) => <i key={i} style={st} />)}</span>
              </span>
            </div>
            {SIGNS.map(([u, side], i) => (
              <div key={`s${i}`} className="co cs__post" style={place(u - STILL, side, POST_OFF, { '--ay': `${signAngle(side, u - STILL)}deg` })}>
                <span className="cs__card">
                  <span className="cs__bar" />
                  <span className="cs__chips">
                    <span className="cs__chip cs__chip--free">{t('landing.city.free')}</span>
                    <span className="cs__chip cs__chip--lang">{t('landing.city.hindi')}</span>
                    <span className="cs__chip">{t('landing.city.weeks', { n: num(WEEKS[i]) })}</span>
                  </span>
                </span>
              </div>
            ))}
            <div className="co cs__gate cs__gate--2" style={place(G2 - STILL)}>
              <span className="cs__num">{num(2)}</span>
              <span className="cs__meter"><span /></span>
            </div>
            <div className="co cs__gate cs__gate--1" style={place(G1 - STILL)}>
              <span className="cs__num">{num(1)}</span>
              <span className="cs__qs">
                {[0, 1, 2].map((k) => (
                  <span key={k} className="cs__q" style={{ '--k': k } as CSSProperties}>
                    <span className="cs__box"><svg viewBox="0 0 16 16" focusable="false"><path d="M3 8.5l3.2 3.2L13 5" /></svg></span>
                    <span className="cs__lines" />
                  </span>
                ))}
              </span>
            </div>
          </div>
        </div>
        <ol className="cs__caps">
          {CAPS.map((k, i) => (
            <li key={k} className="cs__cap">
              <span className="cs__n">{num(i + 1)}</span>
              <span>{t(k)}</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

// ---------- Motion ----------
function useCity(sceneRef: RefObject<HTMLDivElement>, paused: MutableRefObject<boolean>) {
  useEffect(() => {
    const scene = sceneRef.current;
    if (!scene || reducedMotion() || typeof IntersectionObserver === 'undefined' || typeof requestAnimationFrame === 'undefined') return;
    const stage = scene.querySelector<HTMLElement>('.cs')!;
    const view = scene.querySelector<HTMLElement>('.cs__view')!;
    const world = scene.querySelector<HTMLElement>('.cs__world')!;
    const $ = (s: string) => Array.from(scene.querySelectorAll<HTMLElement>(s));
    const dashes = $('.cs__dash'), lamps = $('.cs__lamp'), posts = $('.cs__post');
    const [gate1] = $('.cs__gate--1'), [gate2] = $('.cs__gate--2'), [office] = $('.cs__office');
    const [far] = $('.cs__far'), [mid] = $('.cs__mid'), [metro] = $('.cs__metro'), [road] = $('.cs__road');
    const [fl, fr] = $('.cs__flank');
    const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
    const wide = matchMedia('(min-width: 48rem)');
    scene.setAttribute('data-js', '');

    const last = new Map<HTMLElement, Record<string, string>>();
    const put = (el: HTMLElement, k: string, v: string) => {
      let m = last.get(el);
      if (!m) last.set(el, (m = {}));
      if (m[k] === v) return;
      m[k] = v;
      el.style.setProperty(k, v);
    };
    const attr = (k: string, v: string) => {
      if (stage.getAttribute(k) !== v) stage.setAttribute(k, v);
    };

    let g = MOB, W = 1, H = 1, E = 1;
    const measure = () => {
      g = wide.matches ? DESK : MOB;
      W = view.clientWidth;
      H = view.clientHeight;
      E = (1 - g.h0) * H;
      world.style.perspective = `${H}px`;
      last.clear();
    };

    /** Places a world object at relative depth r; returns false (and hides it) when it is out of range. */
    const obj = (el: HTMLElement, r: number, side: number, off: number, mx: number, op: number, tail = '') => {
      if (r < -0.35 || op <= 0.01) {
        put(el, 'visibility', 'hidden');
        return false;
      }
      put(el, 'visibility', 'visible');
      const x = lat(g, r, side, off) * W - mx * 40;
      put(el, 'transform', `translate3d(${x.toFixed(1)}px,${E.toFixed(1)}px,${(-r * H).toFixed(1)}px)${tail}`);
      put(el, 'opacity', (op * c01((r + 0.35) / 0.3)).toFixed(3));
      return true;
    };

    const render = (c: number, mx: number, my: number) => {
      const p = c / END;
      const endR = OFFICE - c; // nothing on the road beyond the office
      const fog = (r: number) => c01((6 - r) / 3) * (r > endR - 0.05 ? 0 : 1);
      dashes.forEach((el, i) => {
        const r = wrap(i * DASH - c, NDASH * DASH) - 0.35;
        obj(el, r, 0, 0, mx, fog(r), ` translate(-50%,-100%) scaleY(${dashK(r)})`);
      });
      lamps.forEach((el, i) => {
        const r = wrap(i * LAMP + 0.35 - c, NLAMP * LAMP) - 0.35;
        obj(el, r, i % 2 ? 1 : -1, LAMP_OFF, mx, fog(r), ' translate(-50%,-100%)');
      });
      posts.forEach((el, i) => {
        const [u, side] = SIGNS[i];
        const r = u - c;
        obj(el, r, side, POST_OFF, mx, c01((3.2 - r) / 0.8), ` translate(-50%,-100%) rotateY(${signAngle(side, r).toFixed(1)}deg)`);
      });
      if (obj(gate1, G1 - c, 0, 0, mx, 1, ' translate(-50%,-100%)'))
        for (let k = 0; k < 3; k++) {
          put(gate1, `--r${k}`, eOut(seg(p, -0.04 + 0.07 * k, 0.06 + 0.07 * k)).toFixed(3));
          put(gate1, `--t${k}`, seg(p, 0.06 + 0.07 * k, 0.11 + 0.07 * k).toFixed(3));
          put(gate1, '--o', seg(p, 0.25, 0.3).toFixed(3)); // cards drift up and away before we drive through
        }
      if (obj(gate2, G2 - c, 0, 0, mx, 1, ' translate(-50%,-100%)')) put(gate2, '--bar', seg(p, 0.38, 0.6).toFixed(3));
      obj(office, OFFICE - c, 0, 0, mx, 1, ' translate(-50%,-100%)');
      put(office, '--lit', seg(p, 0.8, 0.9).toFixed(3));
      put(office, '--hb', eBack(seg(p, 0.9, 0.97)).toFixed(3));
      if (p > 0.94) attr('data-done', '');
      else if (p < 0.8) stage.removeAttribute('data-done');

      // Skyline parallax + forward drift; road leans with the pointer (skew about the horizon = parallax by depth).
      put(far, 'transform', `translate3d(${(-mx * 6).toFixed(1)}px,${(-my * 3).toFixed(1)}px,0) scale(${(1 + 0.05 * p).toFixed(4)})`);
      put(metro, 'transform', `translate3d(${(-mx * 10).toFixed(1)}px,${(-my * 4).toFixed(1)}px,0) scale(${(1 + 0.09 * p).toFixed(4)})`);
      put(mid, 'transform', `translate3d(${(-mx * 14).toFixed(1)}px,${(-my * 5).toFixed(1)}px,0) scale(${(1 + 0.14 * p).toFixed(4)})`);
      const fx = W * (wide.matches ? 0.1 : 0.14) * p;
      put(fl, 'transform', `translate3d(${(-fx - mx * 30).toFixed(1)}px,0,0) scale(${(1 + 0.45 * p).toFixed(4)})`);
      put(fr, 'transform', `translate3d(${(fx - mx * 30).toFixed(1)}px,0,0) scale(${(1 + 0.45 * p).toFixed(4)})`);
      put(road, 'transform', `skewX(${Math.atan((mx * 40) / E).toFixed(4)}rad)`);

      // caption changes once the camera has actually passed each gate
      attr('data-stage', c < G1 + 0.1 ? '0' : c < G2 + 0.15 ? '1' : '2');
      attr('data-lit', String(p < 0.02 ? 1 : p < 0.36 ? 2 : 3));
    };

    // Time drives the journey: PLAY seconds from start to "Hired", hold, fade out, start again.
    const PLAY = 12, HOLD = 2.5, FADE = 0.5;
    let raf = 0, t0 = 0, live = false, geo = true, clock = 0;
    let c = 0, mx = 0, my = 0, tmx = 0, tmy = 0;
    const frame = (now: number) => {
      raf = 0;
      const dt = Math.min(0.05, t0 ? (now - t0) / 1000 : 1 / 60);
      t0 = now;
      if (geo) {
        geo = false;
        measure();
      }
      const playing = live && !paused.current && !document.hidden;
      if (playing) clock += dt;
      if (clock >= PLAY + HOLD) clock = 0; // restart (the view fades back in)
      stage.toggleAttribute('data-fade', playing && clock > PLAY + HOLD - FADE); // never stay faded when paused
      c = END * (0.5 - 0.5 * Math.cos(Math.PI * c01(clock / PLAY))); // gentle start and arrival
      const kp = 1 - Math.exp(-dt * 5);
      mx += (tmx - mx) * kp;
      my += (tmy - my) * kp;
      if (Math.abs(tmx - mx) + Math.abs(tmy - my) < 0.002) {
        mx = tmx;
        my = tmy;
      }
      render(c, mx, my);
      if (live && (playing || mx !== tmx || my !== tmy)) raf = requestAnimationFrame(frame);
      else t0 = 0;
    };
    const kick = () => {
      if (live && !raf) raf = requestAnimationFrame(frame);
    };
    const io = new IntersectionObserver(([e]) => {
      live = e.isIntersecting && e.intersectionRatio >= 0.39; // play once ~40% of the scene is on screen
      scene.toggleAttribute('data-live', live);
      if (live) {
        geo = true;
        kick();
      }
    }, { threshold: 0.4 });
    io.observe(scene);
    const reflow = () => {
      geo = true;
      kick();
    };
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(reflow);
    ro?.observe(scene);
    ro?.observe(document.body);
    const move = (e: PointerEvent) => {
      tmx = c01(e.clientX / innerWidth) * 2 - 1;
      tmy = c01(e.clientY / innerHeight) * 2 - 1;
      kick();
    };
    const leave = () => {
      tmx = tmy = 0;
      kick();
    };
    document.addEventListener('visibilitychange', kick);
    scene.addEventListener('cs-kick', kick);
    if (fine) {
      stage.addEventListener('pointermove', move, { passive: true });
      stage.addEventListener('pointerleave', leave);
    }
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      ro?.disconnect();
      document.removeEventListener('visibilitychange', kick);
      scene.removeEventListener('cs-kick', kick);
      stage.removeEventListener('pointermove', move);
      stage.removeEventListener('pointerleave', leave);
      scene.removeAttribute('data-js');
      scene.removeAttribute('data-live');
    };
  }, [sceneRef, paused]);
}
