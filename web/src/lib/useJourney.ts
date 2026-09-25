// Scroll story for the landing "Questions → Roadmap → Job" band (Landing.tsx, styles "Journey scene").
// The scene is a tall section with a sticky stage; scroll progress p (0→1) plays the story. Everything is
// written as CSS custom properties / transforms straight onto elements (no React re-renders), and only when a
// value actually changes. One rAF loop runs while the scene is on screen (IntersectionObserver); layout is
// measured once and again on resize (ResizeObserver), never inside the loop.
//   pills     --a assemble (0 scattered → 1 in place), --w letters rise, --gx/--gy magnetic pull (fine pointers)
//   Questions --hl highlight · Roadmap --fl liquid fill, --wv wave height, [data-wet] while filling
//   arrow     --ax/--as/--sx charge → shoot → settle, --sl speed lines, --ch charge glow · Job --f flip
//   path      stroke drawn along a curve through the pills, comet head at its tip
//   band      [data-done] plays the finale (burst, glow); cleared below p 0.5 so it replays
//   marquee   role names drift, speed nudged by scroll velocity
// Reduced motion / no IO: nothing runs; the CSS defaults are the final state and the scene doesn't pin.
import { useEffect, type RefObject } from 'react';
import { reducedMotion } from './useReveal';

type Pt = [number, number];
interface Seg { x: number[]; y: number[]; l: number[]; len: number }

const c01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const seg = (p: number, a: number, b: number) => c01((p - a) / (b - a));
const eOut = (t: number) => 1 - (1 - t) ** 3;
const eIn = (t: number) => t * t * t;
const eIo = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2);
const eSine = (t: number) => (1 - Math.cos(Math.PI * t)) / 2;
const eBack = (t: number) => 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2;
const f3 = (n: number) => n.toFixed(3);
const pt = (q: Pt) => `${q[0].toFixed(1)} ${q[1].toFixed(1)}`;
// When the comet leaves Questions, and reaches Roadmap's far side, the arrow's far side and Job.
const T = [0.14, 0.34, 0.52, 0.7];

function bezier(a: Pt, b: Pt, c: Pt, d: Pt): Seg {
  const s: Seg = { x: [], y: [], l: [], len: 0 };
  for (let i = 0; i <= 24; i++) {
    const t = i / 24, u = 1 - t;
    const x = u * u * u * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t * t * t * d[0];
    const y = u * u * u * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t * t * t * d[1];
    if (i) s.len += Math.hypot(x - s.x[i - 1], y - s.y[i - 1]);
    s.x.push(x);
    s.y.push(y);
    s.l.push(s.len);
  }
  return s;
}

export function useJourney(sceneRef: RefObject<HTMLElement>, bandRef: RefObject<HTMLElement>, lang: string) {
  useEffect(() => {
    const scene = sceneRef.current;
    const band = bandRef.current;
    if (!scene || !band || reducedMotion() || typeof IntersectionObserver === 'undefined') return;
    const stage = scene.querySelector<HTMLElement>('.jscene__stage')!;
    const pills = Array.from(band.querySelectorAll<HTMLElement>('.pband__pill'));
    const [q, road, arrow, job] = pills;
    const svg = band.querySelector('svg')!;
    const paths = svg.querySelectorAll('path');
    const line = paths[1];
    const comet = band.querySelector<HTMLElement>('.pband__comet')!;
    const tracks = Array.from(scene.querySelectorAll<HTMLElement>('.jmq__track'));
    const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
    scene.setAttribute('data-js', '');

    const last: Record<string, string> = {};
    const put = (el: HTMLElement | SVGElement, id: string, k: string, v: string) => {
      if (last[id + k] === v) return;
      last[id + k] = v;
      el.style.setProperty(k, v);
    };

    // Geometry (measured, cached)
    let secTop = 0, secH = 1, vh = 1, stageH = 0, stTop = 0, bandTop = 0, bandLeft = 0, total = 0;
    let segs: Seg[] = [];
    let cum: number[] = [];
    let centres: Pt[] = [];
    let widths: number[] = [];
    const measure = () => {
      const y = scrollY;
      const sr = scene.getBoundingClientRect(), st = stage.getBoundingClientRect(), br = band.getBoundingClientRect();
      secTop = sr.top + y;
      secH = sr.height;
      vh = innerHeight;
      stageH = st.height;
      stTop = parseFloat(getComputedStyle(stage).top) || 0;
      bandTop = br.top - st.top;
      bandLeft = br.left;
      const bw = band.clientWidth, bh = band.clientHeight;
      // offset* ignore transforms, so this is where the pills end up, not where they are mid-animation.
      const row = pills[0].offsetParent as HTMLElement; // .pband__row (positioned), inside the band's padding
      const R = pills.map((p) => [p.offsetLeft + row.offsetLeft, p.offsetTop + row.offsetTop, p.offsetWidth, p.offsetHeight]);
      const col = R[1][1] > R[0][1] + R[0][3] / 2;
      centres = R.map(([x, y2, w, h]) => [x + w / 2, y2 + h / 2]);
      // Three short legs, Questions → Roadmap → arrow → into Job (the comet dives in, then Job flips).
      // Row: a cable leaving each gap at the mid-line and sagging just below the next pill. Stacked
      // (phones): a tight arc from the side of one pill into the top of the next, clamped to the column.
      const lo = Math.min(...R.map((r) => r[0])) + 2, hi = Math.max(...R.map((r) => r[0] + r[2])) - 2;
      const cl = (x: number) => Math.max(lo, Math.min(hi, x));
      const legs: Pt[][] = [];
      for (let i = 0; i < 3; i++) {
        const [ax, ay, aw, ah] = R[i], [bx, by, bw2, bh2] = R[i + 1];
        const cy = ay + ah / 2;
        if (!col) {
          const s: Pt = [(ax + aw + bx) / 2, cy]; // the gap after pill i
          const last = i === 2;
          const e: Pt = last ? [bx + bw2 * 0.3, by + bh2 / 2] : [(bx + bw2 + R[i + 2][0]) / 2, cy];
          const dip = last || bw2 < bh2 * 2.5 ? 0 : (by + bh2 + 12 - cy) / 0.75; // wide pills: sag ≈ 12px under them
          const dx = (e[0] - s[0]) * 0.3;
          legs.push([s, [s[0] + dx, cy + dip], [e[0] - dx, cy + dip], e]);
          continue;
        }
        const right = bx + bw2 / 2 > ax + aw / 2;
        const s: Pt = [right ? ax + aw : ax, cy]; // the end cap facing the next pill
        const e: Pt = [Math.max(bx + bh2 / 2, Math.min(bx + bw2 - bh2 / 2, s[0])), by + bh2 * 0.3]; // lands under the cap: no hook
        const r = Math.min(24, (e[1] - s[1]) * 0.5);
        legs.push([s, [cl(s[0] + (right ? r : -r) * 0.6), s[1]], [cl(e[0]), e[1] - r * 1.5], e]);
      }
      let d = '';
      segs = [];
      cum = [];
      total = 0;
      for (const [s0, c1, c2, e] of legs) {
        d += `M${pt(s0)}C${pt(c1)} ${pt(c2)} ${pt(e)}`; // stacked legs jump behind a pill between them
        const sg = bezier(s0, c1, c2, e);
        cum.push(total);
        total += sg.len;
        segs.push(sg);
      }
      svg.setAttribute('viewBox', `0 0 ${bw} ${bh}`);
      paths.forEach((p) => p.setAttribute('d', d));
      line.style.strokeDasharray = `${total.toFixed(1)} ${total.toFixed(1)}`;
      delete last['linestroke-dashoffset'];
      widths = tracks.map((t) => (t.firstElementChild as HTMLElement).offsetWidth);
    };

    const progress = (y: number) => c01((y - secTop + vh * 0.6) / (Math.max(secH - stTop - stageH, 0) + vh * 0.6));

    const story = (p: number) => {
      pills.forEach((el, i) => {
        put(el, `a${i}`, '--a', f3(eOut(seg(p, 0.04 * i, 0.04 * i + 0.26))));
        if (el !== arrow) put(el, `w${i}`, '--w', f3(seg(p, 0.05 + 0.05 * i, 0.3 + 0.05 * i)));
      });
      put(q, 'q', '--hl', f3(seg(p, 0.14, 0.26)));
      const fl = eSine(seg(p, 0.33, 0.5));
      put(road, 'r', '--fl', f3(fl));
      put(road, 'r', '--wv', f3(0.35 + 0.65 * Math.sin(Math.PI * fl)));
      road.toggleAttribute('data-wet', fl > 0 && fl < 1);

      // Arrow: charge (pull back, swell, pulse) → shoot out of the pill → re-enter from behind and settle.
      const c = seg(p, 0.5, 0.57), s = seg(p, 0.57, 0.62), t = seg(p, 0.62, 0.7);
      let ax: number, as: number, sx = 1, sl = 0;
      if (!s) {
        const e = eOut(c);
        ax = -0.18 * e;
        as = 1 + 0.22 * e + 0.06 * c * Math.sin(c * Math.PI * 6);
      } else if (!t) {
        ax = -0.18 + 1.98 * eIn(s);
        as = 1.22 - 0.22 * s;
        sx = 1 + 0.7 * Math.sin(Math.PI * s);
        sl = Math.sin(Math.PI * s);
      } else {
        ax = -1.8 * (1 - eBack(t));
        as = 1;
        sl = 0.9 * Math.sin(Math.PI * Math.min(1, t * 1.6));
        sx = 1 + 0.5 * sl;
      }
      put(arrow, 'x', '--ax', f3(ax));
      put(arrow, 'x', '--as', f3(as));
      put(arrow, 'x', '--sx', f3(sx));
      put(arrow, 'x', '--sl', f3(sl));
      put(arrow, 'x', '--ch', f3(c * (1 - s)));

      put(job, 'j', '--f', f3(eIo(seg(p, 0.7, 0.84))));
      if (p > 0.86) band.setAttribute('data-done', '');
      else if (p < 0.5) band.removeAttribute('data-done');

      // Path + comet: eased per leg, so the comet slows into each stop.
      if (!segs.length) return;
      let k = 0;
      while (k < 2 && p >= T[k + 1]) k++;
      const S = segs[k];
      const L = eSine(seg(p, T[k], T[k + 1])) * S.len;
      let j = 1;
      while (j < 24 && S.l[j] < L) j++;
      const f = S.l[j] > S.l[j - 1] ? (L - S.l[j - 1]) / (S.l[j] - S.l[j - 1]) : 0;
      const x = S.x[j - 1] + (S.x[j] - S.x[j - 1]) * f, y = S.y[j - 1] + (S.y[j] - S.y[j - 1]) * f;
      const ang = Math.atan2(S.y[j] - S.y[j - 1], S.x[j] - S.x[j - 1]);
      put(line, 'line', 'stroke-dashoffset', (total - cum[k] - L).toFixed(1));
      put(comet, 'c', 'transform', `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0) rotate(${ang.toFixed(2)}rad)`);
      put(comet, 'c', 'opacity', p > T[0] ? f3(1 - seg(p, 0.7, 0.78)) : '0');
    };

    // Loop
    let raf = 0, live = false, t0 = 0, geo = true, dirty = true;
    let prevY = scrollY, vel = 0, dir = 1, hover = false, cx = 0, cy = 0;
    const off = tracks.map(() => 0);
    const pull = pills.map(() => [0, 0]);
    const frame = (now: number) => {
      raf = live ? requestAnimationFrame(frame) : 0;
      const dt = Math.min(0.05, t0 ? (now - t0) / 1000 : 1 / 60);
      t0 = now;
      if (geo) {
        geo = false;
        dirty = true;
        measure();
      }
      const y = scrollY;
      const v = Math.max(-4000, Math.min(4000, (y - prevY) / dt));
      vel += (v - vel) * 0.1;
      if (y !== prevY || dirty) story(progress(y));
      prevY = y;
      dirty = false;

      if (Math.abs(vel) > 20) dir = vel > 0 ? 1 : -1;
      const sp = (36 + Math.abs(vel) * 0.3) * dir * dt;
      tracks.forEach((tr, i) => {
        const w = widths[i];
        if (!w) return;
        const x = (((off[i] + sp) % w) + w) % w;
        off[i] = x;
        tr.style.transform = `translate3d(${(i ? x - w : -x).toFixed(1)}px,${(-24 * progress(y) * (i ? -1 : 1)).toFixed(1)}px,0)`;
      });

      if (!fine) return;
      const s = secTop - y;
      const px = cx - bandLeft, py = cy - Math.min(Math.max(s, stTop), s + secH - stageH) - bandTop;
      if (hover) {
        put(band, 'b', '--mx', `${Math.round(px)}px`);
        put(band, 'b', '--my', `${Math.round(py)}px`);
      }
      pills.forEach((el, i) => {
        let tx = 0, ty = 0;
        if (hover) {
          const dx = px - centres[i][0], dy = py - centres[i][1];
          const k = Math.max(0, 1 - Math.hypot(dx, dy) / 360);
          tx = Math.max(-12, Math.min(12, dx * 0.08)) * k;
          ty = Math.max(-8, Math.min(8, dy * 0.08)) * k;
        }
        const g = pull[i];
        g[0] += (tx - g[0]) * 0.14;
        g[1] += (ty - g[1]) * 0.14;
        put(el, `g${i}`, '--gx', `${g[0].toFixed(1)}px`);
        put(el, `g${i}`, '--gy', `${g[1].toFixed(1)}px`);
      });
    };
    const start = () => {
      if (live && !raf) {
        t0 = 0;
        raf = requestAnimationFrame(frame);
      }
    };

    measure();
    story(progress(scrollY)); // right state before the scene is ever seen
    const io = new IntersectionObserver(([e]) => {
      live = e.isIntersecting;
      scene.toggleAttribute('data-live', live);
      start();
    });
    io.observe(scene);
    const remeasure = () => {
      geo = true;
    };
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(remeasure); // (very old browsers: no re-measure)
    [scene, band, ...pills].forEach((el) => ro?.observe(el));

    const move = (e: PointerEvent) => {
      cx = e.clientX;
      cy = e.clientY;
    };
    const enter = () => {
      hover = true;
      stage.setAttribute('data-hover', '');
    };
    const leave = () => {
      hover = false;
      stage.removeAttribute('data-hover');
    };
    if (fine) {
      stage.addEventListener('pointermove', move, { passive: true });
      stage.addEventListener('pointerenter', enter);
      stage.addEventListener('pointerleave', leave);
    }
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      ro?.disconnect();
      stage.removeEventListener('pointermove', move);
      stage.removeEventListener('pointerenter', enter);
      stage.removeEventListener('pointerleave', leave);
      ['data-js', 'data-live'].forEach((a) => scene.removeAttribute(a));
    };
  }, [sceneRef, bandRef, lang]);
}

/** Sets data-live on the element while it is on screen (idle loops pause without it). */
export function useLive(ref: RefObject<HTMLElement>) {
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === 'undefined' || reducedMotion()) return;
    const io = new IntersectionObserver(([e]) => el.toggleAttribute('data-live', e.isIntersecting));
    io.observe(el);
    return () => io.disconnect();
  }, [ref]);
}
