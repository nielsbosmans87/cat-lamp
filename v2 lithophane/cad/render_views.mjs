// Shaded review views of the v2 parts (three.js in headless Chromium via Playwright).
//
// Run (after lithophane_shade.py and calibration_strip.py):
//   THREE_DIR=/path/to/node_modules/three node "v2 lithophane/cad/render_views.mjs"
// Needs: playwright (pre-installed) and three@0.160.0 (`npm install three@0.160.0` in a scratch folder).
// Out: v2 lithophane/cad/renders/iso.png, exploded.png, print_layout.png, strip.png, mesh_closeup.png
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const HERE = path.dirname(fileURLToPath(import.meta.url));
const THREE_DIR = process.env.THREE_DIR;
if (!THREE_DIR) throw new Error('set THREE_DIR to node_modules/three');

const PAGE = `<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;background:#fff}
#lab{position:absolute;inset:0;pointer-events:none;font:15px sans-serif}</style>
<script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>
</head><body><svg id="lab" width="1200" height="1000" xmlns="http://www.w3.org/2000/svg"></svg><script type="module">
import * as THREE from 'three';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
const W = 1200, H = 1000;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(window.devicePixelRatio); renderer.setSize(W, H); renderer.setClearColor(0xffffff, 1); document.body.appendChild(renderer.domElement);
const loader = new STLLoader();
const load = (u) => new Promise((res) => loader.load(u, (g) => { g.computeVertexNormals(); res(g); }));
const mat = (c, o = 1, wire = false) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.55, metalness: 0,
  transparent: o < 1, opacity: o, side: THREE.DoubleSide, wireframe: wire, flatShading: wire });
function lights(scene) {
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 1.6));
  const d = new THREE.DirectionalLight(0xffffff, 2.2); d.position.set(200, -300, 400); scene.add(d);
  const d2 = new THREE.DirectionalLight(0xffffff, 0.8); d2.position.set(-300, 200, 100); scene.add(d2);
}
function cam(pos, target, size) {
  const a = W / H, c = new THREE.OrthographicCamera(-size * a, size * a, size, -size, 1, 5000);
  c.up.set(0, 0, 1); c.position.set(...pos); c.lookAt(...target); c.updateMatrixWorld(); return c;
}
const svg = document.getElementById('lab');
function label(c, p, text, dx = 0, dy = 0, color = '#c0392b') {
  const v = new THREE.Vector3(...p).project(c);
  const x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H;
  svg.insertAdjacentHTML('beforeend', '<line x1="' + x + '" y1="' + y + '" x2="' + (x + dx) + '" y2="' + (y + dy) +
    '" stroke="' + color + '" stroke-width="1"/><text x="' + (x + dx + (dx >= 0 ? 4 : -4)) + '" y="' + (y + dy + 5) +
    '" fill="' + color + '" text-anchor="' + (dx >= 0 ? 'start' : 'end') + '">' + text + '</text>');
}
function dimLine(c, p1, p2, text) {
  const P = [p1, p2].map((p) => { const v = new THREE.Vector3(...p).project(c); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; });
  const m = [(P[0][0] + P[1][0]) / 2, (P[0][1] + P[1][1]) / 2];
  svg.insertAdjacentHTML('beforeend', '<line x1="' + P[0][0] + '" y1="' + P[0][1] + '" x2="' + P[1][0] + '" y2="' + P[1][1] +
    '" stroke="#c0392b" stroke-width="1.5" marker-start="url(#a)" marker-end="url(#a)"/>' +
    '<text x="' + m[0] + '" y="' + (m[1] - 8) + '" fill="#c0392b" text-anchor="middle" style="font-weight:600;paint-order:stroke;stroke:#fff;stroke-width:4px">' + text + '</text>');
}
svg.innerHTML = '<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,2 L10,5 L0,8 z" fill="#c0392b"/></marker></defs>';
function title(t) { svg.insertAdjacentHTML('beforeend', '<text x="20" y="34" fill="#222" style="font-size:20px">' + t + '</text>'); }
window.views = {
  async iso() {
    const scene = new THREE.Scene(); lights(scene);
    const cyl = await load('/out/assembly/cylinder.stl'), spd = await load('/out/assembly/spider.stl'), adp = await load('/out/assembly/adapter.stl');
    { const mc = mat(0xf2efe6, 0.35); mc.depthWrite = false; const m = new THREE.Mesh(cyl, mc); m.renderOrder = 2; scene.add(m); }
    scene.add(new THREE.Mesh(spd, mat(0x6f9fd8))); scene.add(new THREE.Mesh(adp, mat(0xe0a458)));
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 24), mat(0xffe28a, 0.55));
    bulb.scale.set(22.5, 22.5, 35); bulb.position.set(0, 0, 83.0); scene.add(bulb);
    const egg = new THREE.Mesh(new THREE.LatheGeometry([new THREE.Vector2(0.0,-194.0),new THREE.Vector2(30.0,-194.0),new THREE.Vector2(45.0,-189.0),new THREE.Vector2(60.0,-177.0),new THREE.Vector2(67.0,-154.0),new THREE.Vector2(67.0,-129.0),new THREE.Vector2(61.0,-94.0),new THREE.Vector2(50.0,-54.0),new THREE.Vector2(36.0,-19.0),new THREE.Vector2(27.0,1.0),new THREE.Vector2(22.0,11.0),new THREE.Vector2(0.0,11.0)], 96), mat(0x161616)); egg.rotation.x = Math.PI / 2; scene.add(egg);
    const sock = new THREE.Mesh(new THREE.CylinderGeometry(13, 13, 22.0, 48), mat(0x555555)); sock.rotation.x = Math.PI / 2;
    sock.position.set(0, 0, 22.0); scene.add(sock);
    const c = cam([380, -520, 300], [0, 0, 0], 200);
    renderer.render(scene, c);
    dimLine(c, [-70, 0, 160], [70, 0, 160], 'Ø140');
    dimLine(c, [70, 0, 0], [70, 0, 160], '160');
    label(c, [0, -45, 100], 'spider: 8 spokes rising at about 70°', 280, 60);
    label(c, [0, 0, 95], 'LED bulb envelope Ø45 × 70, near mid-height', -250, -170, '#7a6210');
    label(c, [40, -40, -80], 'lamp base (from your photo)', 170, 40, '#444');
    title('Assembly, lamp position (cylinder shown see-through; no picture yet)');
  },
  async exploded() {
    const scene = new THREE.Scene(); lights(scene);
    const cyl = await load('/out/assembly/cylinder.stl'), spd = await load('/out/assembly/spider.stl'), adp = await load('/out/assembly/adapter.stl');
    const m1 = new THREE.Mesh(cyl, mat(0xf2efe6, 0.6)); m1.position.z = 150; scene.add(m1);
    scene.add(new THREE.Mesh(spd, mat(0x6f9fd8)));
    const m3 = new THREE.Mesh(adp, mat(0xe0a458)); m3.position.z = -25; scene.add(m3);
    const c = cam([380, -520, 260], [0, 0, 120], 210);
    renderer.render(scene, c);
    label(c, [70, 0, 280], 'cylinder: lowered straight down', 60, -40);
    label(c, [60, 0, 140], 'spider: fins slide into the lug slots', 110, 40);
    label(c, [20, 0, 8], 'adapter: flat washer Ø40/Ø28 × 2', 90, 60);
    label(c, [0, 0, -40], 'order on the socket: shoulder → adapter → ring → nut', 0, 60, '#222');
    title('Exploded view');
  },
  async print_layout() {
    const scene = new THREE.Scene(); lights(scene);
    const parts = [['v2_cylinder_placeholder', 0xf2efe6, [0, 0]], ['v2_spider', 0x6f9fd8, [175, 0]],
                   ['v2_adapter', 0xe0a458, [175, -110]], ['v2_calibration_strip', 0xf2efe6, [-30, -150]]];
    for (const [n, col, [x, y]] of parts) { const m = new THREE.Mesh(await load('/out/' + n + '.stl'), mat(col)); m.position.set(x, y, 0); scene.add(m); }
    const bed = new THREE.Mesh(new THREE.PlaneGeometry(420, 340), mat(0x30343a)); bed.position.set(90, -50, -0.05); scene.add(bed);
    const c = cam([420, -560, 420], [90, -50, 55], 225);
    renderer.render(scene, c);
    label(c, [0, 70, 160], 'cylinder: upright, upside down (lugs on the bed)', -40, -40);
    label(c, [175, 60, 120], 'spider: upright, ring on the bed, 122 mm', -10, -90);
    label(c, [175, -110, 2], 'adapter: flat', 60, 40);
    label(c, [-30, -150, 35], 'calibration strip: upright', -60, 60);
    title('Print orientation: all four parts print without supports');
  },
  async strip() {
    const scene = new THREE.Scene(); lights(scene);
    const m = new THREE.Mesh(await load('/out/v2_calibration_strip.stl'), mat(0xf2efe6)); scene.add(m);
    const c = cam([-160, 40, 90], [70, 0, 15], 55);
    renderer.render(scene, c);
    label(c, [48.2, -50.4, 30], '0.6 mm', 40, -40);
    label(c, [46.4, 50.4, 30], '3.2 mm', -40, -40);
    title('Calibration strip, seen from the inside: 14 steps, 0.6 → 3.2 mm');
  },
  async mesh_closeup() {
    const scene = new THREE.Scene(); lights(scene);
    const cyl = await load('/out/assembly/cylinder.stl');
    scene.add(new THREE.Mesh(cyl, mat(0xe8e4da)));
    scene.add(new THREE.Mesh(cyl, new THREE.MeshBasicMaterial({ color: 0x333333, wireframe: true })));
    const c = cam([20, -25, 140], [66, 0, 154], 14);
    renderer.render(scene, c);
    title('Close-up of the mesh: a lug at the top rim (inside view)');
  },
};
window.ready = true;
</script></body></html>`;

const types = { '.js': 'text/javascript', '.stl': 'model/stl', '.html': 'text/html' };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  let f;
  if (u === '/') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); return res.end(PAGE); }
  if (u.startsWith('/three/')) f = path.join(THREE_DIR, u.slice(7));
  else if (u.startsWith('/out/')) f = path.join(HERE, 'out', u.slice(5));
  if (!f || !fs.existsSync(f)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
}).listen(0);
const port = server.address().port;
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
fs.mkdirSync(path.join(HERE, 'renders'), { recursive: true });
for (const v of (process.argv[2] ? [process.argv[2]] : ['iso', 'exploded', 'print_layout', 'strip', 'mesh_closeup'])) {
  const page = await browser.newPage({ viewport: { width: 1200, height: 1000 }, deviceScaleFactor: 2 });
  page.on('pageerror', (e) => console.error(v, e.message));
  await page.goto('http://localhost:' + port + '/');
  await page.waitForFunction(() => window.ready);
  await page.evaluate((n) => window.views[n](), v);
  await page.screenshot({ path: path.join(HERE, 'renders', v + '.png') });
  await page.close();
  console.log('wrote', v);
}
await browser.close();
server.close();
