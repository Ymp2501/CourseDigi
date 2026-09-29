// One shared scroll engine for every page: scroll-scrubbed reveals and gentle parallax.
//
//   [data-rv]          slides/fades in as it scrolls up from the bottom edge (and back out if you scroll back).
//   [data-rv="words"]  a heading built with <WordReveal>: each whole word rises out of its own mask.
//   .main .card etc.   (AUTO below) get the same slide/fade without any markup.
//   [data-px]          decorative layer drifting with scroll: --py (−1.5…1.5, 0 = centred in the viewport),
//                      CSS turns it into a translate using the layer's --pxs.
//
// How: element positions are measured once (offsetTop chain, so our own transforms don't feed back) and again
// when the page resizes or content changes; each frame only reads scrollY and writes one custom property,
// --rp (0 hidden → 1 in place), and only when it changed. Items already on screen when they appear (page load,
// data arriving) play in from 0, because --rp eases towards its target instead of jumping. Items side by side
// get a small stagger (--rd). The loop stops as soon as nothing is moving.
// Reduced motion / no rAF: the engine never starts, nothing gets .rv-on, and everything is simply visible.
// Keyboard: focus inside an item shows it fully at once, so focus never lands on something faded.
import { useLayoutEffect } from 'react';
import { reducedMotion } from './useReveal';

const AUTO = '.main .card, .main .step__card, .main .summary, .main .state';
const SEL = `[data-rv], [data-px], ${AUTO}`;

interface Item { el: HTMLElement; top: number; h: number; cur: number; px: boolean; rv: boolean; done: boolean }

const c01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const ease = (x: number) => 1 - (1 - x) ** 3;

function absTop(el: HTMLElement) {
  let y = 0;
  for (let n: HTMLElement | null = el; n; n = n.offsetParent as HTMLElement | null) y += n.offsetTop;
  return y;
}

export function useScrub() {
  useLayoutEffect(() => {
    if (reducedMotion() || typeof requestAnimationFrame === 'undefined') return;
    const root = document.getElementById('root');
    if (!root) return;
    const items = new Map<HTMLElement, Item>();
    let raf = 0, t0 = 0, geo = true, vh = innerHeight, docH = 0;

    const scan = () => {
      for (const it of items.values()) if (!it.el.isConnected) items.delete(it.el);
      root.querySelectorAll<HTMLElement>(SEL).forEach((el) => {
        if (items.has(el) || el.closest('.menu, .city, [data-rv-off]')) return;
        const px = el.hasAttribute('data-px');
        const rv = !px || el.hasAttribute('data-rv');
        items.set(el, { el, top: 0, h: 0, cur: 0, px, rv, done: false });
        if (rv) {
          el.classList.add('rv-on');
          el.style.setProperty('--rp', '0');
        }
      });
      geo = true;
    };
    const measure = () => {
      vh = innerHeight;
      docH = document.documentElement.scrollHeight; // cached: reading it per frame would force a style/layout flush
      const rows = new Map<number, number>();
      for (const it of items.values()) {
        it.top = absTop(it.el);
        it.h = it.el.offsetHeight;
        if (!it.rv || it.done) continue;
        // Side-by-side items (same top, e.g. a card grid) reveal one after another.
        const k = Math.round(it.top / 8);
        const n = rows.get(k) ?? 0;
        rows.set(k, n + 1);
        if (n) it.el.style.setProperty('--rd', String(Math.min(0.36, n * 0.12)));
      }
    };

    const frame = (now: number) => {
      raf = 0;
      const dt = Math.min(0.05, t0 ? (now - t0) / 1000 : 1 / 60);
      t0 = now;
      if (geo) {
        geo = false;
        measure();
      }
      const y = scrollY;
      const end = y + vh >= docH - 2; // bottom of the page: show everything
      const k = 1 - Math.exp(-dt * 9);
      let moving = false;
      for (const it of items.values()) {
        const top = it.top - y;
        if (it.px && top < vh * 2.5 && top + it.h > -vh * 1.5) {
          const v = Math.max(-1.5, Math.min(1.5, (top + it.h / 2 - vh / 2) / vh)).toFixed(3);
          if (it.el.style.getPropertyValue('--py') !== v) it.el.style.setProperty('--py', v);
        }
        if (!it.rv || it.done) continue;
        // 0 when the top edge is at the bottom of the screen, 1 once it has come 30% of the way up.
        const target = end ? 1 : ease(c01((vh - top - vh * 0.02) / (vh * 0.3)));
        let cur = it.cur + (target - it.cur) * k;
        if (Math.abs(target - cur) < 0.004) cur = target;
        else moving = true;
        if (cur === it.cur) continue;
        it.cur = cur;
        if (cur === 1) it.el.classList.remove('rv-on'); // at rest: no transform, no stacking context
        else it.el.classList.add('rv-on');
        it.el.style.setProperty('--rp', cur.toFixed(3));
      }
      if (moving) tick();
      else t0 = 0;
    };
    const tick = () => {
      if (!raf) raf = requestAnimationFrame(frame);
    };
    const reflow = () => {
      geo = true;
      tick();
    };
    const onFocus = (e: FocusEvent) => {
      if ((e.target as HTMLElement).tagName === 'H1') return; // route-change focus on the page title: let it play
      for (let n = e.target as HTMLElement | null; n && n !== root; n = n.parentElement) {
        const it = items.get(n);
        if (it?.rv && !it.done) {
          it.done = true;
          it.cur = 1;
          n.classList.remove('rv-on');
          n.style.setProperty('--rp', '1');
        }
      }
    };

    // New content (route change, data arriving) is registered before the browser paints it.
    const mo = new MutationObserver(() => {
      scan();
      tick();
    });
    mo.observe(root, { childList: true, subtree: true });
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(reflow);
    ro?.observe(document.body);
    addEventListener('scroll', tick, { passive: true });
    addEventListener('resize', reflow);
    document.addEventListener('focusin', onFocus);
    scan();
    tick();
    return () => {
      cancelAnimationFrame(raf);
      mo.disconnect();
      ro?.disconnect();
      removeEventListener('scroll', tick);
      removeEventListener('resize', reflow);
      document.removeEventListener('focusin', onFocus);
      for (const it of items.values()) {
        it.el.classList.remove('rv-on');
        it.el.style.removeProperty('--rp');
      }
    };
  }, []);
}
