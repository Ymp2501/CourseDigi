// "3D phone" for the landing page on laptops (component: components/Phone3D.tsx). Loaded with a dynamic import, so
// Three.js is only downloaded on big screens. A product-render phone (metal frame, glass, camera bump, studio
// reflections) floats over a moving aurora with frosted-glass shapes. Story: the phone turns round, two questions get
// answered on its screen, it shows "Your roadmap", three course cards fly out along a marigold path and get ticked,
// then they merge into a job post: "Hired!".
// Everything is a pure function of the loop time t, so a still frame (reduced motion) or an exact frame is one call.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

export type PhoneTexts = {
  q1: string; a: [string, string, string]; q2: string; b: [string, string];
  roadmap: string; roadmapSub: string; ready: string; congrats: string;
  courses: { title: string; by: string; tags: [string, 'free' | 'paid' | 'lang' | 'cert' | 'plain'][] }[];
  jobKick: string; job: string; jobMeta: string; pay: string; fresher: string; hired: string;
};
export type PhoneOpts = { still: boolean; onCap: (i: number) => void; onFade: (opacity: number) => void };
export type PhoneHandle = { setRunning(on: boolean): void; setPointer(x: number, y: number): void; seek(t: number, dt?: number): void; dispose(): void };

export const LOOP = 15.5;
const STILL_T = 12.6;
const FONT = () => getComputedStyle(document.body).fontFamily || 'system-ui, sans-serif';
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const prog = (a: number, b: number, t: number) => clamp((t - a) / (b - a));
const inOut = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const out3 = (x: number) => 1 - Math.pow(1 - x, 3);
const back = (x: number) => (x <= 0 ? 0 : 1 + 2.2 * Math.pow(x - 1, 3) + 1.2 * Math.pow(x - 1, 2));
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const MARIGOLD = '#ffb020', BLUE = '#2f6bff', GREEN = '#12a150', INK = '#0b1220', MUTED = '#465170';

// ---- 2D helpers -----------------------------------------------------------------------------------------------------
function rr(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  g.beginPath();
  g.roundRect(x, y, w, h, r);
}
function font(g: CanvasRenderingContext2D, size: number, weight = 700) {
  g.font = `${weight} ${size}px ${FONT()}`;
}
function fit(g: CanvasRenderingContext2D, text: string, maxW: number, size: number, weight = 700) {
  let s = size;
  do font(g, s, weight);
  while (g.measureText(text).width > maxW && (s -= 1) > 8);
}
function wrap(g: CanvasRenderingContext2D, text: string, x: number, y: number, maxW: number, lh: number) {
  const words = text.split(' ');
  let line = '';
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (g.measureText(test).width > maxW && line) {
      g.fillText(line, x, y);
      line = w;
      y += lh;
    } else line = test;
  }
  g.fillText(line, x, y);
  return y;
}
function check(g: CanvasRenderingContext2D, cx: number, cy: number, r: number, k = 1) {
  g.save();
  g.translate(cx, cy);
  g.scale(k, k);
  g.fillStyle = GREEN;
  g.beginPath();
  g.arc(0, 0, r, 0, Math.PI * 2);
  g.fill();
  g.strokeStyle = '#fff';
  g.lineWidth = r * 0.22;
  g.lineCap = g.lineJoin = 'round';
  g.beginPath();
  g.moveTo(-r * 0.45, r * 0.02);
  g.lineTo(-r * 0.1, r * 0.36);
  g.lineTo(r * 0.5, -r * 0.34);
  g.stroke();
  g.restore();
}
const CHIP: Record<string, [string, string]> = {
  free: ['#d9f7e6', '#0b6b3a'], paid: ['#fff1d6', '#8a4b00'], pay: ['#fff1d6', '#8a4b00'], lang: ['#eef3ff', '#1e3a8a'],
  cert: ['#f3e8ff', '#5b21b6'], plain: ['#eef3ff', '#1e3a8a'],
};
function chips(g: CanvasRenderingContext2D, list: [string, string][], x: number, y: number, size: number) {
  font(g, size, 800);
  g.textBaseline = 'middle';
  for (const [text, kind] of list) {
    const w = g.measureText(text).width + size * 1.3, h = size * 1.9;
    rr(g, x, y, w, h, h / 2);
    g.fillStyle = CHIP[kind][0];
    g.fill();
    g.fillStyle = CHIP[kind][1];
    g.fillText(text, x + size * 0.65, y + h / 2 + 1);
    x += w + size * 0.5;
  }
}

// ---- 3D helpers ---------------------------------------------------------------------------------------------------
function rrShape(w: number, h: number, r: number) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return s;
}
/** A flat rounded rectangle whose UVs span 0…1 (so a canvas texture fills it exactly). */
function rrPlane(w: number, h: number, r: number) {
  const g = new THREE.ShapeGeometry(rrShape(w, h, r), 12);
  const p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / w + 0.5, p.getY(i) / h + 0.5);
  return g;
}
/** A rounded slab, centred on z = 0, with softly bevelled edges. */
function slab(w: number, h: number, r: number, depth: number, bevel: number) {
  const g = new THREE.ExtrudeGeometry(rrShape(w - bevel * 2, h - bevel * 2, Math.max(0.01, r - bevel)), {
    depth, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 8, curveSegments: 16,
  });
  g.translate(0, 0, -depth / 2);
  return g;
}

// ---- the scene ----------------------------------------------------------------------------------------------------
export function createPhone(host: HTMLElement, texts: PhoneTexts, opts: PhoneOpts): PhoneHandle {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.0;
  host.appendChild(renderer.domElement);

  const disposables: { dispose(): void }[] = [];
  const keep = <T extends { dispose(): void }>(x: T) => (disposables.push(x), x);
  const canvasTex = (w: number, h: number, draw?: (g: CanvasRenderingContext2D) => void) => {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const g = c.getContext('2d')!;
    draw?.(g);
    const tx = keep(new THREE.CanvasTexture(c));
    tx.colorSpace = THREE.SRGBColorSpace;
    tx.anisotropy = renderer.capabilities.getMaxAnisotropy();
    return { tx, g, c };
  };

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  scene.environment = keep(pmrem.fromScene(room, 0.04).texture);
  room.dispose();
  pmrem.dispose();
  const camera = new THREE.PerspectiveCamera(30, 2, 1, 200);
  camera.position.set(0, 0, 40);
  const key = new THREE.DirectionalLight('#ffffff', 1.6);
  key.position.set(-10, 14, 18);
  scene.add(key, new THREE.AmbientLight('#ffffff', 0.25));

  // ---- aurora backdrop: soft colour fields drifting over a pale base (opaque, so the glass refracts it) ----
  const auroraMat = keep(new THREE.ShaderMaterial({
    uniforms: { uT: { value: 0 } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `
      varying vec2 vUv; uniform float uT;
      vec3 blob(vec3 col, vec2 p, vec3 c, float r, float k){ vec2 d = (vUv - p) * vec2(1.9, 1.0); return mix(col, c, k * exp(-dot(d,d) / (r*r))); }
      void main(){
        float t = uT * 0.12;
        // deep midnight: navy rising to indigo, with soft glows of indigo, blue, marigold, cyan and plum
        vec3 col = mix(vec3(0.020,0.031,0.090), vec3(0.055,0.059,0.180), vUv.y);
        col = blob(col, vec2(0.30 + 0.10*sin(t*1.3), 0.70 + 0.08*cos(t*1.1)), vec3(0.20,0.24,0.72), 0.30, 0.75);
        col = blob(col, vec2(0.68 + 0.09*cos(t*0.9), 0.32 + 0.10*sin(t*1.4)), vec3(0.06,0.42,0.62), 0.26, 0.55);
        col = blob(col, vec2(0.82 + 0.07*sin(t*1.7), 0.80 + 0.06*cos(t*0.8)), vec3(0.95,0.62,0.18), 0.16, 0.45);
        col = blob(col, vec2(0.14 + 0.06*cos(t*1.2), 0.22 + 0.07*sin(t*1.6)), vec3(0.42,0.18,0.55), 0.22, 0.55);
        col = blob(col, vec2(0.50 + 0.12*sin(t*0.7), 0.50 + 0.05*cos(t*1.9)), vec3(0.16,0.20,0.55), 0.28, 0.4);
        // a little grain so the gradient never bands
        float n = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898,78.233))) * 43758.5453);
        gl_FragColor = vec4(col + (n - 0.5) / 255.0 * 2.0, 1.0);
      }`,
    depthWrite: false,
  }));
  const aurora = new THREE.Mesh(keep(new THREE.PlaneGeometry(120, 64)), auroraMat);
  aurora.position.z = -30;
  aurora.renderOrder = -1;
  scene.add(aurora);

  // ---- stars twinkling over the midnight backdrop ----
  const STARS = 160;
  const starPos = new Float32Array(STARS * 3), starPh = new Float32Array(STARS);
  for (let i = 0; i < STARS; i++) {
    const r = (n: number) => { const x = Math.sin(i * 12.9898 + n * 78.233) * 43758.5453; return x - Math.floor(x); };
    starPos.set([(r(1) - 0.5) * 110, (r(2) - 0.5) * 58, -28 + r(3) * 2], i * 3);
    starPh[i] = r(4) * Math.PI * 2;
  }
  const starGeo = keep(new THREE.BufferGeometry());
  starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3));
  starGeo.setAttribute('aPh', new THREE.BufferAttribute(starPh, 1));
  const starMat = keep(new THREE.ShaderMaterial({
    uniforms: { uT: { value: 0 }, uPx: { value: renderer.getPixelRatio() } },
    vertexShader: 'attribute float aPh; uniform float uT; uniform float uPx; varying float vA; void main(){ vA = 0.35 + 0.65 * (0.5 + 0.5 * sin(uT * 1.6 + aPh)); gl_PointSize = (1.4 + 1.6 * fract(aPh * 3.7)) * uPx; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: 'varying float vA; void main(){ float d = length(gl_PointCoord - 0.5); if (d > 0.5) discard; gl_FragColor = vec4(vec3(1.0, 0.97, 0.9), vA * (1.0 - d * 2.0)); }',
    transparent: true, depthWrite: false,
  }));
  const stars = new THREE.Points(starGeo, starMat);
  stars.renderOrder = -1;
  scene.add(stars);

  // ---- frosted glass shapes drifting at different depths ----
  const glassMat = keep(new THREE.MeshPhysicalMaterial({
    color: '#ffffff', metalness: 0, roughness: 0.3, transmission: 1, thickness: 2.2, ior: 1.45,
    attenuationColor: new THREE.Color('#b9c8ff'), attenuationDistance: 10, clearcoat: 1, clearcoatRoughness: 0.15,
    iridescence: 0.35, iridescenceIOR: 1.3, envMapIntensity: 1.1,
  }));
  const shapes = [
    { g: new THREE.TorusGeometry(2.1, 0.75, 32, 96), p: [-20, 8.2, -10], s: 1 },
    { g: new THREE.SphereGeometry(2.1, 48, 32), p: [16.5, -6.5, -7], s: 1 },
    { g: new RoundedBoxGeometry(3.2, 3.2, 3.2, 6, 0.7), p: [13.5, 7.5, -14], s: 1 },
    { g: new THREE.CapsuleGeometry(1.1, 2.6, 12, 32), p: [-15, -7, -5], s: 1 },
    { g: new THREE.IcosahedronGeometry(1.7, 0), p: [6, -10.5, -12], s: 1 },
    { g: new THREE.TorusGeometry(1.3, 0.45, 24, 64), p: [21, 1, -18], s: 1 },
    { g: new THREE.SphereGeometry(1.0, 32, 24), p: [-22, -1, -15], s: 1 },
  ].map((d, i) => {
    const m = new THREE.Mesh(keep(d.g), glassMat);
    m.position.set(d.p[0], d.p[1], d.p[2]);
    scene.add(m);
    return { m, base: new THREE.Vector3(...d.p), ph: i * 1.7 };
  });

  // everything that tilts with the mouse
  const world = new THREE.Group();
  scene.add(world);

  // ---- the phone ----
  const W = 7.2, H = 15, D = 0.6, BEV = 0.16, R = 1.2;
  const FRONT = D / 2 + BEV;
  const phone = new THREE.Group();
  world.add(phone);
  const frameMat = keep(new THREE.MeshPhysicalMaterial({ color: '#c7ccd6', metalness: 1, roughness: 0.26, clearcoat: 0.4, clearcoatRoughness: 0.2 }));
  phone.add(new THREE.Mesh(keep(slab(W, H, R, D, BEV)), frameMat));
  // front glass (black bezel) + the display + a reflection layer over it
  const bezelMat = keep(new THREE.MeshPhysicalMaterial({ color: '#05070c', metalness: 0, roughness: 0.06, clearcoat: 1, clearcoatRoughness: 0.03 }));
  const bezel = new THREE.Mesh(keep(rrPlane(W - 0.18, H - 0.18, R - 0.09)), bezelMat);
  bezel.position.z = FRONT + 0.002;
  const SW = W - 0.62, SH = H - 0.62;
  const CW = 900, CH = Math.round((900 * SH) / SW), S = CW / 300; // the screen is drawn in a 300-px-wide design space
  const screen = canvasTex(CW, CH);
  const display = new THREE.Mesh(keep(rrPlane(SW, SH, R - 0.3)), keep(new THREE.MeshBasicMaterial({ map: screen.tx, toneMapped: false })));
  display.position.z = FRONT + 0.004;
  // a soft diagonal sheen on the glass that slides as the phone turns
  const sheenTex = canvasTex(256, 512, (g) => {
    const gr = g.createLinearGradient(0, 0, 256, 512);
    gr.addColorStop(0.0, 'rgba(255,255,255,0)');
    gr.addColorStop(0.38, 'rgba(255,255,255,0)');
    gr.addColorStop(0.47, 'rgba(255,255,255,0.55)');
    gr.addColorStop(0.53, 'rgba(255,255,255,0.18)');
    gr.addColorStop(0.62, 'rgba(255,255,255,0)');
    gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr;
    g.fillRect(0, 0, 256, 512);
  }).tx;
  sheenTex.wrapS = THREE.ClampToEdgeWrapping;
  const glare = new THREE.Mesh(
    keep(rrPlane(W - 0.18, H - 0.18, R - 0.09)),
    keep(new THREE.MeshBasicMaterial({ map: sheenTex, transparent: true, opacity: 0.32, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false })),
  );
  glare.position.z = FRONT + 0.008;
  phone.add(bezel, display, glare);
  // back: satin glass in deep blue titanium, camera bump with three lenses and a flash
  const backMat = keep(new THREE.MeshPhysicalMaterial({ color: '#33415f', metalness: 0.35, roughness: 0.42, clearcoat: 0.7, clearcoatRoughness: 0.35 }));
  const backPlate = new THREE.Mesh(keep(rrPlane(W - 0.18, H - 0.18, R - 0.09)), backMat);
  backPlate.position.z = -FRONT - 0.002;
  backPlate.rotation.y = Math.PI;
  phone.add(backPlate);
  const bump = new THREE.Group();
  bump.position.set(W / 2 - 2.0, H / 2 - 2.0, -FRONT);
  bump.rotation.y = Math.PI;
  const bumpBody = new THREE.Mesh(keep(slab(3.1, 3.1, 0.85, 0.12, 0.08)), keep(new THREE.MeshPhysicalMaterial({ color: '#3d4b6b', metalness: 0.4, roughness: 0.25, clearcoat: 1 })));
  bumpBody.position.z = 0.12;
  bump.add(bumpBody);
  const ringMat = keep(new THREE.MeshPhysicalMaterial({ color: '#d5dae3', metalness: 1, roughness: 0.2 }));
  const lensMat = keep(new THREE.MeshPhysicalMaterial({ color: '#06080d', metalness: 0.2, roughness: 0.05, clearcoat: 1, iridescence: 0.6 }));
  const ringGeo = keep(new THREE.CylinderGeometry(0.58, 0.6, 0.22, 48)), lensGeo = keep(new THREE.CylinderGeometry(0.42, 0.42, 0.24, 48));
  for (const [x, y] of [[-0.7, 0.7], [-0.7, -0.7], [0.7, 0]]) {
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = Math.PI / 2;
    ring.position.set(x, y, 0.3);
    const lens = new THREE.Mesh(lensGeo, lensMat);
    lens.rotation.x = Math.PI / 2;
    lens.position.set(x, y, 0.32);
    bump.add(ring, lens);
  }
  const flash = new THREE.Mesh(keep(new THREE.CircleGeometry(0.16, 24)), keep(new THREE.MeshBasicMaterial({ color: '#fff4dc' })));
  flash.position.set(0.75, 0.95, 0.3);
  bump.add(flash);
  phone.add(bump);
  // side buttons
  const btnGeo = keep(new RoundedBoxGeometry(0.14, 1, 0.34, 3, 0.06));
  for (const [x, y, h] of [[-W / 2 - 0.03, 3.6, 0.7], [-W / 2 - 0.03, 2.2, 1.3], [-W / 2 - 0.03, 0.5, 1.3], [W / 2 + 0.03, 2.4, 2.2]]) {
    const b = new THREE.Mesh(btnGeo, frameMat);
    b.scale.y = h;
    b.position.set(x, y, 0);
    phone.add(b);
  }

  // ---- the screen UI (redrawn only when its state changes) ----
  const A = texts.a, B = texts.b;
  let lastKey = '';
  function drawScreen(t: number) {
    const st = {
      p1: prog(2.5, 2.75, t), r1: prog(2.5, 3.1, t), q2: inOut(prog(3.1, 3.5, t)), p2: prog(4.0, 4.25, t), r2: prog(4.0, 4.6, t),
      rm: inOut(prog(4.6, 5.0, t)), ring: inOut(prog(8.0, 9.6, t)), tk: [prog(8.0, 8.3, t), prog(8.6, 8.9, t), prog(9.2, 9.5, t)],
      js: inOut(prog(10.4, 10.8, t)), pop: back(prog(10.7, 11.2, t)),
    };
    const k = [st.p1, st.r1, st.q2, st.p2, st.r2, st.rm, st.ring, ...st.tk, st.js, st.pop].map((v) => v.toFixed(3)).join();
    if (k === lastKey) return;
    lastKey = k;
    const g = screen.g;
    g.setTransform(S, 0, 0, S, 0, 0);
    const w = 300, h = CH / S;
    const bg = g.createLinearGradient(0, 0, 0, h);
    bg.addColorStop(0, '#ffffff');
    bg.addColorStop(1, '#eef3ff');
    g.fillStyle = bg;
    g.fillRect(0, 0, w, h);
    g.textBaseline = 'alphabetic';
    g.textAlign = 'left';

    const brand = (y: number) => {
      font(g, 15, 800);
      drawHand(g, 20, y - 14, 18, MARIGOLD);
      g.fillStyle = INK;
      g.fillText('Raasta', 40, y);
    };
    const option = (x: number, y: number, label: string, pick: number) => {
      rr(g, x + 22, y, 256, 50, 14);
      g.fillStyle = pick > 0 ? `rgba(232,239,255,${pick})` : '#ffffff';
      g.fill();
      g.fillStyle = '#ffffff';
      g.lineWidth = 1.5;
      g.strokeStyle = pick > 0.5 ? BLUE : '#c7d4f2';
      g.stroke();
      g.beginPath();
      g.arc(x + 46, y + 25, 8, 0, Math.PI * 2);
      g.lineWidth = 2 + pick * 3;
      g.strokeStyle = pick > 0.5 ? BLUE : '#6f7b99';
      g.stroke();
      font(g, 16, 700);
      g.fillStyle = INK;
      g.fillText(label, x + 66, y + 31);
    };
    const ripple = (x: number, y: number, r: number) => {
      if (r <= 0 || r >= 1) return;
      g.beginPath();
      g.arc(x, y, 12 + 70 * out3(r), 0, Math.PI * 2);
      g.fillStyle = `rgba(47,107,255,${0.22 * (1 - r)})`;
      g.fill();
    };

    // questions panel
    const qx = -w * st.rm;
    if (st.rm < 1) {
      brand(66);
      rr(g, qx + 22, 82, 256, 6, 3);
      g.fillStyle = '#e3ebff';
      g.fill();
      const bar = g.createLinearGradient(qx + 22, 0, qx + 278, 0);
      bar.addColorStop(0, BLUE);
      bar.addColorStop(1, '#22d3ee');
      rr(g, qx + 22, 82, 256 * (0.34 + 0.33 * st.p1 + 0.33 * st.p2), 6, 3);
      g.fillStyle = bar;
      g.fill();
      const x1 = qx - w * st.q2, x2 = qx + w * (1 - st.q2);
      font(g, 21, 800);
      g.fillStyle = INK;
      wrap(g, texts.q1, x1 + 22, 128, 256, 27);
      A.forEach((a, i) => option(x1, 190 + i * 62, a, i === 1 ? st.p1 : 0));
      ripple(x1 + 200, 190 + 62 + 25, st.r1);
      font(g, 21, 800);
      g.fillStyle = INK;
      wrap(g, texts.q2, x2 + 22, 128, 256, 27);
      B.forEach((b, i) => option(x2, 190 + i * 62, b, i === 0 ? st.p2 : 0));
      ripple(x2 + 190, 190 + 25, st.r2);
    }
    // roadmap panel
    const rx = w * (1 - st.rm) - w * st.js;
    if (st.rm > 0 && st.js < 1) {
      g.save();
      g.translate(rx, 0);
      brand(66);
      font(g, 25, 800);
      g.fillStyle = INK;
      g.fillText(texts.roadmap, 22, 112);
      font(g, 13, 600);
      g.fillStyle = MUTED;
      g.fillText(texts.roadmapSub, 22, 134);
      g.lineWidth = 6;
      g.lineCap = 'round';
      g.strokeStyle = '#e3ebff';
      g.beginPath();
      g.arc(46, 186, 22, 0, Math.PI * 2);
      g.stroke();
      if (st.ring > 0) {
        g.strokeStyle = GREEN;
        g.beginPath();
        g.arc(46, 186, 22, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * st.ring);
        g.stroke();
      }
      font(g, 11, 800);
      g.fillStyle = INK;
      g.textAlign = 'center';
      g.fillText(`${Math.round(st.ring * 100)}%`, 46, 190);
      g.textAlign = 'left';
      fit(g, texts.ready, 190, 15, 800);
      g.fillText(texts.ready, 82, 192);
      texts.courses.forEach((c, i) => {
        const y = 236 + i * 76;
        rr(g, 22, y, 256, 64, 16);
        g.fillStyle = '#ffffff';
        g.fill();
        g.lineWidth = 1.5;
        g.strokeStyle = st.tk[i] > 0.5 ? GREEN : '#dbe3f4';
        g.stroke();
        g.fillStyle = MARIGOLD;
        g.beginPath();
        g.arc(48, y + 32, 13, 0, Math.PI * 2);
        g.fill();
        font(g, 13, 800);
        g.fillStyle = '#1b1300';
        g.textAlign = 'center';
        g.fillText(String(i + 1), 48, y + 37);
        g.textAlign = 'left';
        g.fillStyle = INK;
        fit(g, c.title, 170, 14, 800);
        g.fillText(c.title, 70, y + 29);
        font(g, 11, 600);
        g.fillStyle = MUTED;
        g.fillText(c.by, 70, y + 47);
        if (st.tk[i] > 0) check(g, 256, y + 32, 11, back(st.tk[i]));
      });
      g.restore();
    }
    // done panel
    if (st.js > 0) {
      g.save();
      g.translate(w * (1 - st.js), 0);
      const cy = h * 0.4;
      [[-70, -60, BLUE], [80, -40, MARIGOLD], [-60, 70, '#ef6f8b'], [70, 60, '#22d3ee'], [0, -95, GREEN], [-95, 5, MARIGOLD], [98, 10, BLUE]].forEach(([dx, dy, c]) => {
        g.fillStyle = c as string;
        g.beginPath();
        g.arc(150 + (dx as number) * st.pop, cy + (dy as number) * st.pop, 5, 0, Math.PI * 2);
        g.fill();
      });
      check(g, 150, cy, 44, Math.max(0.01, st.pop));
      font(g, 24, 800);
      g.fillStyle = INK;
      g.textAlign = 'center';
      g.fillText(texts.congrats, 150, cy + 92);
      font(g, 14, 600);
      g.fillStyle = MUTED;
      g.fillText(texts.job, 150, cy + 118);
      g.textAlign = 'left';
      g.restore();
    }
    // status bar + dynamic island on top
    g.fillStyle = INK;
    font(g, 13, 700);
    g.fillText('9:41', 30, 27);
    rr(g, 102, 10, 96, 28, 14);
    g.fillStyle = '#000';
    g.fill();
    for (let i = 0; i < 4; i++) {
      rr(g, 236 + i * 5, 24 - i * 2.5, 3.5, 5 + i * 2.5, 1);
      g.fillStyle = INK;
      g.fill();
    }
    rr(g, 260, 15, 22, 11, 3);
    g.lineWidth = 1.2;
    g.strokeStyle = INK;
    g.stroke();
    rr(g, 262, 17, 15, 7, 2);
    g.fill();
    screen.tx.needsUpdate = true;
  }

  // ---- course cards ----
  const CARD_W = 8.6, CARD_H = 3.5;
  const cardGeo = keep(slab(CARD_W, CARD_H, 0.55, 0.1, 0.06));
  const cardFaceGeo = keep(rrPlane(CARD_W - 0.02, CARD_H - 0.02, 0.53));
  const cardMat = keep(new THREE.MeshPhysicalMaterial({ color: '#ffffff', roughness: 0.35, clearcoat: 1, clearcoatRoughness: 0.12 }));
  const rimGeo = keep(rrPlane(CARD_W + 0.34, CARD_H + 0.34, 0.7));
  const tickTex = canvasTex(256, 256, (g) => check(g, 128, 128, 118)).tx;
  const tickGeo = keep(new THREE.CircleGeometry(0.55, 40));
  const cardFace = (draw: (g: CanvasRenderingContext2D, w: number, h: number) => void, w = 1024, h = Math.round((1024 * CARD_H) / CARD_W)) =>
    canvasTex(w, h, (g) => {
      g.fillStyle = '#ffffff';
      g.fillRect(0, 0, w, h);
      draw(g, w, h);
    }).tx;
  const cards = texts.courses.map((c, i) => {
    const grp = new THREE.Group();
    const body = new THREE.Mesh(cardGeo, cardMat);
    const face = new THREE.Mesh(cardFaceGeo, keep(new THREE.MeshBasicMaterial({
      toneMapped: false,
      map: cardFace((g) => {
        g.fillStyle = MARIGOLD;
        g.beginPath();
        g.arc(92, 104, 52, 0, Math.PI * 2);
        g.fill();
        font(g, 56, 800);
        g.fillStyle = '#1b1300';
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        g.fillText(String(i + 1), 92, 108);
        g.textAlign = 'left';
        g.textBaseline = 'alphabetic';
        g.fillStyle = INK;
        fit(g, c.title, 740, 58, 800);
        g.fillText(c.title, 172, 118);
        font(g, 38, 600);
        g.fillStyle = MUTED;
        g.fillText(c.by, 172, 176);
        chips(g, c.tags, 172, 222, 34);
      }),
    })));
    face.position.z = 0.05 + 0.061;
    const rim = new THREE.Mesh(rimGeo, keep(new THREE.MeshBasicMaterial({ color: '#2ad07a', transparent: true, opacity: 0, toneMapped: false, depthWrite: false })));
    rim.position.z = -0.12;
    const tick = new THREE.Mesh(tickGeo, keep(new THREE.MeshBasicMaterial({ map: tickTex, transparent: true, toneMapped: false })));
    tick.position.set(CARD_W / 2 - 0.55, CARD_H / 2 - 0.55, 0.2);
    grp.add(rim, body, face, tick);
    world.add(grp);
    return { grp, rim, tick };
  });
  const CARD_POS = [new THREE.Vector3(-1.2, -4.3, 2), new THREE.Vector3(4.6, 0.2, 3), new THREE.Vector3(10.4, 4.7, 4)];

  // the marigold path that joins them (drawn in as it grows; dashes flow along it)
  const dashTex = canvasTex(64, 8, (g) => {
    g.fillStyle = MARIGOLD;
    g.fillRect(0, 0, 40, 8);
  }).tx;
  dashTex.wrapS = THREE.RepeatWrapping;
  dashTex.repeat.set(46, 1);
  const curve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-7.4, -2.2, 0.8), new THREE.Vector3(-4.6, -4.6, 1.4), new THREE.Vector3(-1.2, -4.3, 1.6),
    new THREE.Vector3(2.0, -1.8, 2.2), new THREE.Vector3(4.6, 0.2, 2.6), new THREE.Vector3(7.6, 2.4, 3.2), new THREE.Vector3(10.4, 4.7, 3.6), new THREE.Vector3(14.6, 6.4, 3.8),
  ]);
  const tubeGeo = keep(new THREE.TubeGeometry(curve, 240, 0.085, 10, false));
  const tube = new THREE.Mesh(tubeGeo, keep(new THREE.MeshBasicMaterial({ map: dashTex, transparent: true, alphaTest: 0.5, toneMapped: false })));
  const glowTube = new THREE.Mesh(keep(new THREE.TubeGeometry(curve, 240, 0.26, 10, false)), keep(new THREE.MeshBasicMaterial({ color: '#ffcf70', transparent: true, opacity: 0.22, depthWrite: false, toneMapped: false })));
  world.add(glowTube, tube);
  const tubeCount = tubeGeo.index!.count;

  // ---- the job post + "Hired!" ----
  const JOB_W = 11.4, JOB_H = 5.2;
  const job = new THREE.Group();
  const jobBody = new THREE.Mesh(keep(slab(JOB_W, JOB_H, 0.75, 0.12, 0.07)), cardMat);
  const jobFace = new THREE.Mesh(keep(rrPlane(JOB_W - 0.02, JOB_H - 0.02, 0.73)), keep(new THREE.MeshBasicMaterial({
    toneMapped: false,
    map: cardFace((g, w) => {
      g.textBaseline = 'alphabetic';
      font(g, 32, 700);
      g.fillStyle = MUTED;
      g.fillText(texts.jobKick.toUpperCase(), 70, 98);
      g.fillStyle = INK;
      fit(g, texts.job, w - 140, 76, 800);
      g.fillText(texts.job, 70, 190);
      font(g, 36, 600);
      g.fillStyle = MUTED;
      g.fillText(texts.jobMeta, 70, 252);
      chips(g, [[texts.pay, 'pay'], [texts.fresher, 'plain']], 70, 300, 34);
    }, 1024, Math.round((1024 * JOB_H) / JOB_W)),
  })));
  jobFace.position.z = 0.06 + 0.071;
  job.add(jobBody, jobFace);
  const badgeW = 4.4, badgeH = 1.45;
  const badgeTex = canvasTex(704, 232, (g) => {
    const gr = g.createLinearGradient(0, 0, 704, 232);
    gr.addColorStop(0, '#ffd27a');
    gr.addColorStop(0.5, MARIGOLD);
    gr.addColorStop(1, '#f59e0b');
    g.fillStyle = gr;
    g.fillRect(0, 0, 704, 232);
    g.fillStyle = '#1b1300';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    fit(g, `✓ ${texts.hired}`, 600, 110, 900);
    g.fillText(`✓ ${texts.hired}`, 352, 124);
  }).tx;
  const badge = new THREE.Group();
  const badgeBody = new THREE.Mesh(keep(slab(badgeW, badgeH, badgeH / 2, 0.16, 0.08)), keep(new THREE.MeshPhysicalMaterial({ color: '#ffb020', roughness: 0.3, clearcoat: 1, metalness: 0.1 })));
  const badgeFace = new THREE.Mesh(keep(rrPlane(badgeW - 0.04, badgeH - 0.04, badgeH / 2 - 0.02)), keep(new THREE.MeshBasicMaterial({ map: badgeTex, toneMapped: false })));
  badgeFace.position.z = 0.08 + 0.081;
  badge.add(badgeBody, badgeFace);
  badge.position.set(JOB_W / 2 - 1.4, JOB_H / 2 + 0.1, 0.5);
  job.add(badge);
  world.add(job);
  const CONF = 110;
  const confetti = new THREE.InstancedMesh(keep(new THREE.PlaneGeometry(0.22, 0.34)), keep(new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, toneMapped: false })), CONF);
  const CC = ['#ffb020', '#2f6bff', '#22d3ee', '#ef6f8b', '#16a34a', '#a855f7'].map((c) => new THREE.Color(c));
  const confData = Array.from({ length: CONF }, (_, i) => {
    const a = (i / CONF) * Math.PI * 2 + Math.sin(i * 7.1) * 0.4, sp = 5 + ((i * 37) % 11);
    confetti.setColorAt(i, CC[i % CC.length]);
    return { vx: Math.cos(a) * sp * 0.55, vy: 5 + ((i * 53) % 7), vz: Math.sin(a) * sp * 0.3 + 1.5, spin: ((i % 7) - 3) * 3.2, delay: (i % 6) * 0.03 };
  });
  confetti.frustumCulled = false;
  world.add(confetti);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), v3 = new THREE.Vector3(), one = new THREE.Vector3(1, 1, 1);
  const JOB_POS = new THREE.Vector3(4.2, 0.2, 3.4);

  // ---- per-frame update ----
  const pointer = { x: 0, y: 0, sx: 0, sy: 0 };
  let lastCap = -1;
  const screenWorld = new THREE.Vector3();
  function update(t: number, dt: number) {
    pointer.sx += (pointer.x - pointer.sx) * Math.min(1, dt * 3);
    pointer.sy += (pointer.y - pointer.sy) * Math.min(1, dt * 3);
    world.rotation.set(pointer.sy * 0.18, pointer.sx * 0.32, 0);
    world.position.y = Math.sin(t * 1.1) * 0.12;
    auroraMat.uniforms.uT.value = t + 40;
    starMat.uniforms.uT.value = t;
    stars.position.set(-pointer.sx * 3.4, pointer.sy * 2.2, 0);
    aurora.position.set(-pointer.sx * 3, pointer.sy * 2, -30);
    shapes.forEach((s, i) => {
      s.m.position.set(s.base.x - pointer.sx * (2 + i * 0.3), s.base.y + Math.sin(t * 0.6 + s.ph) * 0.7 + pointer.sy * 1.2, s.base.z);
      s.m.rotation.set(t * 0.15 + s.ph, t * 0.22 + s.ph * 0.5, 0);
    });

    // phone: flies in showing its back, turns to the front; steps aside for the cards; backs off for the job
    const kIn = out3(prog(0, 1.7, t)), kSide = inOut(prog(4.6, 5.6, t)), kBack = inOut(prog(10.1, 11.0, t));
    phone.position.set(
      lerp(lerp(lerp(3, 0, kIn), -9, kSide), -12.5, kBack),
      lerp(-6, 0, kIn) + lerp(0, -0.4, kBack),
      lerp(lerp(-14, 0, kIn), 0, kSide) + lerp(0, -3.5, kBack),
    );
    phone.rotation.set(lerp(0.35, 0.06, kIn), lerp(lerp(lerp(Math.PI + 0.5, -0.28, kIn), 0.34, kSide), 0.5, kBack) + Math.sin(t * 0.8) * 0.03, lerp(-0.2, 0.02, kIn));
    phone.updateMatrixWorld();
    screenWorld.set(0, 0, FRONT).applyMatrix4(phone.matrix);
    sheenTex.offset.x = clamp(phone.rotation.y * 0.9, -0.6, 0.6);
    drawScreen(t);

    // cards fly out of the screen, fan out, get ticked; then sweep together into the job post
    const kMerge = inOut(prog(10.1, 10.8, t));
    cards.forEach((c, i) => {
      const k = out3(prog(5.6 + i * 0.18, 6.8 + i * 0.18, t));
      const tgt = CARD_POS[i];
      c.grp.visible = k > 0 && kMerge < 1;
      const x = lerp(lerp(screenWorld.x, tgt.x, k), JOB_POS.x, kMerge), y = lerp(lerp(screenWorld.y, tgt.y, k), JOB_POS.y, kMerge);
      const z = lerp(lerp(screenWorld.z, tgt.z, k) + Math.sin(Math.PI * k) * 3, JOB_POS.z, kMerge);
      c.grp.position.set(x, y, z);
      c.grp.rotation.set(lerp(0.2, 0.05, k), lerp(0.34, -0.22, k) + Math.sin(t * 0.9 + i) * 0.03 * k, lerp(0, (i - 1) * 0.03, k));
      c.grp.scale.setScalar(Math.max(0.001, lerp(0.22, 1, k) * (1 - kMerge * 0.6)));
      const tk = prog(8.0 + i * 0.6, 8.3 + i * 0.6, t);
      c.tick.scale.setScalar(Math.max(0.001, back(tk)));
      (c.rim.material as THREE.MeshBasicMaterial).opacity = tk * 0.85;
    });
    // the path draws in, then hides as the cards leave
    const kPath = inOut(prog(6.7, 7.8, t));
    const n = Math.floor((tubeCount * kPath) / 3) * 3;
    tubeGeo.setDrawRange(0, n);
    (glowTube.geometry as THREE.BufferGeometry).setDrawRange(0, n);
    tube.visible = glowTube.visible = kPath > 0 && kMerge < 0.3;
    dashTex.offset.x = -t * 1.4;

    // job card + badge + confetti
    const kJob = back(prog(10.6, 11.3, t));
    job.visible = kJob > 0;
    job.position.copy(JOB_POS);
    job.rotation.set(0.04, -0.2 + Math.sin(t * 0.8) * 0.03, 0);
    job.scale.setScalar(Math.max(0.001, lerp(0.4, 1, kJob)));
    const kB = back(prog(11.4, 11.9, t));
    badge.scale.setScalar(Math.max(0.001, kB));
    badge.rotation.z = lerp(-0.5, -0.12, prog(11.4, 11.9, t));
    const ct = t - 11.45;
    confetti.visible = ct > 0 && ct < 3;
    if (confetti.visible)
      confData.forEach((c, i) => {
        const s = Math.max(0, ct - c.delay);
        v3.set(JOB_POS.x + 3.2 + c.vx * s, JOB_POS.y + 2.8 + c.vy * s - 6 * s * s, JOB_POS.z + 0.6 + c.vz * s);
        e.set(c.spin * s, c.spin * s * 0.6, c.spin * 0.3 * s);
        q.setFromEuler(e);
        m4.compose(v3, q, one.setScalar(s < 2.2 ? 1 : Math.max(0.001, 1 - (s - 2.2) / 0.8)));
        confetti.setMatrixAt(i, m4);
      });
    confetti.instanceMatrix.needsUpdate = true;

    const cap = t < 4.6 ? 0 : t < 10.1 ? 1 : 2;
    if (cap !== lastCap) opts.onCap((lastCap = cap));
    opts.onFade(opts.still ? 1 : Math.min(prog(0, 0.35, t), 1 - prog(LOOP - 0.6, LOOP, t)));
  }

  // ---- size, loop ----
  let t = opts.still ? STILL_T : 0, running = false, raf = 0, last = 0;
  const resize = () => {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // keep the whole story in frame on narrower laptops
    camera.position.z = 40 * Math.max(1, 2.05 / camera.aspect) ** 0.85;
    camera.updateProjectionMatrix();
  };
  const ro = new ResizeObserver(() => {
    resize();
    if (!running) renderer.render(scene, camera);
  });
  ro.observe(host);
  resize();
  const frame = (now: number) => {
    const dt = Math.min(0.05, last ? (now - last) / 1000 : 0);
    last = now;
    t += dt;
    if (t >= LOOP) t = 0;
    update(t, dt);
    renderer.render(scene, camera);
    raf = requestAnimationFrame(frame);
  };
  update(t, 1);
  renderer.render(scene, camera);

  return {
    setRunning(on) {
      if (opts.still || on === running) return;
      running = on;
      if (on) {
        last = 0;
        raf = requestAnimationFrame(frame);
      } else cancelAnimationFrame(raf);
    },
    setPointer(x, y) {
      pointer.x = x;
      pointer.y = y;
    },
    seek(to, dt = 1 / 30) {
      t = to;
      update(t, dt);
      renderer.render(scene, camera);
    },
    dispose() {
      cancelAnimationFrame(raf);
      ro.disconnect();
      disposables.forEach((d) => d.dispose());
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}

/** The Raasta hand logo (components/Icons.tsx RaastaHand) drawn on a canvas: shapes filled, the cuts erased. */
function drawHand(g: CanvasRenderingContext2D, x: number, y: number, size: number, color: string) {
  const k = size / 48;
  const rects: Array<[number, number, number, number, number]> = [
    [3.5, 17.2, 7, 17.6, 1.6], [9, 14.6, 17, 22.6, 6.4], [21, 14.6, 23.5, 7.2, 3.6],
    [21, 21.6, 11.4, 5.6, 2.8], [21, 26.6, 10.6, 5.6, 2.8], [20, 31.6, 9.4, 5.6, 2.8],
  ];
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(size * 4);
  const h = c.getContext('2d')!;
  h.scale((k * c.width) / size, (k * c.width) / size);
  h.fillStyle = color;
  for (const [rx, ry, rw, rh, r] of rects) {
    h.beginPath();
    h.roundRect(rx, ry, rw, rh, r);
    h.fill();
  }
  h.globalCompositeOperation = 'destination-out';
  h.lineWidth = 1.5;
  h.lineCap = 'round';
  h.stroke(new Path2D('M10.2 16.6V35.4M23.4 21.9H32.2M23.2 26.9H31.4M22.4 31.9H29.4M10.2 27.4C11.2 21.4 17.2 18.6 24.4 19.6'));
  g.drawImage(c, x, y, size, size);
}
