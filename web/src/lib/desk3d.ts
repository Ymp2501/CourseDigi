// The founder page's desk in real 3D (component: components/Desk3D.tsx; loaded on demand). The camera looks straight
// down at a polished wooden tabletop; 1 world unit = 100 CSS px, so as the page scrolls the camera slides along the
// desk with true perspective. Nothing lies on the desk: long boards with staggered joints, flowing grain, fine pores
// and a satin varnish, in soft morning light (no hard shadows). The scene is still: it is drawn only when the
// layout or the scroll position changes.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

export type DeskHandle = {
  /** The page's layout: viewport size, the desk's height and how far it is scrolled into view (all CSS px). */
  layout(width: number, viewH: number, deskH: number, scrolled: number): void;
  setRunning(on: boolean): void;
  dispose(): void;
};

const PX = 100; // CSS px per world unit

// ---- value noise for the wood ----------------------------------------------------------------------------------------
const hash = (i: number, j: number) => {
  const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453;
  return s - Math.floor(s);
};
function noise(x: number, y: number) {
  const i = Math.floor(x), j = Math.floor(y), fx = x - i, fy = y - j;
  const u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
  const a = hash(i, j), b = hash(i + 1, j), c = hash(i, j + 1), d = hash(i + 1, j + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
const fbm = (x: number, y: number) => noise(x, y) * 0.5 + noise(x * 2.1, y * 2.1) * 0.27 + noise(x * 4.3, y * 4.3) * 0.15 + noise(x * 8.7, y * 8.7) * 0.08;

/** A tile of boarded tabletop; the grain runs along x. Five rows of boards per tile, each row cut into one or two
 * boards by joints that are staggered from row to row, every board with its own tone and figure. Returns colour,
 * roughness and bump canvases. The tile wraps seamlessly (rows and joints are laid out modulo the tile). */
function woodTextures(w = 1024, h = 1024) {
  const mk = () => {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    return c;
  };
  const col = mk(), rough = mk(), bump = mk();
  const cg = col.getContext('2d')!, rg = rough.getContext('2d')!, bg = bump.getContext('2d')!;
  const ci = cg.createImageData(w, h), ri = rg.createImageData(w, h), bi = bg.createImageData(w, h);
  const ROWS = 5, rh = h / ROWS;
  // warm walnut / teak tones
  const tones = [[118, 70, 38], [132, 80, 44], [108, 63, 33], [140, 88, 50], [124, 75, 40], [114, 68, 37], [136, 84, 47]];
  // the joints of each row (x in px), staggered row to row; rows alternate between one and two joints per tile
  const joints = Array.from({ length: ROWS }, (_, r) => {
    const n = 1 + (r % 2);
    const off = hash(r, 3) * w;
    return Array.from({ length: n }, (_, k) => (off + (k * w) / n) % w).sort((p, q) => p - q);
  });
  for (let y = 0; y < h; y++) {
    const r = Math.floor(y / rh), py = y - r * rh, v = py / rh, js = joints[r];
    const ds = Math.min(py, rh - py);
    for (let x = 0; x < w; x++) {
      let board = js.findIndex((j) => x < j);
      if (board < 0) board = 0; // past the last joint: the same board as before the first (the tile wraps)
      const seed = r * 13.7 + board * 5.3;
      const [r0, g0, b0] = tones[(r * 3 + board * 2) % tones.length];
      const u = x / w;
      // grain: thin, irregular latewood lines (each board its own spacing), bent by low-frequency noise
      const freq = 2.6 + hash(seed, 1) * 2.4;
      const warp = fbm(u * 1.6 + seed, v * 0.8 + seed) * 2.4 + fbm(u * 5 + seed, v * 2 + seed) * 0.35;
      const lines = 0.5 + 0.5 * Math.sin((v * freq + warp) * Math.PI * 2);
      const late = Math.pow(lines, 6) * (0.6 + 0.4 * fbm(u * 3 + seed, v * 6));
      const streak = fbm(u * 0.8 + seed, v * 14 + seed); // long colour streaks along the board
      const pores = noise(x * 0.9 + seed * 40, y * 7.5) * noise(x * 0.23, y * 2.1 + seed);
      const figure = fbm(u * 4 + seed, v * 3); // soft light/dark clouding
      let k = 0.96 - late * 0.24 + (streak - 0.5) * 0.24 + (figure - 0.5) * 0.1 - pores * 0.1;
      // joints and row seams: a dark groove with a light bevel beside it
      let dj = Infinity;
      for (const j of js) dj = Math.min(dj, Math.abs(x - j), w - Math.abs(x - j));
      const d = Math.min(dj, ds);
      k *= d < 1.5 ? 0.35 : d < 3 ? 1.12 : 1;
      const o = (y * w + x) * 4;
      ci.data[o] = Math.min(255, r0 * k);
      ci.data[o + 1] = Math.min(255, g0 * k);
      ci.data[o + 2] = Math.min(255, b0 * k * 0.96);
      ci.data[o + 3] = 255;
      const rv = 120 + late * 60 + pores * 50 + (d < 3 ? 70 : 0); // grooves and pores are less glossy
      ri.data[o] = ri.data[o + 1] = ri.data[o + 2] = Math.min(255, rv);
      ri.data[o + 3] = 255;
      const bv = 200 - late * 40 - pores * 60 - (d < 1.5 ? 160 : d < 3 ? 60 : 0);
      bi.data[o] = bi.data[o + 1] = bi.data[o + 2] = Math.max(0, bv);
      bi.data[o + 3] = 255;
    }
  }
  cg.putImageData(ci, 0, 0);
  rg.putImageData(ri, 0, 0);
  bg.putImageData(bi, 0, 0);
  return { col, rough, bump };
}

export function createDesk(host: HTMLElement, _opts: { still: boolean }): DeskHandle {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
  const narrowStart = window.innerWidth < 1024;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, narrowStart ? 1.5 : 1.75));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.95;
  host.appendChild(renderer.domElement);

  const disposables: { dispose(): void }[] = [];
  const keep = <T extends { dispose(): void }>(x: T) => (disposables.push(x), x);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#5a3820');
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  scene.environment = keep(pmrem.fromScene(room, 0.04).texture);
  scene.environmentIntensity = 0.6;
  room.dispose();
  pmrem.dispose();

  const camera = new THREE.PerspectiveCamera(30, 1, 1, 80);
  camera.up.set(0, 0, -1);

  // light: soft warm morning light from the upper left (no shadows: nothing stands on the desk) and a cool sky fill;
  // the vignette over the canvas (CSS) lets the edges fall off
  const sun = new THREE.DirectionalLight('#ffe2bd', 2.1);
  scene.add(sun, sun.target, new THREE.HemisphereLight('#e4ecff', '#4a2e18', 0.65));

  // ---- the desk ----
  const { col, rough, bump } = woodTextures();
  const woodMap = keep(new THREE.CanvasTexture(col));
  const roughMap = keep(new THREE.CanvasTexture(rough));
  const bumpMap = keep(new THREE.CanvasTexture(bump));
  woodMap.colorSpace = THREE.SRGBColorSpace;
  for (const t of [woodMap, roughMap, bumpMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = renderer.capabilities.getMaxAnisotropy();
  }
  const deskMat = keep(new THREE.MeshPhysicalMaterial({
    map: woodMap, roughnessMap: roughMap, roughness: 0.62, bumpMap, bumpScale: 0.35,
    clearcoat: 0.55, clearcoatRoughness: 0.28, sheen: 0.25, sheenColor: new THREE.Color('#e0a46a'), sheenRoughness: 0.6,
  }));
  const desk = new THREE.Mesh(keep(new THREE.PlaneGeometry(1, 1)), deskMat);
  desk.rotation.x = -Math.PI / 2;
  scene.add(desk);
  const TILE = 14; // world units per wood tile (1400 px): five rows of boards, each about 280 px wide

  // ---- layout + camera ----
  let W = 1, VH = 1, DH = 1, SCROLLED = 0;
  function place() {
    // the desk covers everything that can be seen, with the wood tile anchored to the page
    const dw = W / PX + 8, dh = DH / PX + 8;
    desk.scale.set(dw, dh, 1);
    desk.position.set(0, 0, DH / PX / 2);
    for (const t of [woodMap, roughMap, bumpMap]) t.repeat.set(dw / TILE, dh / TILE);
  }
  function aim() {
    // the slice of the desk on screen: the canvas sticks to the viewport while the desk scrolls past it
    const start = Math.min(Math.max(SCROLLED, 0), Math.max(0, DH - VH));
    const cz = (start + VH / 2) / PX;
    const d = VH / PX / 2 / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    camera.position.set(0, d, cz);
    camera.lookAt(0, 0, cz);
    sun.position.set(-9, 22, cz - 13);
    sun.target.position.set(0, 0, cz);
  }
  const render = () => renderer.render(scene, camera);

  return {
    layout(width, viewH, deskH, scrolled) {
      const sized = width !== W || viewH !== VH || deskH !== DH;
      W = width;
      VH = viewH;
      DH = deskH;
      SCROLLED = scrolled;
      if (sized) {
        renderer.setSize(W, VH, false);
        camera.aspect = W / VH;
        camera.updateProjectionMatrix();
        place();
      }
      aim();
      render();
    },
    setRunning() {
      /* nothing animates */
    },
    dispose() {
      disposables.forEach((d) => d.dispose());
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
