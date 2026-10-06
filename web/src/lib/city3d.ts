// "Living 3D city" for the landing page on laptops (component: components/City3D.tsx). Loaded with a dynamic import, so
// Three.js is only downloaded on big screens. A daytime Indian street in real 3D: the camera drives down the road,
// gates rise out of the ground for each step, course boards pop up along the way and get ticked, a marigold path
// lights up behind them, and the drive ends at an office whose windows light up: "Hired!".
// Everything is a function of the loop time t (the camera is monotonic, so "rise when the camera gets close" is just
// a function of the camera's z), which makes a still frame for reduced motion trivial: render one t.
import * as THREE from 'three';

export type CityTexts = {
  gates: [string, string, string];
  courses: { title: string; by: string; tags: string[] }[];
  hired: string;
  job: string;
  jobMeta: string;
};
export type CityOpts = { still: boolean; onCap: (i: number) => void; onFade: (opacity: number) => void };
export type CityHandle = { setRunning(on: boolean): void; setPointer(x: number, y: number): void; seek(t: number, dt?: number): void; dispose(): void };

export const LOOP = 22; // seconds
const FONT = () => getComputedStyle(document.body).fontFamily || 'system-ui, sans-serif';
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const smooth = (a: number, b: number, v: number) => {
  const x = clamp((v - a) / (b - a));
  return x * x * (3 - 2 * x);
};
const easeOutBack = (x: number) => 1 + 2.4 * Math.pow(x - 1, 3) + 1.4 * Math.pow(x - 1, 2);
// deterministic pseudo-random, so every visitor sees the same city
let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
const pick = <T,>(a: readonly T[]) => a[Math.floor(rnd() * a.length)];

// ---- the camera's drive -------------------------------------------------------------------------------------------
const Z0 = 26, Z1 = -240; // start → stop in front of the office
const DRIVE_T0 = 0.4, DRIVE_T1 = 17;
function camZ(t: number) {
  const x = clamp((t - DRIVE_T0) / (DRIVE_T1 - DRIVE_T0));
  // half steady cruise, half ease-in-out: starts and stops gently without crawling
  const s = 0.45 * x + 0.55 * (1 - Math.cos(Math.PI * x)) / 2;
  return Z0 + (Z1 - Z0) * s;
}

// ---- canvas textures --------------------------------------------------------------------------------------------
function canvasTex(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void, aniso = 8) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const g = c.getContext('2d')!;
  draw(g);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = aniso;
  return tex;
}
function rr(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  g.beginPath();
  g.roundRect(x, y, w, h, r);
}
function fitText(g: CanvasRenderingContext2D, text: string, maxW: number, size: number, weight = 700) {
  let s = size;
  do g.font = `${weight} ${s}px ${FONT()}`;
  while (g.measureText(text).width > maxW && (s -= 2) > 10);
}

const windowTex = canvasTex(64, 64, (g) => {
  g.fillStyle = '#fff';
  g.fillRect(0, 0, 64, 64);
  g.fillStyle = '#8fa6c4';
  g.fillRect(14, 12, 36, 38);
  g.fillStyle = '#c9d6ea';
  g.fillRect(14, 12, 36, 8);
  g.fillStyle = '#e8e2d6';
  g.fillRect(10, 50, 44, 5);
});
windowTex.wrapS = windowTex.wrapT = THREE.RepeatWrapping;

const roadTex = canvasTex(256, 256, (g) => {
  g.fillStyle = '#5d6370';
  g.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 1400; i++) {
    g.fillStyle = `rgba(${rnd() > 0.5 ? '255,255,255' : '0,0,0'},${0.04 + rnd() * 0.05})`;
    g.fillRect(rnd() * 256, rnd() * 256, 2, 2);
  }
  // centre double line + lane dashes (the road is 16 wide → 256 px)
  g.fillStyle = '#f2c14e';
  g.fillRect(124, 0, 3, 256);
  g.fillRect(129, 0, 3, 256);
  g.fillStyle = '#eef1f6';
  g.fillRect(62, 0, 3, 120);
  g.fillRect(191, 0, 3, 120);
});
roadTex.wrapS = roadTex.wrapT = THREE.RepeatWrapping;

const skyTex = canvasTex(4, 256, (g) => {
  const gr = g.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#6fa8ff');
  gr.addColorStop(0.55, '#bcd7ff');
  gr.addColorStop(0.8, '#fde7c8');
  gr.addColorStop(1, '#fde7c8');
  g.fillStyle = gr;
  g.fillRect(0, 0, 4, 256);
});

// ---- the scene ----------------------------------------------------------------------------------------------------
export function createCity(host: HTMLElement, texts: CityTexts, opts: CityOpts): CityHandle {
  seed = 7;
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = skyTex;
  scene.fog = new THREE.Fog('#f3e6d3', 90, 260);
  const camera = new THREE.PerspectiveCamera(52, 16 / 9, 0.5, 600);

  scene.add(new THREE.HemisphereLight('#cfe3ff', '#d9c7a8', 1.6));
  const sun = new THREE.DirectionalLight('#fff1d6', 3.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 220 });
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.02;
  scene.add(sun, sun.target);

  const disposables: { dispose(): void }[] = [];
  const std = (color: THREE.ColorRepresentation, extra: THREE.MeshStandardMaterialParameters = {}) => {
    const m = new THREE.MeshStandardMaterial({ color, roughness: 0.85, ...extra });
    disposables.push(m);
    return m;
  };
  const geo = <G extends THREE.BufferGeometry>(g: G) => (disposables.push(g), g);
  const mesh = (g: THREE.BufferGeometry, m: THREE.Material, shadow = true) => {
    const o = new THREE.Mesh(g, m);
    o.castShadow = shadow;
    o.receiveShadow = true;
    return o;
  };
  const box = geo(new THREE.BoxGeometry(1, 1, 1));
  const cyl = geo(new THREE.CylinderGeometry(1, 1, 1, 16));
  const plane = geo(new THREE.PlaneGeometry(1, 1));

  // ground: the main road runs from behind the camera to a T-junction; the cross-street passes in front of the office
  const ROAD_W = 16, WALK = 4, START = 80;
  const JZ = -270; // where the main road meets the cross-street (its near edge)
  const XZ = JZ - ROAD_W / 2; // the cross-street's centre line
  const officeZ = JZ - ROAD_W - WALK - 2; // the office's front face
  const mainLen = START - JZ;
  const roadMat = std('#ffffff', { map: roadTex, roughness: 0.95 });
  roadTex.repeat.set(1, mainLen / 16);
  const road = mesh(geo(new THREE.PlaneGeometry(ROAD_W, mainLen)), roadMat, false);
  road.rotation.x = -Math.PI / 2;
  road.position.set(0, 0, (START + JZ) / 2);
  const crossTex = roadTex.clone();
  crossTex.repeat.set(1, 400 / 16);
  crossTex.needsUpdate = true;
  disposables.push(crossTex);
  const cross = mesh(geo(new THREE.PlaneGeometry(ROAD_W, 400)), std('#ffffff', { map: crossTex, roughness: 0.95 }), false);
  cross.rotation.set(-Math.PI / 2, 0, Math.PI / 2);
  cross.position.set(0, 0.002, XZ);
  scene.add(road, cross);
  const walkMat = std('#d8cdbb'), kerbMat = std('#f4f0e8');
  const slab = (m: THREE.Material, sx: number, sy: number, sz: number, x: number, z: number) => {
    const o = mesh(box, m, false);
    o.scale.set(sx, sy, sz);
    o.position.set(x, sy / 2, z);
    scene.add(o);
  };
  for (const s of [-1, 1]) {
    // main street pavements + kerbs, the near pavements of the cross-street, and its far pavement
    slab(walkMat, WALK, 0.25, START - JZ, s * (ROAD_W / 2 + WALK / 2), (START + JZ) / 2);
    slab(kerbMat, 0.3, 0.3, START - JZ, s * (ROAD_W / 2 + 0.15), (START + JZ) / 2);
    slab(walkMat, 200, 0.25, WALK, s * (ROAD_W / 2 + 100), JZ + WALK / 2);
  }
  slab(walkMat, 400, 0.25, WALK, 0, JZ - ROAD_W - WALK / 2);
  slab(kerbMat, 400, 0.3, 0.3, 0, JZ - ROAD_W - 0.15);
  const land = mesh(geo(new THREE.PlaneGeometry(600, 700)), std('#e9dcc6'), false);
  land.rotation.x = -Math.PI / 2;
  land.position.set(0, -0.02, -130);
  scene.add(land);

  // buildings along both sides
  const WALLS = ['#f2c48d', '#f7d9a6', '#e9a07a', '#f3b6b0', '#bfe0d6', '#cfe0f5', '#f6efe3', '#e8d1f0', '#ffd98a', '#d9e8b8'];
  const SHOPS = [
    ['MOBILE REPAIR', '#2f6bff'], ['किराना स्टोर', '#0e8a4a'], ['COMPUTER CLASSES', '#7c3aed'], ['चाय', '#c2410c'],
    ['TAILOR', '#be185d'], ['MEDICAL', '#0f766e'], ['PHOTOCOPY', '#1d4ed8'], ['ELECTRICALS', '#b45309'],
    ['मिठाई', '#e11d48'], ['CYBER CAFE', '#0369a1'], ['HARDWARE', '#4d7c0f'], ['BEAUTY PARLOUR', '#db2777'],
  ] as const;
  const signCache = new Map<string, THREE.Texture>();
  const signTex = (label: string, bg: string) => {
    const k = label + bg;
    if (!signCache.has(k)) {
      const tx = canvasTex(512, 96, (g) => {
        g.fillStyle = bg;
        g.fillRect(0, 0, 512, 96);
        g.strokeStyle = 'rgba(255,255,255,0.6)';
        g.lineWidth = 4;
        g.strokeRect(8, 8, 496, 80);
        g.fillStyle = '#fff';
        fitText(g, label, 470, 52, 800);
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        g.fillText(label, 256, 52);
      });
      disposables.push(tx);
      signCache.set(k, tx);
    }
    return signCache.get(k)!;
  };
  const tankMat = std('#2b2f36', { roughness: 0.6 });
  const shutterMat = std('#9aa3ad', { metalness: 0.4, roughness: 0.5 });
  for (const side of [-1, 1]) {
    let z = 34;
    while (z - 8 > JZ + WALK) {
      const w = Math.min(9 + rnd() * 7, z - JZ - WALK), d = 10 + rnd() * 6, h = 7 + Math.floor(rnd() * 5) * 3.2 + (rnd() > 0.85 ? 12 : 0);
      const x = side * (ROAD_W / 2 + WALK + d / 2 + 0.2);
      const zc = z - w / 2;
      const tex = windowTex.clone();
      tex.repeat.set(Math.max(2, Math.round(w / 3)), Math.round(h / 3.2));
      tex.needsUpdate = true;
      disposables.push(tex);
      const b = mesh(box, std(pick(WALLS), { map: tex }));
      b.scale.set(d, h, w);
      b.position.set(x, h / 2, zc);
      scene.add(b);
      // ground-floor shop: shutter, signboard, awning
      const front = side * (ROAD_W / 2 + WALK + 0.2);
      const shutter = mesh(box, shutterMat, false);
      shutter.scale.set(0.1, 2.6, w * 0.7);
      shutter.position.set(front - side * 0.02, 1.3, zc);
      const [label, color] = pick(SHOPS);
      const sign = mesh(plane, new THREE.MeshStandardMaterial({ map: signTex(label, color), roughness: 0.6 }), false);
      disposables.push(sign.material as THREE.Material);
      sign.scale.set(w * 0.82, w * 0.82 * (96 / 512), 1);
      sign.position.set(front - side * 0.08, 3.4, zc);
      sign.rotation.y = -side * Math.PI / 2;
      const awn = mesh(box, std(pick(['#ef4444', '#2563eb', '#16a34a', '#f59e0b', '#14b8a6'])));
      awn.scale.set(1.6, 0.12, w * 0.8);
      awn.position.set(front - side * 0.8, 2.75, zc);
      awn.rotation.z = side * 0.28;
      scene.add(shutter, sign, awn);
      // balconies on some, a water tank on most roofs
      if (rnd() > 0.45)
        for (let fy = 6.4; fy < h - 2; fy += 3.2) {
          const bal = mesh(box, std('#f8f5ef'));
          bal.scale.set(1.1, 0.9, w * 0.45);
          bal.position.set(front - side * 0.55, fy - 0.9, zc + (rnd() - 0.5) * w * 0.3);
          scene.add(bal);
        }
      if (rnd() > 0.3) {
        const tank = mesh(cyl, tankMat);
        tank.scale.set(1, 1.6, 1);
        tank.position.set(x + (rnd() - 0.5) * d * 0.5, h + 0.8, zc + (rnd() - 0.5) * w * 0.4);
        scene.add(tank);
      }
      z -= w + 0.6 + rnd() * 1.4;
    }
  }

  for (const side of [-1, 1])
    for (let x = 19; x < 150; ) {
      const w = 10 + rnd() * 8, h = 10 + Math.floor(rnd() * 5) * 3.2, d = 14;
      const tex = windowTex.clone();
      tex.repeat.set(Math.round(w / 3), Math.round(h / 3.2));
      tex.needsUpdate = true;
      disposables.push(tex);
      const b = mesh(box, std(pick(WALLS), { map: tex }));
      b.scale.set(w, h, d);
      b.position.set(side * (x + w / 2), h / 2, officeZ - d / 2);
      scene.add(b);
      x += w + 0.8;
    }

  // trees and street lamps on the pavement
  const trunkMat = std('#7b5b3a'), leafMats = ['#4caf50', '#5fb85a', '#3d9a4a'].map((c) => std(c, { flatShading: true }));
  const leafGeo = geo(new THREE.IcosahedronGeometry(1, 1));
  const poleMat = std('#5a6270', { metalness: 0.5, roughness: 0.4 });
  for (const side of [-1, 1])
    for (let z = 20 + side * 5; z > JZ + 8; z -= 15 + rnd() * 6) {
      const x = side * (ROAD_W / 2 + 1.4);
      if (rnd() > 0.35) {
        const tr = mesh(cyl, trunkMat);
        tr.scale.set(0.22, 2.6, 0.22);
        tr.position.set(x, 1.3, z);
        const lf = mesh(leafGeo, pick(leafMats));
        lf.scale.setScalar(1.7 + rnd() * 0.7);
        lf.position.set(x, 3.6, z);
        scene.add(tr, lf);
      } else {
        const p = mesh(cyl, poleMat);
        p.scale.set(0.09, 6, 0.09);
        p.position.set(x, 3, z);
        const arm = mesh(box, poleMat);
        arm.scale.set(1.6, 0.1, 0.1);
        arm.position.set(x - side * 0.8, 5.95, z);
        scene.add(p, arm);
      }
    }

  // traffic: auto-rickshaws (green + yellow), buses, cars, scooters
  type Car = { o: THREE.Object3D; lane: number; speed: number; len: number; z0: number; away: boolean };
  const traffic: Car[] = [];
  const wheelGeo = geo(new THREE.CylinderGeometry(0.38, 0.38, 0.25, 14));
  wheelGeo.rotateZ(Math.PI / 2);
  const tyre = std('#22252b', { roughness: 0.7 });
  const glass = std('#9cc3ea', { metalness: 0.3, roughness: 0.15 });
  const wheel = (x: number, z: number, s = 1) => {
    const w = mesh(wheelGeo, tyre);
    w.position.set(x, 0.38 * s, z);
    w.scale.setScalar(s);
    return w;
  };
  const makeAuto = () => {
    const g = new THREE.Group();
    const low = mesh(box, std('#f5c518'));
    low.scale.set(1.5, 0.9, 2.4);
    low.position.y = 0.85;
    const top = mesh(box, std('#1f8f4e'));
    top.scale.set(1.55, 1.0, 2.0);
    top.position.set(0, 1.8, 0.15);
    const roof = mesh(box, std('#0f5132'));
    roof.scale.set(1.6, 0.12, 2.3);
    roof.position.set(0, 2.35, 0.1);
    const ws = mesh(box, glass);
    ws.scale.set(1.3, 0.7, 0.05);
    ws.position.set(0, 1.85, -1.12);
    g.add(low, top, roof, ws, wheel(0, -1.0, 0.75), wheel(-0.65, 0.85, 0.75), wheel(0.65, 0.85, 0.75));
    return { o: g, len: 2.6 };
  };
  const makeBus = () => {
    const g = new THREE.Group();
    const col = pick(['#d64545', '#2f6bff', '#f08c2e']);
    const body = mesh(box, std(col, { roughness: 0.5 }));
    body.scale.set(2.5, 2.6, 10);
    body.position.y = 1.9;
    const win = mesh(box, glass);
    win.scale.set(2.54, 0.9, 8.6);
    win.position.set(0, 2.4, 0.2);
    const stripe = mesh(box, std('#ffffff'));
    stripe.scale.set(2.55, 0.25, 10.02);
    stripe.position.y = 1.55;
    const ws = mesh(box, glass);
    ws.scale.set(2.2, 1.2, 0.05);
    ws.position.set(0, 2.4, -5.0);
    g.add(body, win, stripe, ws, wheel(-1.1, -3.4), wheel(1.1, -3.4), wheel(-1.1, 3.4), wheel(1.1, 3.4));
    return { o: g, len: 10 };
  };
  const makeCar = () => {
    const g = new THREE.Group();
    const body = mesh(box, std(pick(['#ffffff', '#c0c6cf', '#e23d3d', '#2b59c3', '#1f2937']), { metalness: 0.4, roughness: 0.35 }));
    body.scale.set(1.8, 0.8, 4);
    body.position.y = 0.75;
    const cab = mesh(box, glass);
    cab.scale.set(1.6, 0.7, 2.1);
    cab.position.set(0, 1.45, 0.2);
    g.add(body, cab, wheel(-0.85, -1.3, 0.85), wheel(0.85, -1.3, 0.85), wheel(-0.85, 1.3, 0.85), wheel(0.85, 1.3, 0.85));
    return { o: g, len: 4.2 };
  };
  const makeScooter = () => {
    const g = new THREE.Group();
    const body = mesh(box, std(pick(['#e11d48', '#0ea5e9', '#f59e0b'])));
    body.scale.set(0.5, 0.6, 1.6);
    body.position.y = 0.7;
    const rider = mesh(geo(new THREE.CapsuleGeometry(0.28, 0.7, 4, 8)), std(pick(['#2563eb', '#f97316', '#16a34a', '#a855f7'])));
    rider.position.set(0, 1.55, 0.2);
    const helmet = mesh(geo(new THREE.SphereGeometry(0.26, 12, 10)), std('#111827', { roughness: 0.3 }));
    helmet.position.set(0, 2.2, 0.15);
    g.add(body, rider, helmet, wheel(0, -0.65, 0.6), wheel(0, 0.65, 0.6));
    return { o: g, len: 1.8 };
  };
  // Indian traffic keeps left: x < 0 drives away from the camera and turns left into the cross-street at the
  // junction; x > 0 comes out of the cross-street (turning left into the main road) towards the camera.
  // Positions are a pure function of t, so every loop (and a still frame) is identical.
  const ARC = (r: number) => (Math.PI / 2) * r;
  const placeAway = (c: Car, s: number) => {
    const L = c.lane, r = 10 - Math.abs(L), s1 = c.z0 - JZ;
    let x, z, hx, hz;
    if (s < s1) [x, z, hx, hz] = [L, c.z0 - s, 0, -1];
    else if (s < s1 + ARC(r)) {
      const th = (s - s1) / r;
      [x, z, hx, hz] = [L - r + r * Math.cos(th), JZ - r * Math.sin(th), -Math.sin(th), -Math.cos(th)];
    } else [x, z, hx, hz] = [L - r - (s - s1 - ARC(r)), JZ - r, -1, 0];
    c.o.position.set(x, 0, z);
    c.o.rotation.y = Math.atan2(-hx, -hz);
  };
  const SIDE_RUN = 140;
  const placeOncoming = (c: Car, s: number) => {
    const L = c.lane, r = 10 - Math.abs(L);
    let x, z, hx, hz;
    if (s < SIDE_RUN) [x, z, hx, hz] = [L + r + SIDE_RUN - s, JZ - r, -1, 0];
    else if (s < SIDE_RUN + ARC(r)) {
      const th = (s - SIDE_RUN) / r;
      [x, z, hx, hz] = [L + r - r * Math.sin(th), JZ - r * Math.cos(th), -Math.cos(th), Math.sin(th)];
    } else [x, z, hx, hz] = [L, JZ + (s - SIDE_RUN - ARC(r)), 0, 1];
    c.o.position.set(x, 0, z);
    c.o.rotation.y = Math.atan2(-hx, -hz);
  };
  const makers = [makeAuto, makeAuto, makeAuto, makeCar, makeCar, makeScooter, makeScooter, makeBus];
  for (const lane of [-6.5, -3.5])
    for (let z = 40; z > JZ + 10; z -= 18 + rnd() * 24) {
      const { o, len } = pick(makers)();
      scene.add(o);
      traffic.push({ o, lane, speed: 6 + rnd() * 3, len, z0: z, away: true });
    }
  for (const lane of [3.5, 6.5])
    for (let s0 = 0; s0 < SIDE_RUN + 330; s0 += 16 + rnd() * 26) {
      const { o, len } = pick(makers)();
      scene.add(o);
      traffic.push({ o, lane, speed: 7 + rnd() * 4, len, z0: s0, away: false });
    }

  // people on the pavement
  const people: { o: THREE.Object3D; v: number; z0: number }[] = [];
  const bodyGeo = geo(new THREE.CapsuleGeometry(0.26, 0.9, 4, 8)), headGeo = geo(new THREE.SphereGeometry(0.22, 12, 10));
  const KURTA = ['#f97316', '#e11d48', '#2563eb', '#16a34a', '#fbbf24', '#a855f7', '#0ea5e9', '#f472b6'].map((c) => std(c));
  const skin = std('#a46a43');
  for (const side of [-1, 1])
    for (let z = 24; z > JZ + 6; z -= 6 + rnd() * 10) {
      const g = new THREE.Group();
      const b = mesh(bodyGeo, pick(KURTA));
      b.position.y = 0.95;
      const h = mesh(headGeo, skin);
      h.position.y = 1.8;
      g.add(b, h);
      g.position.set(side * (ROAD_W / 2 + 0.9 + rnd() * 2.4), 0.25, z);
      const v = (rnd() > 0.5 ? 1 : -1) * (0.8 + rnd() * 0.6);
      g.rotation.y = v > 0 ? Math.PI : 0;
      scene.add(g);
      people.push({ o: g, v, z0: z });
    }

  // ---- the story pieces -------------------------------------------------------------------------------------------
  const MARIGOLD = '#ffb020';
  const glowMat = std(MARIGOLD, { emissive: MARIGOLD, emissiveIntensity: 0.6, roughness: 0.4 });
  // three gates, one per step
  const GATE_Z = [-44, -108, -238];
  const gates = GATE_Z.map((gz, i) => {
    const g = new THREE.Group();
    for (const s of [-1, 1]) {
      const p = mesh(box, glowMat);
      p.scale.set(0.7, 9, 0.7);
      p.position.set(s * 8.6, 4.5, 0);
      g.add(p);
    }
    const beam = mesh(box, glowMat);
    beam.scale.set(18, 0.6, 0.7);
    beam.position.y = 9;
    const tx = canvasTex(1024, 160, (c) => {
      rr(c, 0, 0, 1024, 160, 40);
      c.fillStyle = '#ffffff';
      c.fill();
      c.fillStyle = MARIGOLD;
      c.beginPath();
      c.arc(86, 80, 52, 0, Math.PI * 2);
      c.fill();
      c.fillStyle = '#1b1300';
      c.font = `800 64px ${FONT()}`;
      c.textAlign = 'center';
      c.textBaseline = 'middle';
      c.fillText(String(i + 1), 86, 84);
      c.fillStyle = '#0b1220';
      c.textAlign = 'left';
      fitText(c, texts.gates[i], 840, 64, 800);
      c.fillText(texts.gates[i], 160, 84);
    });
    disposables.push(tx);
    const board = mesh(plane, std('#ffffff', { map: tx, roughness: 0.5, transparent: true, alphaTest: 0.5 }), false);
    board.scale.set(12, 12 * (160 / 1024), 1);
    board.position.set(0, 10.6, 0.4);
    g.add(beam, board);
    g.position.z = gz;
    scene.add(g);
    return g;
  });

  // course boards beside the road
  const BOARD_Z = [-140, -172, -204];
  const tickTex = canvasTex(128, 128, (c) => {
    c.fillStyle = '#12a150';
    c.beginPath();
    c.arc(64, 64, 60, 0, Math.PI * 2);
    c.fill();
    c.strokeStyle = '#fff';
    c.lineWidth = 14;
    c.lineCap = c.lineJoin = 'round';
    c.beginPath();
    c.moveTo(34, 68);
    c.lineTo(56, 90);
    c.lineTo(96, 42);
    c.stroke();
  });
  disposables.push(tickTex);
  const boards = texts.courses.slice(0, 3).map((course, i) => {
    const side = i % 2 ? 1 : -1;
    const g = new THREE.Group();
    const tx = canvasTex(1024, 512, (c) => {
      c.fillStyle = '#ffffff'; // the board is a box: square corners, no transparent gaps
      c.fillRect(0, 0, 1024, 512);
      rr(c, 0, 0, 1024, 512, 56);
      c.fillStyle = '#ffffff';
      c.fill();
      c.lineWidth = 10;
      c.strokeStyle = '#dbe3f4';
      c.stroke();
      c.fillStyle = MARIGOLD;
      c.beginPath();
      c.arc(110, 120, 62, 0, Math.PI * 2);
      c.fill();
      c.fillStyle = '#1b1300';
      c.font = `800 72px ${FONT()}`;
      c.textAlign = 'center';
      c.textBaseline = 'middle';
      c.fillText(String(i + 1), 110, 126);
      c.textAlign = 'left';
      c.fillStyle = '#0b1220';
      fitText(c, course.title, 760, 76, 800);
      c.fillText(course.title, 200, 110);
      c.fillStyle = '#465170';
      c.font = `600 48px ${FONT()}`;
      c.fillText(course.by, 200, 190);
      let x = 200;
      course.tags.forEach((tag, k) => {
        c.font = `800 44px ${FONT()}`;
        const w = c.measureText(tag).width + 56;
        const [bg, fg] = k === 0 ? (tag.startsWith('₹') ? ['#fff1d6', '#8a4b00'] : ['#d9f7e6', '#0b6b3a']) : ['#eef3ff', '#1e3a8a'];
        rr(c, x, 270, w, 80, 40);
        c.fillStyle = bg;
        c.fill();
        c.fillStyle = fg;
        c.fillText(tag, x + 28, 312);
        x += w + 20;
      });
    });
    disposables.push(tx);
    const post = mesh(cyl, poleMat);
    post.scale.set(0.2, 6, 0.2);
    post.position.y = 3;
    const edge = std('#ffffff');
    const card = new THREE.Mesh(geo(new THREE.BoxGeometry(9, 4.5, 0.25)), [edge, edge, edge, edge, std('#ffffff', { map: tx, roughness: 0.5 }), std('#e5ebf6')]);
    card.castShadow = true;
    card.position.y = 7.6;
    const tick = mesh(plane, new THREE.MeshBasicMaterial({ map: tickTex, transparent: true, toneMapped: false }), false);
    disposables.push(tick.material as THREE.Material);
    tick.position.set(4.1, 9.4, 0.3);
    tick.scale.set(1.6, 1.6, 1);
    tick.scale.setScalar(0.001);
    const rim = mesh(geo(new THREE.BoxGeometry(9.4, 4.9, 0.12)), std('#12a150', { emissive: '#12a150', emissiveIntensity: 0.5 }), false);
    rim.position.set(0, 7.6, -0.08);
    rim.visible = false;
    g.add(post, card, tick, rim);
    g.position.set(side * (ROAD_W / 2 + 1.2), 0, BOARD_Z[i]);
    g.rotation.y = -side * 0.62;
    scene.add(g);
    return { g, tick, rim };
  });

  // marigold path along the centre of the road, drawn as the camera passes
  const pathMat = new THREE.MeshBasicMaterial({ color: MARIGOLD, transparent: true, opacity: 0.95, toneMapped: false });
  disposables.push(pathMat);
  const PATH_FROM = GATE_Z[1] + 6, PATH_TO = JZ + 1;
  const pathMesh = new THREE.Mesh(plane, pathMat);
  pathMesh.rotation.x = -Math.PI / 2;
  pathMesh.position.y = 0.04;
  scene.add(pathMesh);
  const dots: THREE.Mesh[] = [];
  const dotGeo = geo(new THREE.SphereGeometry(0.28, 12, 10));
  for (let z = PATH_FROM; z > PATH_TO; z -= 4) {
    const d = new THREE.Mesh(dotGeo, pathMat);
    d.position.set(0, 0.35, z);
    dots.push(d);
    scene.add(d);
  }

  // the office at the end of the road
  const office = new THREE.Group();
  const glassTex = windowTex.clone();
  glassTex.repeat.set(10, 9);
  glassTex.needsUpdate = true;
  disposables.push(glassTex);
  // only the window panes glow when the lights come on
  const litTex = canvasTex(64, 64, (g) => {
    g.fillStyle = '#000';
    g.fillRect(0, 0, 64, 64);
    g.fillStyle = '#ffd88a';
    g.fillRect(14, 12, 36, 38);
  });
  litTex.wrapS = litTex.wrapT = THREE.RepeatWrapping;
  litTex.repeat.copy(glassTex.repeat);
  disposables.push(litTex);
  const officeMat = std('#9cc2f0', { map: glassTex, emissive: '#ffb84a', emissiveMap: litTex, emissiveIntensity: 0, roughness: 0.2, metalness: 0.35 });
  const tower = mesh(box, officeMat);
  tower.scale.set(34, 30, 14);
  tower.position.y = 15;
  const entrance = mesh(box, std('#f6f2ea'));
  entrance.scale.set(12, 4.6, 3);
  entrance.position.set(0, 2.3, 8);
  const door = mesh(box, glass);
  door.scale.set(5, 3.4, 0.1);
  door.position.set(0, 1.7, 9.55);
  const jobTex = canvasTex(1024, 300, (c) => {
    rr(c, 0, 0, 1024, 300, 48);
    c.fillStyle = '#ffffff';
    c.fill();
    c.fillStyle = '#465170';
    c.font = `700 44px ${FONT()}`;
    c.textBaseline = 'middle';
    c.fillText(texts.jobMeta.toUpperCase(), 60, 72);
    c.fillStyle = '#0b1220';
    fitText(c, texts.job, 900, 100, 800);
    c.fillText(texts.job, 60, 180);
  });
  disposables.push(jobTex);
  const jobBoard = mesh(plane, std('#ffffff', { map: jobTex, roughness: 0.5, transparent: true, alphaTest: 0.5 }), false);
  jobBoard.scale.set(22, 22 * (300 / 1024), 1);
  jobBoard.position.set(0, 8.4, 7.12);
  const crown = mesh(box, glowMat);
  crown.scale.set(34.4, 1.2, 14.4);
  crown.position.y = 30.6;
  office.add(tower, entrance, door, jobBoard, crown);
  office.position.z = officeZ - 7;
  scene.add(office);

  // "Hired!" badge + confetti
  const hiredTex = canvasTex(640, 200, (c) => {
    const gr = c.createLinearGradient(0, 0, 640, 200);
    gr.addColorStop(0, '#ffd27a');
    gr.addColorStop(0.5, MARIGOLD);
    gr.addColorStop(1, '#f59e0b');
    rr(c, 10, 10, 620, 180, 90);
    c.fillStyle = gr;
    c.fill();
    c.fillStyle = '#1b1300';
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    fitText(c, `✓ ${texts.hired}`, 540, 96, 900);
    c.fillText(`✓ ${texts.hired}`, 320, 106);
  });
  disposables.push(hiredTex);
  const hired = new THREE.Sprite(new THREE.SpriteMaterial({ map: hiredTex, toneMapped: false, depthTest: false }));
  disposables.push(hired.material);
  hired.renderOrder = 10;
  hired.position.set(0, 14.6, officeZ + 2);
  scene.add(hired);
  const CONF = 160;
  const confGeo = geo(new THREE.PlaneGeometry(0.28, 0.42));
  const confMat = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, toneMapped: false });
  disposables.push(confMat);
  const confetti = new THREE.InstancedMesh(confGeo, confMat, CONF);
  const confData = Array.from({ length: CONF }, (_, i) => {
    const a = rnd() * Math.PI * 2, up = 9 + rnd() * 9, out = 3 + rnd() * 8;
    return { vx: Math.cos(a) * out, vy: up, vz: Math.sin(a) * out * 0.6 + 2, spin: (rnd() - 0.5) * 14, delay: (i % 8) * 0.04 };
  });
  const CC = ['#ffb020', '#2f6bff', '#22d3ee', '#ef6f8b', '#16a34a', '#a855f7'].map((c) => new THREE.Color(c));
  for (let i = 0; i < CONF; i++) confetti.setColorAt(i, CC[i % CC.length]);
  confetti.frustumCulled = false;
  scene.add(confetti);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), v3 = new THREE.Vector3(), one = new THREE.Vector3(1, 1, 1);

  // ---- per-frame update -------------------------------------------------------------------------------------------
  const pointer = { x: 0, y: 0, sx: 0, sy: 0 };
  let lastCap = -1;
  const look = new THREE.Vector3();
  function update(t: number, dt: number) {
    const cz = camZ(t);
    // camera: drive, gentle sway, mouse parallax; at the end look up at the office
    pointer.sx += (pointer.x - pointer.sx) * Math.min(1, dt * 3);
    pointer.sy += (pointer.y - pointer.sy) * Math.min(1, dt * 3);
    const end = smooth(14.5, 17.5, t);
    camera.position.set(Math.sin(t * 0.5) * 0.6 + pointer.sx * 3, 8.6 - end * 2 + pointer.sy * -1.5 + Math.sin(t * 1.7) * 0.06, cz);
    look.set(pointer.sx * 6, 4.6 + end * 5.4 - pointer.sy * 2, cz - 40);
    camera.lookAt(look);
    sun.position.set(camera.position.x + 40, 70, cz + 25);
    sun.target.position.set(0, 0, cz - 40);

    // traffic follows its path; people stroll (wrapping within the pavement)
    for (const c of traffic) {
      if (c.away) placeAway(c, c.speed * t);
      else placeOncoming(c, c.z0 + c.speed * t);
      c.o.visible = c.o.position.z < cz + 12 && Math.abs(c.o.position.x) < 160;
    }
    const PW = 30 - (JZ + 6);
    for (const p of people) {
      p.o.position.z = JZ + 6 + ((((p.z0 + p.v * t - (JZ + 6)) % PW) + PW) % PW);
      p.o.position.y = 0.25 + Math.abs(Math.sin(t * 6 + p.o.position.x)) * 0.06;
    }

    // gates rise out of the ground as the camera approaches
    gates.forEach((g, i) => {
      const k = smooth(GATE_Z[i] + 78, GATE_Z[i] + 58, cz);
      g.position.y = -11 * (1 - easeOutBack(k));
      g.visible = k > 0.001;
    });
    // course boards pop up, then get ticked as the camera passes
    boards.forEach((b, i) => {
      const k = smooth(BOARD_Z[i] + 70, BOARD_Z[i] + 52, cz);
      b.g.scale.setScalar(Math.max(0.001, easeOutBack(k)));
      b.g.visible = k > 0.001;
      const tk = smooth(BOARD_Z[i] + 30, BOARD_Z[i] + 24, cz);
      b.tick.scale.setScalar(Math.max(0.001, easeOutBack(tk) * 1.7));
      b.rim.visible = tk > 0.5;
    });
    // the path grows just ahead of the camera
    const head = Math.max(PATH_TO, Math.min(PATH_FROM, cz - 46));
    const len = Math.max(0.01, PATH_FROM - head);
    pathMesh.scale.set(0.5, len, 1);
    pathMesh.position.z = PATH_FROM - len / 2;
    pathMesh.visible = cz < PATH_FROM + 46;
    const pulse = t * 14;
    for (const d of dots) {
      d.visible = d.position.z > head && pathMesh.visible;
      d.scale.setScalar(0.7 + 0.5 * Math.max(0, Math.sin((d.position.z + pulse) * 0.4)));
    }
    // office windows light up, then "Hired!" and confetti
    officeMat.emissiveIntensity = smooth(16.6, 18.2, t) * 2.2;
    const hk = smooth(18.2, 18.8, t);
    hired.visible = hk > 0.001;
    const hs = easeOutBack(hk);
    hired.scale.set(14 * hs, 14 * (200 / 640) * hs, 1);
    const ct = t - 18.3;
    confetti.visible = ct > 0;
    if (ct > 0)
      confData.forEach((c, i) => {
        const s = Math.max(0, ct - c.delay);
        v3.set(c.vx * s, 13 + c.vy * s - 9 * s * s, officeZ + 3 + c.vz * s);
        e.set(c.spin * s, c.spin * s * 0.7, 0);
        q.setFromEuler(e);
        m4.compose(v3, q, one);
        confetti.setMatrixAt(i, m4);
      });
    confetti.instanceMatrix.needsUpdate = true;

    const cap = cz > GATE_Z[1] + 20 ? 0 : cz > GATE_Z[2] + 20 ? 1 : 2;
    if (cap !== lastCap) opts.onCap((lastCap = cap));
    opts.onFade(t < 0.5 ? smooth(0, 0.5, t) : 1 - smooth(LOOP - 0.7, LOOP, t));
  }

  // ---- size, loop -------------------------------------------------------------------------------------------------
  const resize = () => {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  const ro = new ResizeObserver(() => {
    resize();
    if (!running) renderer.render(scene, camera);
  });
  ro.observe(host);
  resize();

  let t = opts.still ? 19.6 : 0, running = false, raf = 0, last = 0;
  const frame = (now: number) => {
    const dt = Math.min(0.05, last ? (now - last) / 1000 : 0);
    last = now;
    t += dt;
    if (t >= LOOP) t = 0;
    update(t, dt);
    renderer.render(scene, camera);
    raf = requestAnimationFrame(frame);
  };
  update(t, opts.still ? 2 : 0);
  if (opts.still) opts.onFade(1);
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
    seek(to, dt = 1 / 30) {
      // frame-exact rendering (used to record previews); keeps traffic moving at real speed per frame
      t = to;
      update(t, dt);
      renderer.render(scene, camera);
    },
    setPointer(x, y) {
      pointer.x = x;
      pointer.y = y;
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
