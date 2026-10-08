// The founder page's desk in real 3D (component: components/Desk3D.tsx; loaded on demand). The camera looks straight
// down at a wooden desk; 1 world unit = 100 CSS px, so as the page scrolls the camera slides along the desk and the
// objects stay beside the letter, with true perspective (the rim of the cup shifts against its base as you scroll).
// Morning light comes through a window: the window bars cast soft shadows across the desk (an invisible frame that
// only shows up in the shadow map). Chai steam drifts unless reduced motion is on.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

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

/** A tile of planked wood: grain runs along x, four planks per tile, each a slightly different tone. */
function woodTextures(w = 1024, h = 1024) {
  const col = document.createElement('canvas'), rough = document.createElement('canvas');
  col.width = rough.width = w;
  col.height = rough.height = h;
  const cg = col.getContext('2d')!, rg = rough.getContext('2d')!;
  const ci = cg.createImageData(w, h), ri = rg.createImageData(w, h);
  const PLANKS = 4, ph = h / PLANKS;
  const tones = [[150, 92, 48], [162, 102, 56], [140, 84, 42], [156, 98, 52]];
  for (let y = 0; y < h; y++) {
    const p = Math.floor(y / ph), py = y - p * ph, [r0, g0, b0] = tones[p];
    for (let x = 0; x < w; x++) {
      const n = fbm((x / w) * 3 + p * 7.3, (y / h) * 26);
      const ring = 0.5 + 0.5 * Math.sin((y / h) * 160 + n * 9 + p * 2);
      const fine = noise(x * 0.35, y * 2.2);
      const knot = Math.max(0, 1 - Math.hypot((x - ((p * 397) % w)) / 60, (py - ph * 0.5) / 22));
      let k = 0.78 + ring * 0.2 + fine * 0.1 - knot * 0.35;
      const edge = py < 2 || py > ph - 2 ? 0.45 : py < 5 || py > ph - 5 ? 0.85 : 1; // the seam between planks
      k *= edge;
      const o = (y * w + x) * 4;
      ci.data[o] = Math.min(255, r0 * k);
      ci.data[o + 1] = Math.min(255, g0 * k);
      ci.data[o + 2] = Math.min(255, b0 * k * 0.95);
      ci.data[o + 3] = 255;
      const rv = 150 + ring * 60 - fine * 30 + (edge < 1 ? 60 : 0);
      ri.data[o] = ri.data[o + 1] = ri.data[o + 2] = rv;
      ri.data[o + 3] = 255;
    }
  }
  cg.putImageData(ci, 0, 0);
  rg.putImageData(ri, 0, 0);
  return { col, rough };
}

export function createDesk(host: HTMLElement, opts: { still: boolean }): DeskHandle {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
  const narrowStart = window.innerWidth < 1024;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, narrowStart ? 1.5 : 1.75));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false; // nothing that casts a shadow moves: redraw shadows only when the view changes
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.92;
  host.appendChild(renderer.domElement);

  const disposables: { dispose(): void }[] = [];
  const keep = <T extends { dispose(): void }>(x: T) => (disposables.push(x), x);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#6b4426');
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  scene.environment = keep(pmrem.fromScene(room, 0.04).texture);
  scene.environmentIntensity = 0.55;
  room.dispose();
  pmrem.dispose();

  const camera = new THREE.PerspectiveCamera(30, 1, 1, 80);
  camera.up.set(0, 0, -1);

  // light: warm morning sun through a window (left, above the page) + a cool sky fill
  const sun = new THREE.DirectionalLight('#ffdcae', 2.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(narrowStart ? 1024 : 2048, narrowStart ? 1024 : 2048);
  sun.shadow.radius = 4;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.02;
  Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 60 });
  scene.add(sun, sun.target, new THREE.HemisphereLight('#dfe8ff', '#5a3a20', 0.55));

  // the window frame: never drawn, only casts its bars' shadows (a 3 × 2 grid of panes)
  const frameMat = keep(new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }));
  const window3d = new THREE.Group();
  const bar = keep(new THREE.BoxGeometry(1, 1, 1));
  const addBar = (x: number, z: number, sx: number, sz: number) => {
    const m = new THREE.Mesh(bar, frameMat);
    m.scale.set(sx, 0.2, sz);
    m.position.set(x, 0, z);
    m.castShadow = true;
    window3d.add(m);
  };
  for (const x of [-6, -2, 2, 6]) addBar(x, 0, 0.35, 12.4);
  for (const z of [-6, 0, 6]) addBar(0, z, 12.4, 0.35);
  scene.add(window3d);

  // ---- the desk ----
  const { col, rough } = woodTextures();
  const woodMap = keep(new THREE.CanvasTexture(col)), roughMap = keep(new THREE.CanvasTexture(rough));
  woodMap.colorSpace = THREE.SRGBColorSpace;
  for (const t of [woodMap, roughMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = renderer.capabilities.getMaxAnisotropy();
  }
  const deskMat = keep(new THREE.MeshPhysicalMaterial({ map: woodMap, roughnessMap: roughMap, roughness: 0.75, clearcoat: 0.35, clearcoatRoughness: 0.35 }));
  const desk = new THREE.Mesh(keep(new THREE.PlaneGeometry(1, 1)), deskMat);
  desk.rotation.x = -Math.PI / 2;
  desk.receiveShadow = true;
  scene.add(desk);
  const TILE = 12; // world units per wood tile (1200 px)

  // ---- props ----
  const shadowy = (o: THREE.Object3D) => (o.traverse((c) => ((c as THREE.Mesh).isMesh && ((c.castShadow = true), (c.receiveShadow = true)))), o);
  // double-sided: the lathe profiles fold back on themselves (saucer lip, cup rim), so some faces point inwards
  const ceramic = keep(new THREE.MeshPhysicalMaterial({ color: '#f7f3ea', roughness: 0.18, clearcoat: 1, clearcoatRoughness: 0.08, side: THREE.DoubleSide }));

  // chai: saucer, cup (lathe), handle, tea with a highlight, steam
  const chai = new THREE.Group();
  const saucer = new THREE.Mesh(keep(new THREE.LatheGeometry([
    new THREE.Vector2(0, 0.02), new THREE.Vector2(0.55, 0.02), new THREE.Vector2(0.88, 0.09), new THREE.Vector2(0.98, 0.14), new THREE.Vector2(0.96, 0.16),
    new THREE.Vector2(0.86, 0.12), new THREE.Vector2(0.56, 0.07), new THREE.Vector2(0, 0.07),
  ], 64)), ceramic);
  const cup = new THREE.Mesh(keep(new THREE.LatheGeometry([
    new THREE.Vector2(0, 0.08), new THREE.Vector2(0.34, 0.08), new THREE.Vector2(0.4, 0.12), new THREE.Vector2(0.5, 0.4), new THREE.Vector2(0.56, 0.72),
    new THREE.Vector2(0.58, 0.78), new THREE.Vector2(0.54, 0.78), new THREE.Vector2(0.5, 0.7), new THREE.Vector2(0.44, 0.4), new THREE.Vector2(0.36, 0.16), new THREE.Vector2(0, 0.16),
  ], 64)), ceramic);
  const tea = new THREE.Mesh(keep(new THREE.CircleGeometry(0.5, 48)), keep(new THREE.MeshPhysicalMaterial({ color: '#6e3a17', roughness: 0.06, clearcoat: 1, sheen: 0.4, sheenColor: new THREE.Color('#e8b17a') })));
  tea.rotation.x = -Math.PI / 2;
  tea.position.y = 0.62;
  const handle = new THREE.Mesh(keep(new THREE.TorusGeometry(0.17, 0.05, 16, 32, Math.PI * 1.25)), ceramic);
  handle.position.set(0.6, 0.45, 0);
  handle.rotation.set(0, 0, -Math.PI * 0.62);
  chai.add(saucer, cup, tea, handle);
  shadowy(chai);
  tea.castShadow = false;
  // steam: soft sprites rising towards the camera
  const steamTex = (() => {
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    const g = c.getContext('2d')!;
    const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, 'rgba(255,255,255,0.55)');
    gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr;
    g.fillRect(0, 0, 128, 128);
    return keep(new THREE.CanvasTexture(c));
  })();
  const steam = Array.from({ length: 7 }, (_, i) => {
    const s = new THREE.Sprite(keep(new THREE.SpriteMaterial({ map: steamTex, transparent: true, depthWrite: false, opacity: 0 })));
    s.userData.ph = i / 7;
    chai.add(s);
    return s;
  });
  scene.add(chai);

  // plant: terracotta pot, soil, drooping leaves
  const plant = new THREE.Group();
  const pot = new THREE.Mesh(keep(new THREE.LatheGeometry([
    new THREE.Vector2(0, 0), new THREE.Vector2(0.5, 0), new THREE.Vector2(0.62, 0.9), new THREE.Vector2(0.72, 0.92), new THREE.Vector2(0.72, 1.1),
    new THREE.Vector2(0.64, 1.1), new THREE.Vector2(0.6, 0.98),
  ], 48)), keep(new THREE.MeshStandardMaterial({ color: '#c0623a', roughness: 0.92 })));
  const soil = new THREE.Mesh(keep(new THREE.CircleGeometry(0.6, 32)), keep(new THREE.MeshStandardMaterial({ color: '#3d2716', roughness: 1 })));
  soil.rotation.x = -Math.PI / 2;
  soil.position.y = 0.96;
  plant.add(pot, soil);
  const leafShape = new THREE.Shape();
  leafShape.moveTo(0, 0);
  leafShape.bezierCurveTo(0.32, 0.25, 0.3, 0.85, 0, 1.25);
  leafShape.bezierCurveTo(-0.3, 0.85, -0.32, 0.25, 0, 0);
  const leafGeo = keep(new THREE.ShapeGeometry(leafShape, 16));
  { // bend: droop along the length, cup across the width
    const p = leafGeo.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i);
      p.setZ(i, -0.22 * y * y + 0.18 * x * x);
    }
    leafGeo.computeVertexNormals();
  }
  const leafMats = ['#245f2c', '#2f7535', '#3a8a40', '#1f5426'].map((c) => keep(new THREE.MeshStandardMaterial({ color: c, roughness: 0.5, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide })));
  for (let i = 0; i < 22; i++) {
    const g = new THREE.Group();
    const leaf = new THREE.Mesh(leafGeo, leafMats[i % 4]);
    const inner = i >= 14;
    g.rotation.order = 'YXZ';
    g.rotation.y = (i / (inner ? 8 : 14)) * Math.PI * 2 + (inner ? 0.4 : 0) + Math.sin(i * 3.7) * 0.15;
    g.rotation.x = -Math.PI / 2 + (inner ? 0.9 : 0.45);
    leaf.scale.setScalar(inner ? 0.8 : 1 + (i % 3) * 0.12);
    g.position.y = 1.0;
    g.add(leaf);
    plant.add(g);
  }
  shadowy(plant);
  scene.add(plant);

  // fountain pen
  const pen = new THREE.Group();
  const navy = keep(new THREE.MeshPhysicalMaterial({ color: '#1b2f78', metalness: 0.3, roughness: 0.25, clearcoat: 1, clearcoatRoughness: 0.05 }));
  const gold = keep(new THREE.MeshPhysicalMaterial({ color: '#d8b25c', metalness: 1, roughness: 0.22 }));
  const penBody = new THREE.Mesh(keep(new THREE.CylinderGeometry(0.1, 0.1, 2.6, 32)), navy);
  const penCap = new THREE.Mesh(keep(new THREE.CylinderGeometry(0.11, 0.11, 0.06, 32)), gold);
  penCap.position.y = 0.3;
  const penEnd = new THREE.Mesh(keep(new THREE.SphereGeometry(0.1, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2)), navy);
  penEnd.position.y = 1.3;
  const nibSec = new THREE.Mesh(keep(new THREE.CylinderGeometry(0.1, 0.07, 0.35, 32)), keep(new THREE.MeshPhysicalMaterial({ color: '#111', roughness: 0.3, clearcoat: 1 })));
  nibSec.position.y = -1.47;
  const nib = new THREE.Mesh(keep(new THREE.ConeGeometry(0.07, 0.3, 24)), gold);
  nib.rotation.x = Math.PI;
  nib.position.y = -1.8;
  const clip = new THREE.Mesh(keep(new RoundedBoxGeometry(0.06, 0.9, 0.05, 2, 0.02)), gold);
  clip.position.set(0.12, 0.85, 0); // local +x is "up" once the pen lies down
  pen.add(penBody, penCap, penEnd, nibSec, nib, clip);
  pen.rotation.z = Math.PI / 2; // lie down along x
  const penHolder = new THREE.Group();
  pen.position.y = 0.11;
  penHolder.add(pen);
  shadowy(penHolder);
  scene.add(penHolder);

  // the red-and-black striped school pencil (hexagonal), sharpened, with an eraser
  const pencil = new THREE.Group();
  const stripes = (() => {
    const c = document.createElement('canvas');
    c.width = 64;
    c.height = 512;
    const g = c.getContext('2d')!;
    for (let i = 0; i < 16; i++) {
      g.fillStyle = i % 2 ? '#141414' : '#c62828';
      g.fillRect(0, i * 32, 64, 32);
    }
    const t = keep(new THREE.CanvasTexture(c));
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  })();
  const pBody = new THREE.Mesh(keep(new THREE.CylinderGeometry(0.075, 0.075, 2.2, 6)), keep(new THREE.MeshPhysicalMaterial({ map: stripes, roughness: 0.35, clearcoat: 0.8 })));
  const pWood = new THREE.Mesh(keep(new THREE.ConeGeometry(0.075, 0.28, 6)), keep(new THREE.MeshStandardMaterial({ color: '#e9c896', roughness: 0.8 })));
  pWood.rotation.x = Math.PI;
  pWood.position.y = -1.24;
  const pLead = new THREE.Mesh(keep(new THREE.ConeGeometry(0.024, 0.09, 12)), keep(new THREE.MeshStandardMaterial({ color: '#2b2b2b', metalness: 0.5, roughness: 0.4 })));
  pLead.rotation.x = Math.PI;
  pLead.position.y = -1.35;
  const ferrule = new THREE.Mesh(keep(new THREE.CylinderGeometry(0.08, 0.08, 0.14, 24)), keep(new THREE.MeshPhysicalMaterial({ color: '#c9ccd2', metalness: 1, roughness: 0.3 })));
  ferrule.position.y = 1.17;
  const eraser = new THREE.Mesh(keep(new THREE.CylinderGeometry(0.075, 0.075, 0.16, 24)), keep(new THREE.MeshStandardMaterial({ color: '#f08aa0', roughness: 0.9 })));
  eraser.position.y = 1.32;
  pencil.add(pBody, pWood, pLead, ferrule, eraser);
  pencil.rotation.z = Math.PI / 2;
  pencil.position.y = 0.075;
  const pencilHolder = new THREE.Group();
  pencilHolder.add(pencil);
  shadowy(pencilHolder);
  scene.add(pencilHolder);

  // a closed notebook with an elastic band
  const notebook = new THREE.Group();
  const cover = new THREE.Mesh(keep(new RoundedBoxGeometry(2.6, 0.2, 3.6, 3, 0.05)), keep(new THREE.MeshPhysicalMaterial({ color: '#1f5b4a', roughness: 0.6, sheen: 0.6, sheenColor: new THREE.Color('#5fa38d') })));
  cover.position.y = 0.1;
  const pages = new THREE.Mesh(keep(new THREE.BoxGeometry(2.5, 0.14, 3.5)), keep(new THREE.MeshStandardMaterial({ color: '#f4efe2', roughness: 0.9 })));
  pages.position.set(0.04, 0.1, 0);
  const band = new THREE.Mesh(keep(new THREE.BoxGeometry(0.08, 0.215, 3.62)), keep(new THREE.MeshStandardMaterial({ color: '#141414', roughness: 0.7 })));
  band.position.set(0.95, 0.1, 0);
  notebook.add(pages, cover, band);
  shadowy(notebook);
  scene.add(notebook);

  // ---- layout + camera ----
  let W = 1, VH = 1, DH = 1, SCROLLED = 0;
  function place() {
    const wide = W >= 1024;
    const half = W / 2, side = Math.max(0, half - 330);
    const sx = (330 + side / 2) / PX; // the middle of the free space beside the letter
    const at = (o: THREE.Object3D, x: number, yPx: number, rotY = 0, s = 1) => {
      o.position.set(x, o === chai || o === plant || o === notebook ? 0 : o.position.y, yPx / PX);
      o.rotation.y = rotY;
      o.scale.setScalar(s);
      o.visible = true;
    };
    if (wide) {
      const s = Math.min(1.15, Math.max(0.8, side / 380));
      at(chai, -sx, 330, 0.4, s);
      at(plant, sx + 0.3, 250, 0.2, s * 1.05);
      at(penHolder, sx - 0.2, 760, -1.05, s);
      at(pencilHolder, -sx + 0.1, 860, 0.5, s);
      at(notebook, -sx - 0.3, 1450, 0.18, s);
    } else {
      at(chai, -half / PX + 0.55, DH - 190, 0.4, 0.62);
      at(plant, half / PX - 0.45, DH - 170, 0.2, 0.66);
      penHolder.visible = pencilHolder.visible = notebook.visible = false;
    }
    // the desk covers everything that can be seen, with the wood tile anchored to the page
    const dw = W / PX + 8, dh = DH / PX + 8;
    desk.scale.set(dw, dh, 1);
    desk.position.set(0, 0, DH / PX / 2);
    woodMap.repeat.set(dw / TILE, dh / TILE);
    roughMap.repeat.copy(woodMap.repeat);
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
    window3d.position.set(-4.4, 11, cz - 6.6);
    window3d.rotation.set(0.12, 0.3, 0.05);
  }

  let running = false, raf = 0, t0 = performance.now();
  const render = () => renderer.render(scene, camera);
  const tick = (now: number) => {
    const t = (now - t0) / 1000;
    steam.forEach((s) => {
      const k = (t * 0.22 + s.userData.ph) % 1;
      s.position.set(Math.sin(t * 0.7 + s.userData.ph * 9) * 0.18 * k, 0.8 + k * 2.2, Math.cos(t * 0.5 + s.userData.ph * 7) * 0.14 * k);
      s.scale.setScalar(0.35 + k * 0.9);
      (s.material as THREE.SpriteMaterial).opacity = Math.sin(Math.PI * k) * 0.32;
    });
    render();
    raf = requestAnimationFrame(tick);
  };
  if (opts.still) steam.forEach((s) => (s.visible = false));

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
      renderer.shadowMap.needsUpdate = true;
      if (!running) render();
    },
    setRunning(on) {
      if (opts.still || on === running) return;
      running = on;
      if (on) {
        t0 = performance.now() - 2000;
        raf = requestAnimationFrame(tick);
      } else cancelAnimationFrame(raf);
    },
    dispose() {
      cancelAnimationFrame(raf);
      disposables.forEach((d) => d.dispose());
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
