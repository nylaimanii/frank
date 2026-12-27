// Frank's kitchen. Same axes as the physics: x along the counter, y toward the back wall, z up.
// load(run) then seek(frame, seconds): every loose thing follows the run file's `props`, and cooks, melts, gets cut and sauced from `food`.
// Sizes match ITEMS, CUTS and HINGES in frank/cooking.py and the shapes in frank/objects.py. Change one, change the other.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mesh } from './frank.js';

const S = (color, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: .7, ...o });
const C = {
  oak: S('#d2a878', { roughness: .6 }), oakDark: S('#b98a5a', { roughness: .65 }),
  stone: S('#f4ede2', { roughness: .35, clearcoat: .4 }), butter: S('#f6d98a', { roughness: .35, clearcoat: .8 }),
  brass: S('#c9984a', { metalness: .85, roughness: .3 }), steel: S('#c9c6c0', { metalness: .9, roughness: .3 }), dark: S('#2c2723', { roughness: .4, clearcoat: .5 }),
  glass: S('#e9f5ef', { roughness: .05, transparent: true, opacity: .25, clearcoat: 1 }),
};
const box = (w, d, h, mat, x, y, z, p, r = .02) => mesh(new RoundedBoxGeometry(w, d, h, 4, Math.min(r, w / 2.01, d / 2.01, h / 2.01)), mat, x, y, z, p);
const cyl = (r0, r1, h, mat, x, y, z, p, seg = 40) => { const m = mesh(new THREE.CylinderGeometry(r1, r0, h, seg), mat, x, y, z, p); m.rotation.x = Math.PI / 2; return m; };
const orb = (r, mat, x, y, z, p, sx = 1, sy = 1, sz = 1) => { const m = mesh(new THREE.SphereGeometry(r, 28, 20), mat, x, y, z, p); m.scale.set(sx, sy, sz); return m; };
const group = (x, y, z, p) => { const g = new THREE.Group(); g.position.set(x, y, z); p.add(g); return g; };
const rnd = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
export const TOP = .36;     // height of the worktop

function floorTexture() {
  const c = document.createElement('canvas'); c.width = 1408; c.height = 640; const g = c.getContext('2d');
  for (let i = 0; i < 11; i++) for (let j = 0; j < 5; j++) {
    g.fillStyle = (i + j) % 2 ? '#f3eadb' : '#b9c4a2'; g.fillRect(i * 128, j * 128, 128, 128);
    g.globalAlpha = .05; g.fillStyle = rnd() > .5 ? '#fff' : '#6b5a3c'; g.fillRect(i * 128, j * 128, 128, 128); g.globalAlpha = 1;
    g.strokeStyle = 'rgba(120,100,70,.22)'; g.lineWidth = 2; g.strokeRect(i * 128, j * 128, 128, 128);
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

// cook values go 0 (raw) to 1 (perfect) to 2 (burnt)
const ramp = (stops, v) => { v = Math.max(0, Math.min(2, v)); const i = Math.min(stops.length - 2, Math.floor(v)); return new THREE.Color(stops[i]).lerp(new THREE.Color(stops[i + 1]), Math.min(1, v - i)); };
const MEAT = ['#dd7f72', '#84472f', '#2a1c17'], BREAD = ['#fbeccb', '#d99c50', '#33241b'];

// ---- what things look like inside once they're cut
const inside = draw => { const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'); g.translate(128, 128); draw(g); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; };
const dot = (g, x, y, r, c, sx = 1, a = 0) => { g.save(); g.translate(x, y); g.rotate(a); g.scale(sx, 1); g.fillStyle = c; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); g.restore(); };
let F;                   // food materials, made once
const foods = () => F ??= {
  tomato: S('#d9402b', { roughness: .15, clearcoat: 1 }), stem: S('#5c8a3a'),
  tomatoIn: S('#fff', { roughness: .25, clearcoat: .7, map: inside(g => { dot(g, 0, 0, 182, '#d9402b'); dot(g, 0, 0, 112, '#ea6a50'); for (let k = 0; k < 6; k++) { const a = k * 1.0472; dot(g, 66 * Math.cos(a), 66 * Math.sin(a), 27, '#c93a24', 1.25, a); for (const d of [-.17, .17]) dot(g, 70 * Math.cos(a + d), 70 * Math.sin(a + d), 7, '#f6d9a0', 1.5, a); } dot(g, 0, 0, 24, '#f0937a'); }) }),
  leaf: S('#86bf4c', { roughness: .5 }), leafOut: S('#6fae3c', { roughness: .5, side: THREE.DoubleSide }),
  leafIn: S('#fff', { roughness: .55, map: inside(g => { dot(g, 0, 0, 182, '#8fc653'); for (let r = 112; r > 12; r -= 15) { g.strokeStyle = r % 2 ? '#dcecaa' : '#b9db7c'; g.lineWidth = 7; g.beginPath(); for (let i = 0; i <= 90; i++) { const a = i / 90 * 6.2832, q = r + 5 * Math.sin(a * 7 + r) + 3 * Math.sin(a * 12 - r); g.lineTo(q * Math.cos(a), q * Math.sin(a)); } g.stroke(); } dot(g, 0, 0, 14, '#f1f3cf'); }) }),
  pickle: S('#6f8a2c', { roughness: .35, clearcoat: .6 }),
  pickleIn: S('#fff', { roughness: .3, clearcoat: .7, map: inside(g => { dot(g, 0, 0, 182, '#7d9434'); dot(g, 0, 0, 112, '#c3cf72'); dot(g, 0, 0, 70, '#d6dc92'); for (let k = 0; k < 9; k++) dot(g, 48 * Math.cos(k * .698), 48 * Math.sin(k * .698), 8, '#f1efc4', 1.7, k * .698); }) }),
  crust: S('#d99a4e', { roughness: .45, clearcoat: .35 }), seed: S('#fbeecb'),
  ketchup: S('#c8281c', { roughness: .15, clearcoat: 1 }), mustard: S('#efb810', { roughness: .15, clearcoat: 1 }),
};
// spin an outline around z. corners get rounded, toys don't have sharp edges
const soft = (p, n = 2) => { for (; n--;) { const o = [p[0]]; for (let i = 0; i < p.length - 1; i++) { const [a, b] = [p[i], p[i + 1]], m = f => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]; o.push(m(.25), m(.75)); } o.push(p.at(-1)); p = o; } return p; };
const lathe = (pts, mat, p, seg = 64, bend) => { if (pts.length < 11) pts = soft(pts); const geo = new THREE.LatheGeometry(pts.map(q => new THREE.Vector2(Math.max(0, q[0]), q[1])), seg); geo.rotateX(Math.PI / 2); if (bend) { const a = geo.attributes.position; for (let i = 0; i < a.count; i++) { const k = bend(Math.atan2(a.getY(i), a.getX(i)), a.getZ(i)); a.setX(i, a.getX(i) * k); a.setY(i, a.getY(i) * k); } geo.computeVertexNormals(); const N = geo.attributes.normal, w = pts.length, v = new THREE.Vector3(), u = new THREE.Vector3(); for (let j = 0; j < w; j++) { const e = seg * w + j; v.fromBufferAttribute(N, j).add(u.fromBufferAttribute(N, e)).normalize(); N.setXYZ(j, v.x, v.y, v.z); N.setXYZ(e, v.x, v.y, v.z); } } return mesh(geo, mat, 0, 0, 0, p); };
// one piece of a round food, from a to b along its own z, around its own middle
function piece(R, a, b, skin, flesh, p, bend) {
  const mid = (a + b) / 2, pts = []; for (let i = 0; i <= 10; i++) { const z = a + (b - a) * i / 10; pts.push([R(z), z - mid]); }
  const g = group(0, 0, mid, p); lathe(pts, skin, g, 60, bend);
  for (const [z, s] of [[a, -1], [b, 1]]) { const r = R(z); if (r < .004) continue; const geo = new THREE.CircleGeometry(r * .995, 60), v = geo.attributes.position; if (s < 0) geo.rotateY(Math.PI); if (bend) for (let i = 1; i < v.count; i++) { const k = bend(Math.atan2(v.getY(i), v.getX(i)), z - mid); v.setX(i, v.getX(i) * k); v.setY(i, v.getY(i) * k); } mesh(geo, flesh, 0, 0, z - mid, g); }
  return g;
}
const ball = r => z => Math.sqrt(Math.max(0, r * r - z * z));
function makeTomato() {
  const f = foods(), g = new THREE.Group(), c = [-.045, -.021, -.007, .007, .021, .045];
  const parts = c.slice(1).map((b, i) => piece(ball(.045), c[i], b, f.tomato, f.tomatoIn, g));
  for (let i = 0; i < 5; i++) { const s = orb(.014, f.stem, .011 * Math.cos(i * 1.257), .011 * Math.sin(i * 1.257), .0115, parts[4], 1, .35, .22); s.rotation.z = i * 1.257; } cyl(.003, .002, .012, f.stem, 0, 0, .017, parts[4], 10);
  return { group: g, parts };
}
function makeLettuce() {
  const f = foods(), g = new THREE.Group(), c = [-.065, -.02, 0, .02, .065], bend = (t, z) => 1 + .035 * Math.sin(t * 9 + z * 60) + .02 * Math.sin(t * 17);
  const parts = c.slice(1).map((b, i) => piece(ball(.063), Math.max(-.0629, c[i]), Math.min(.0629, b), f.leaf, f.leafIn, g, bend));
  // loose outer leaves, only on the two ends
  for (const [k, s] of [[0, -1], [3, 1]]) for (let j = 0; j < 5; j++) {
    const geo = new THREE.SphereGeometry(.0655 + .0012 * (j % 3), 26, 14, j * 1.2566, 1.75, 0, 1.2), a = geo.attributes.position; geo.rotateX(Math.PI / 2);
    for (let i = 0; i < a.count; i++) { const u = (i % 27) / 26, v = Math.floor(i / 27) / 14, edge = Math.max(Math.pow(Math.abs(u * 2 - 1), 4), v ** 4), q = 1 + edge * (.055 + .035 * Math.sin(u * 26 + v * 19 + j)); a.setXYZ(i, a.getX(i) * q, a.getY(i) * q, a.getZ(i) * q); }
    geo.computeVertexNormals(); const m = mesh(geo, f.leafOut, 0, 0, -parts[k].position.z, parts[k]); if (s < 0) m.rotation.x = Math.PI;
  }
  return { group: g, parts };
}
function makePickle() {
  const f = foods(), g = new THREE.Group(), R = z => { const e = Math.max(0, Math.abs(z) - .036); return .017 * Math.sqrt(Math.max(0, 1 - (e / .017) ** 2)); }, c = [-.053, -.026, -.013, 0, .013, .026, .053];
  return { group: g, parts: c.slice(1).map((b, i) => piece(R, c[i], b, f.pickle, f.pickleIn, g, (t, z) => 1 + .03 * Math.sin(t * 6) + .025 * Math.sin(t * 3 + z * 500))) };
}
function makePatty() {
  const g = new THREE.Group(), m = [0, 1, 2].map(() => S(MEAT[0], { roughness: .8, clearcoat: .15 })), lump = (t, z) => 1 + .014 * Math.sin(t * 5 + 1) + .012 * Math.sin(t * 13 + z * 260) + .008 * Math.sin(t * 29 - z * 420);
  lathe([[.054, -.014], [.06, -.010], [.0625, 0], [.06, .010], [.054, .014]], m[2], g, 64, lump);
  for (const s of [-1, 1]) { const geo = new THREE.RingGeometry(.0001, .0545, 72, 22), a = geo.attributes.position; for (let i = 0; i < a.count; i++) { const x = a.getX(i), y = a.getY(i), t = Math.atan2(y, x), k = lump(t, 0); a.setXYZ(i, x * k, y * k, Math.hypot(x, y) > .05 ? 0 : .0011 * Math.sin(x * 260) * Math.sin(y * 230 + 1) + .0007 * Math.sin(x * 610 + 2) * Math.sin(y * 540)); } geo.computeVertexNormals(); const q = mesh(geo, m[s < 0 ? 0 : 1], 0, 0, s * .014, g); if (s < 0) q.rotation.x = Math.PI; }
  // salt and pepper. 1 is a nice sprinkle, 2 is a snowstorm
  const N = 170, grain = [S('#fffdf6', { roughness: .4 }), S('#2b2420', { roughness: .8 })], specks = [0, 1].map(side => [0, 1].map(k => {
    const im = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), grain[k], N), M = new THREE.Matrix4(), q = new THREE.Quaternion(); im.castShadow = false; im.receiveShadow = true; im.count = 0; g.add(im); im.frustumCulled = false;
    for (let i = 0; i < N; i++) { const a = rnd() * 6.283, r = Math.sqrt(rnd()) * .052, s = .0021 + rnd() * .0014; q.setFromEuler(new THREE.Euler(rnd() * 3, rnd() * 3, rnd() * 3)); M.compose(new THREE.Vector3(r * Math.cos(a), r * Math.sin(a), (side ? 1 : -1) * (.0152 + (i > 60 ? rnd() * .002 : 0))), q, new THREE.Vector3(s, s, s)); im.setMatrixAt(i, M); }
    return im;
  }));
  return { group: g, cook(a, b) { m[0].color.copy(ramp(MEAT, a)); m[1].color.copy(ramp(MEAT, b)); m[2].color.copy(ramp(MEAT, (a + b) / 2)); },
    season(s) { specks.forEach((side, i) => side.forEach((im, k) => { const v = s?.[i]?.[k] ?? 0; im.count = Math.round(v <= 1 ? v * 34 : 34 + (Math.min(2, v) - 1) * (N - 34)); })); } };
}
function makeCheese() {
  const g = new THREE.Group(), geo = new THREE.BoxGeometry(.11, .11, .011, 28, 28, 2), a = geo.attributes.position, home = a.array.slice(); let was = -1;
  mesh(geo, S('#f7b52c', { roughness: .4, clearcoat: .5 }), 0, 0, 0, g);
  const melt = v => { v = Math.max(0, Math.min(1, v)); if (Math.abs(v - was) < .002) return; was = v;
    for (let i = 0; i < a.count; i++) { let x = home[i * 3], y = home[i * 3 + 1], z = home[i * 3 + 2];
      const edge = Math.max(Math.abs(x), Math.abs(y)) > .0549, mid = Math.abs(z) < .001; if (edge && !mid) { x *= .97; y *= .97; }
      // soft corners, a bit wider, and whatever hangs over the patty runs down its side
      const t = Math.atan2(y, x), r0 = Math.hypot(x, y), corner = Math.max(0, r0 - .056) / .022, r = r0 * (1 + v * (.10 + .035 * Math.sin(t * 5 + 1))) - v * .013 * corner, over = Math.max(0, r - .058), hang = over * v, rr = r - hang * .72;
      const k = r0 > 1e-6 ? rr / r0 : 1; a.setXYZ(i, x * k, y * k, z * (1 - .35 * v) - .002 * v - hang * 1.15); }
    a.needsUpdate = true; geo.computeVertexNormals(); };
  melt(0); return { group: g, melt };
}
function makeBun(top) {
  const f = foods(), g = new THREE.Group(), cut = S(BREAD[0], { roughness: .85 });
  if (top) {
    const pts = []; for (let i = 0; i <= 16; i++) { const a = i / 16 * Math.PI / 2; pts.push([.064 * Math.cos(a) ** .8, -.017 + .040 * Math.sin(a)]); } lathe([[.0615, -.0225], [.0635, -.020], ...pts], f.crust, g);
    for (let k = 0; k < 34; k++) { const t = k * 2.4, a = .35 + 1.15 * Math.sqrt((k + .5) / 34), c = Math.PI / 2 - a * .82, r = .064 * Math.cos(c) ** .8, z = -.017 + .040 * Math.sin(c), s = orb(.0028, f.seed, r * Math.cos(t), r * Math.sin(t), z, g, 1.6, .8, .6); s.lookAt(r * Math.cos(t) * 2, r * Math.sin(t) * 2, z + .05); }
  } else lathe([[0, -.012], [.055, -.012], [.0625, -.007], [.064, 0], [.063, .0085], [.0615, .0115]], f.crust, g);
  const c = mesh(new THREE.CircleGeometry(.0618, 56), cut, 0, 0, top ? -.0226 : .0117, g); if (top) c.rotation.x = Math.PI;
  return { group: g, toast: v => cut.color.copy(ramp(BREAD, v)) };
}
// a line of sauce, drawn blob by blob in the order it came out. at: [frame, x, y, z]
function makeLine(mat, p, r = .0056, max = 9000, flat = .62) {
  const im = new THREE.InstancedMesh(new THREE.SphereGeometry(r, 12, 8), mat, max); im.count = 0; im.frustumCulled = false; im.castShadow = im.receiveShadow = true; p.add(im); let when = [];
  return { fill(at) { when = []; const M = new THREE.Matrix4(); let last; const put = (f, x, y, z) => { if (when.length < max) { M.makeScale(1, 1, flat).setPosition(x, y, z); im.setMatrixAt(when.length, M); when.push(f); } };
      for (const q of at) { const d = last ? Math.hypot(q[1] - last[1], q[2] - last[2]) : 9; if (last && q[0] - last[0] < 4 && d < .05) { const n = Math.ceil(d / .0014); for (let j = 1; j < n; j++) put(q[0], ...[1, 2, 3].map(e => last[e] + (q[e] - last[e]) * j / n)); } if (d > .0015) put(...q); last = q; }
      im.instanceMatrix.needsUpdate = true; im.count = 0; },
    upTo(f) { let a = 0, b = when.length; while (a < b) { const m = (a + b) >> 1; when[m] <= f ? a = m + 1 : b = m; } im.count = a; }, share(v) { im.count = Math.round(when.length * Math.max(0, Math.min(1, v))); } };
}
const squiggle = (z, ph) => Array.from({ length: 121 }, (_, i) => { const u = i / 60 - 1; return [i, u * .046, Math.sin(u * 13 + ph) * .034 * Math.sqrt(1 - u * u * .8), z]; });

// a whole burger in one go, for when a run only says what's in it
export function makeBurger() {
  const g = new THREE.Group(), L = {}, add = (n, z, o) => { L[n] = group(0, 0, z, g); if (o) L[n].add(o); return L[n]; };
  const bottom = makeBun(false), top = makeBun(true), patty = makePatty(), cheese = makeCheese(), f = foods();
  add('bottom', .012, bottom.group); makeLine(f.ketchup, add('ketchup', .026)).fill(squiggle(0, 0)); add('patty', .040, patty.group); add('cheese', .0595, cheese.group);
  add('tomato', .073, makeTomato().parts[2]).children[0].position.z = 0;
  const pk = add('pickles', .0865); makePickle().parts.slice(1, 5).forEach((p, k) => { pk.add(p); p.position.set(.025 * Math.cos(k * 1.571), .025 * Math.sin(k * 1.571), 0); });
  add('lettuce', .103, makeLettuce().parts[1]).children[0].position.z = 0; makeLine(f.mustard, add('mustard', .1145)).fill(squiggle(0, 1.4)); add('top', .1375, top.group);
  for (const n of ['ketchup', 'mustard']) L[n].children[0].count = 1e9, L[n].children[0].count = Math.min(L[n].children[0].count, L[n].children[0].instanceMatrix.count);
  return { group: g, layers: L, set({ patty: pt = 1, toast = 1, melt = 1, season, show } = {}) {
    patty.cook(pt, pt); patty.season(season); bottom.toast(toast); top.toast(toast); cheese.melt(melt); if (show) for (const n in L) L[n].visible = show.includes(n); } };
}

const m4 = new THREE.Matrix4(), SIDE = [.7071, 0, .7071, 0], UPR = [1, 0, 0, 0];
// where loose things are when nobody is moving them: [x, y, z, quat]
const HOME = {
  bottom: [1.6, .76, TOP + .026], top: [1.6, .76, TOP + .061], jar: [-.35, .92, TOP], pickle: [-.35, .89, TOP + .067], pickle_b: [-.376, .935, TOP + .067], pickle_c: [-.324, .935, TOP + .067],
  ketchup: [1.22, .70, TOP + .08], mustard: [1.38, .70, TOP + .08], salt: [-.06, .72, TOP + .038], pepper: [.03, .72, TOP + .038], jar_lid: [-.35, .92, TOP + .174],
  tomato: [-1.13, .75, TOP + .082], lettuce: [-1.30, .75, TOP + .101], patty: [.35, .78, TOP + .034], cheese: null,
};
const FRIDGE = { tomato: [-2.05, .90, .12, SIDE], lettuce: [-2.29, .90, .14, SIDE], patty: [-2.29, .88, .284], cheese: [-2.06, .88, .277] };

export function makeKitchen() {
  const K = new THREE.Group(), props = {}, f = foods();
  // ---- the room: a little island of floor. past the edge there's nothing, so he can fall off
  mesh(new RoundedBoxGeometry(5.5, 2.62, .22, 6, .1), C.oak, 0, .1, -.112, K);
  const tiles = mesh(new THREE.PlaneGeometry(5.3, 2.42), S('#fff', { map: floorTexture(), roughness: .4, clearcoat: .25 }), 0, .1, .0005, K); tiles.castShadow = false;
  // cabinets with skinny wood slats, stone top
  box(4.45, .6, TOP - .04, C.oakDark, .5, 1.0, (TOP - .04) / 2, K, .03);
  const slats = new THREE.InstancedMesh(new RoundedBoxGeometry(.03, .03, TOP - .1, 3, .012), C.oak, 118); for (let i = 0; i < 118; i++) { m4.makeTranslation(-1.69 + i * .0375, .695, (TOP - .03) / 2); slats.setMatrixAt(i, m4); } slats.castShadow = slats.receiveShadow = true; K.add(slats);
  box(4.5, .7, .045, C.stone, .5, .985, TOP - .022, K, .02);

  // ---- fridge. really hollow, with shelves
  const fr = group(-2.18, .98, 0, K), liner = S('#fffaf0', { roughness: .45, clearcoat: .3 });
  { const hole = (S_, x0, z0, x1, z1, r) => { S_.moveTo(x0 + r, z0); S_.lineTo(x1 - r, z0); S_.quadraticCurveTo(x1, z0, x1, z0 + r); S_.lineTo(x1, z1 - r); S_.quadraticCurveTo(x1, z1, x1 - r, z1); S_.lineTo(x0 + r, z1); S_.quadraticCurveTo(x0, z1, x0, z1 - r); S_.lineTo(x0, z0 + r); S_.quadraticCurveTo(x0, z0, x0 + r, z0); return S_; };
    const shell = hole(new THREE.Shape(), -.295, .035, .295, 1.025, .075); shell.holes.push(hole(new THREE.Path(), -.288, .057, .288, .664, .035));
    const geo = new THREE.ExtrudeGeometry(shell, { depth: .54, bevelEnabled: true, bevelSize: .015, bevelThickness: .015, bevelSegments: 4, curveSegments: 10 }); geo.rotateX(Math.PI / 2); mesh(geo, C.butter, 0, .305, 0, fr);
    box(.6, .03, .97, C.butter, 0, .315, .53, fr, .015); box(.56, .012, .60, liner, 0, .294, .37, fr, .005);
    for (const s of [-1, 1]) box(.008, .50, .56, liner, s * .268, .04, .37, fr, .003); box(.52, .50, .008, liner, 0, .04, .648, fr, .003); box(.52, .50, .008, liner, 0, .04, .071, fr, .003);
    for (const z of [.27, .46]) { box(.532, .46, .008, C.glass, 0, .05, z - .004, fr, .003); box(.532, .012, .014, C.oak, 0, -.182, z - .006, fr, .005); } }
  // things that live in there and never move: a milk bottle, eggs and a butter dish on the top shelf
  { const milk = group(-.17, .06, .46, fr); lathe([[0, 0], [.038, 0], [.042, .006], [.042, .085], [.02, .12], [.02, .14], [0, .14]], S('#fffdf8', { roughness: .15, clearcoat: 1 }), milk); cyl(.022, .022, .012, f.stem, 0, 0, .145, milk);
    const tray = group(.02, .04, .46, fr); box(.13, .09, .022, S('#b9c4a2'), 0, 0, .011, tray, .01); for (let i = 0; i < 6; i++) orb(.019, S(i % 2 ? '#f3dcc0' : '#fff6ea', { roughness: .5 }), -.042 + (i % 3) * .042, i < 3 ? -.021 : .021, .032, tray, 1, 1, 1.25);
    const dish = group(.185, .05, .46, fr); box(.10, .07, .01, S('#fffaf2', { clearcoat: 1, roughness: .2 }), 0, 0, .005, dish, .005); box(.07, .04, .032, S('#f8e08e', { roughness: .4 }), 0, 0, .026, dish, .006); }
  const door = group(-.31, -.27, 0, fr); box(.62, .07, .62, C.butter, .31, 0, .345, door, .035); cyl(.014, .014, .32, C.brass, .54, -.055, .37, door);
  box(.53, .014, .53, liner, .31, .036, .345, door, .006); box(.46, .05, .012, liner, .31, .062, .16, door, .005); box(.46, .008, .05, C.glass, .31, .085, .185, door, .003);
  { const j = group(.19, .062, .166, door); cyl(.021, .021, .055, S('#e8a25a', { roughness: .2, clearcoat: 1 }), 0, 0, .0275, j); cyl(.022, .022, .012, C.oak, 0, 0, .061, j); const b = group(.40, .062, .166, door); lathe([[0, 0], [.019, 0], [.021, .004], [.021, .06], [.009, .085], [.009, .1], [0, .1]], S('#7f9a68', { roughness: .15, clearcoat: 1 }), b); }
  const freezer = group(-.31, -.27, 0, fr); box(.62, .07, .34, C.butter, .31, 0, .845, freezer, .035); cyl(.012, .012, .12, C.brass, .54, -.055, .82, freezer);
  for (const [x, z, c] of [[.2, .9, '#d8472b'], [.29, .82, '#6d9a55']]) orb(.02, S(c), x, -.04, z, freezer, 1, .4, 1);
  props.fridge = { group: fr, door, open: v => door.rotation.set(0, 0, -1.9 * v) };

  // ---- cutting board, and a knife on a hinge at the back of it so a frog can push it down
  const bd = group(-1.15, .83, TOP, K); box(.6, .36, .03, C.oakDark, 0, 0, .015, bd, .014);
  for (const s of [-1, 1]) for (const [a, b] of [[-.28, .138], [.162, .28]]) { const q = mesh(new THREE.CapsuleGeometry(.008, b - a, 6, 14), C.oak, (a + b) / 2, -.08 + s * .034, .032, bd); q.rotation.z = Math.PI / 2; }   // two rails so round food doesn't roll
  const kn = group(.15, .17, .042, bd); for (const s of [-1, 1]) box(.014, .024, .045, C.oak, 0, 0, 0, bd, .005).position.set(.15 + s * .078, .17, .046);   // the knife slides along this rod
  { const rod = mesh(new THREE.CylinderGeometry(.0055, .0055, .156, 16), C.brass, .15, .17, .054, bd); rod.rotation.z = Math.PI / 2; }
  { const s = new THREE.Shape(); s.moveTo(.012, -.004); s.lineTo(-.33, -.008); s.quadraticCurveTo(-.342, .012, -.34, .034); s.lineTo(-.02, .04); s.quadraticCurveTo(.018, .036, .012, -.004); const geo = new THREE.ExtrudeGeometry(s, { depth: .005, bevelEnabled: true, bevelSize: .001, bevelThickness: .001, bevelSegments: 2 }); geo.applyMatrix4(new THREE.Matrix4().makeBasis(new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0))); mesh(geo, C.steel, -.0025, 0, 0, kn);
    box(.026, .125, .028, C.dark, 0, -.392, .020, kn, .012); const pin = mesh(new THREE.CylinderGeometry(.006, .006, .042, 16), C.brass, 0, 0, .012, kn); pin.rotation.z = Math.PI / 2;
    // the pull he hangs from: a leather strap with a wooden bead, same place and size as knife_pull in objects.py
    box(.013, .007, .105, S('#8a5a3a', { roughness: .8 }), 0, -.43, -.042, kn, .003); const bead = orb(.0165, C.oak, 0, -.43, -.110, kn, 1, 1, 1.35); bead.castShadow = true; }
  const tomato = makeTomato(), lettuce = makeLettuce(); props.board = { group: bd, lettuce: lettuce.group, tomato: tomato.group, knife: kn };

  // ---- pickle jar, whole pickles standing in it
  const jr = group(0, 0, 0, K); lathe([[0, .001], [.056, .001], [.063, .008], [.064, .100], [.062, .125], [.058, .125], [.059, .100], [.059, .014], [.054, .011], [0, .011]], S('#dcebd2', { roughness: .05, transparent: true, opacity: .2, clearcoat: 1, depthWrite: false }), jr, 56);
  for (const [z, q] of [[.006, .0595], [.118, .0615]]) mesh(new THREE.TorusGeometry(q, .0028, 10, 56), S('#c3d6b6', { roughness: .1, clearcoat: 1, transparent: true, opacity: .75 }), 0, 0, z, jr);   // thicker glass at the edges, so you can tell there's a jar
  const lid = group(0, 0, 0, K); lathe([[0, .007], [.066, .007], [.0725, .003], [.0725, -.018], [.0685, -.018], [.0685, -.006], [0, -.006]], S('#d8472b', { roughness: .4, clearcoat: .6, side: THREE.DoubleSide }), lid);
  const pickles = [makePickle(), makePickle(), makePickle()]; props.jar = { group: jr, lid, pickles: pickles.map(p => p.group) };

  // ---- stove
  const st = group(.55, .93, 0, K); box(.86, .56, .03, C.dark, 0, 0, TOP - .010, st, .012); box(.86, .03, .2, S('#f6efe2', { roughness: .3, clearcoat: .7 }), 0, -.29, TOP - .1, st, .015);
  for (const x of [-.2, .2]) mesh(new THREE.TorusGeometry(.1, .009, 12, 48), S('#4a3f38'), x, -.15, TOP + .002, st);
  const fire = group(-.2, -.15, TOP + .008, st), flames = []; { const outer = new THREE.MeshBasicMaterial({ color: '#ff8a2a', transparent: true, opacity: .75, depthWrite: false, toneMapped: false }), inner = new THREE.MeshBasicMaterial({ color: '#ffd98a', toneMapped: false }), drop = r => { const g = new THREE.LatheGeometry([[0, 0], [.7, .12], [1, .32], [.72, .6], [.3, .85], [0, 1]].map(p => new THREE.Vector2(p[0] * r, p[1])), 12); g.rotateX(Math.PI / 2); return g; };
    for (let i = 0; i < 22; i++) { const a = i / 22 * 6.2832, h = group(.131 * Math.cos(a), .131 * Math.sin(a), -.003, fire); h.rotation.set(-.75 * Math.sin(a), .75 * Math.cos(a), 0); for (const [m, r, s] of [[outer, .0125, 1], [inner, .0068, .6]]) { const q = new THREE.Mesh(drop(r), m); q.scale.z = s; h.add(q); } flames.push(h); } }
  // big soft glow on the stove top, so you can tell it's on from across the room
  const glow = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 0, 64, 64, 64); g.addColorStop(0, 'rgba(255,150,50,1)'); g.addColorStop(.6, 'rgba(255,130,40,.85)'); g.addColorStop(1, 'rgba(255,110,30,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return mesh(new THREE.PlaneGeometry(.50, .50), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, toneMapped: false }), 0, 0, .001, fire); })(); glow.castShadow = glow.receiveShadow = false;
  const pan = group(-.2, -.15, TOP + .012, st); lathe([[0, 0], [.13, 0], [.145, .025], [.152, .025], [.136, -.007], [0, -.007]], C.dark, pan, 56).position.z = .008; box(.035, .2, .02, C.oak, .215, .06, .029, pan, .009).rotation.z = -1.3;   // points away from him, he'd only knock it
  const kn2 = [-.2, .2].map(x => { const k = group(x, -.30, TOP - .1, st); mesh(new THREE.CylinderGeometry(.034, .038, .035, 32), C.brass, 0, 0, 0, k); box(.09, .02, .022, C.dark, .045, -.022, 0, k, .009); return k; });
  let heat = 0; const burn = (v, t = 0) => { heat = v; fire.visible = v > .02; flames.forEach((h, i) => h.scale.set(1, 1, v * (.062 + .010 * Math.sin(t * 17 + i * 2.1) + .007 * Math.sin(t * 29 + i * 5.3)))); glow.material.opacity = v * (.62 + .05 * Math.sin(t * 13)); };
  const patty = makePatty(), cheese = makeCheese(); props.stove = { group: st, pan, patty, knobs: kn2, on: v => { kn2[0].rotation.set(0, v * 1.57, 0); burn(v); } };
  // steam, barely there. goes grey if he burns it
  const puffTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), q = g.createRadialGradient(64, 64, 0, 64, 64, 64); q.addColorStop(0, 'rgba(255,255,255,1)'); q.addColorStop(.5, 'rgba(255,255,255,.35)'); q.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = q; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
  const puffs = Array.from({ length: 7 }, () => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: puffTex, transparent: true, opacity: 0, depthWrite: false })); s.visible = false; K.add(s); return s; });
  const steam = (at, v, burnt, t) => puffs.forEach((s, i) => { const u = (t * .32 + i / 7) % 1, o = v * (.36 + .2 * burnt) * Math.sin(u * Math.PI); s.visible = o > .003; if (!s.visible) return; s.material.opacity = o; s.material.color.set('#ffffff').lerp(new THREE.Color('#5a514b'), burnt); s.position.set(at.x + .03 * Math.sin(i * 2.4) + .018 * Math.sin(t * 1.3 + i * 1.7 + u * 3), at.y + .025 * Math.cos(i * 2.4), at.z + .03 + u * .26); s.scale.setScalar(.05 + u * .11); });

  // ---- ketchup, mustard, salt, pepper, buns
  const bottle = m => { const b = new THREE.Group(); lathe([[0, -.08], [.033, -.08], [.036, -.073], [.036, .018], [.023, .040], [.009, .046], [.0035, .08], [0, .08]], m, b); cyl(.0364, .0364, .038, S('#fffaf0'), 0, 0, -.030, b); b.scale.x = 1.26; const g = new THREE.Group(); g.add(b); return { group: g, soft: b }; };   // oval, the wide sides are the ones that squeeze
  const shaker = (body, cap, hole) => { const b = new THREE.Group(); lathe([[0, -.038], [.023, -.038], [.026, -.033], [.0245, 0], [.021, .017], [0, .017]], body, b); lathe([[.0225, .015], [.0225, .023], [.019, .032], [.010, .0375], [0, .038]], cap, b); for (let i = 0; i < 5; i++) { const a = i * 1.2566; orb(.0021, hole, i ? .009 * Math.cos(a) : 0, i ? .009 * Math.sin(a) : 0, i ? .0375 : .038, b, 1, 1, .4); } return b; };
  const items = {
    tomato, lettuce, patty, cheese, bottom: makeBun(false), top: makeBun(true), pickle: pickles[0], pickle_b: pickles[1], pickle_c: pickles[2], jar: { group: jr }, jar_lid: { group: lid },
    ketchup: bottle(S('#cf3322', { roughness: .3, clearcoat: .7 })), mustard: bottle(S('#eeb21a', { roughness: .3, clearcoat: .7 })),
    salt: { group: shaker(S('#fffaf0', { roughness: .25, clearcoat: 1 }), C.steel, C.dark) }, pepper: { group: shaker(S('#4a3f38', { roughness: .35, clearcoat: .8 }), C.steel, C.dark) },
  };
  for (const n in items) { K.add(items[n].group); for (const p of items[n].parts ?? []) p.userData.home = p.position.z; }
  for (const n of ['ketchup', 'mustard', 'salt', 'pepper']) props[n] = items[n].group;
  const bn = group(1.6, .76, TOP, K); box(.18, .18, .014, C.oak, 0, 0, .007, bn, .006); props.buns = { group: bn, bottom: items.bottom, top: items.top }; props.items = items;
  const lines = { ketchup: { on: makeLine(f.ketchup, items.bottom.group, .018, 9000, .28), off: makeLine(f.ketchup, K, .008) }, mustard: { on: makeLine(f.mustard, items.top.group, .018, 9000, .28), off: makeLine(f.mustard, K, .008) } };
  const grains = [0, 1].map(k => { const im = new THREE.InstancedMesh(new THREE.BoxGeometry(.003, .003, .003), S(k ? '#2b2420' : '#fffdf6'), 16); im.count = 0; im.frustumCulled = false; K.add(im); return im; });

  // ---- plate. empty until he earns it
  const pl = group(2.1, .78, TOP, K); lathe([[0, .004], [.085, .004], [.123, .018], [.127, .021], [.124, .014], [.085, -.002], [0, -.002]], S('#fffaf2', { roughness: .15, clearcoat: 1 }), pl, 64).position.z = .003;
  mesh(new THREE.TorusGeometry(.1245, .0042, 12, 72), S('#93a87a', { roughness: .2, clearcoat: 1 }), 0, 0, .0225, pl);   // sage rim, or it disappears into the counter
  const burger = makeBurger(); burger.group.position.z = .008; burger.set({ show: [] }); pl.add(burger.group); props.plate = { group: pl, burger };

  // ---- playing a run
  const put = (o, h) => { o.visible = !!h; if (h) { o.position.set(h[0], h[1], h[2]); const q = h[3] ?? UPR; o.quaternion.set(q[1], q[2], q[3], q[0]); } };
  const A = new THREE.Vector3(), B = new THREE.Vector3(), qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
  let P = {}, food = null, loose = [], hung = [], pads = [], n = 0, dripped = {};
  const at = (d, i, k, o, move = true) => { const j = Math.min(i + 1, d.quat.length - 1); i = Math.min(i, j); if (move) o.position.copy(A.fromArray(d.pos[i]).lerp(B.fromArray(d.pos[j]), k)); const a = d.quat[i], b = d.quat[j]; o.quaternion.copy(qa.set(a[1], a[2], a[3], a[0]).slerp(qb.set(b[1], b[2], b[3], b[0]), k)); };
  function load(run) {
    P = run.props ?? {}; food = run.food?.length ? run.food : null; n = run.pos.length; loose = []; hung = []; pads = []; dripped = {};
    // from the lesson about opening things, the food waits in the fridge
    const cold = 'fridge_door' in P || (run.meta?.lesson ?? 0) >= 5, home = { ...HOME, ...(cold ? FRIDGE : {}) };
    for (const name in items) {
      const it = items[name]; put(it.group, home[name]); if (name in lines) it.group.rotation.z = Math.PI / 2; it.parts?.forEach(p => { p.position.set(0, 0, p.userData.home); p.quaternion.identity(); p.visible = true; });
      if (P[name]) { it.group.visible = true; loose.push([it.group, P[name]]); }
      else if (it.parts?.some((p, i) => P[`${name}_${i}`])) { put(it.group, [0, 0, 0]); it.parts.forEach((p, i) => { const d = P[`${name}_${i}`]; p.visible = !!d; if (d) loose.push([p, d]); }); }
    }
    jr.scale.z = P.jar ? 1 : 1.27;       // the loose jar from objects.py is shorter than the one that stands still
    door.quaternion.identity(); kn.quaternion.identity(); kn2.forEach(k => k.quaternion.identity());
    for (const [name, o] of [['fridge_door', door], ['knife', kn], ['knob', kn2[0]]]) if (P[name]) hung.push([o, P[name]]);
    for (const s in lines) { items[s].soft.scale.x = 1.26; const p = ['a', 'b'].map(k => P[`${s}_${k}`]).filter(Boolean); if (p.length && P[s]) pads.push([items[s].soft, p, P[s]]); }
    for (const s in lines) {
      const on = [], off = []; food?.forEach((q, i) => q.drip?.forEach(([w, where, x, y, z]) => { if (w === s) where ? on.push([i, x, y, s === 'ketchup' ? .0135 : -.0245]) : off.push([i, x, y, (z ?? 0) + .003]); }));
      dripped[s] = on.length + off.length > 0; lines[s].on.fill(dripped[s] ? on : squiggle(s === 'ketchup' ? .0135 : -.0245, s === 'ketchup' ? 0 : 1.4)); lines[s].off.fill(off);
    }
    // a run that only says what's in the burger, not where it is
    burger.set({ show: [] }); seek(0, 0);
  }
  function seek(x, t = 0) {
    x = Math.max(0, x); const i = Math.max(0, Math.min(n - 2, Math.floor(x))), k = Math.min(1, x - i);
    for (const [o, d] of loose) at(d, i, k, o); for (const [o, d] of hung) at(d, i, k, o, false);
    for (const [o, d, c] of pads) { let push = 0; for (const p of d) { const j = Math.min(i, p.pos.length - 1); push = Math.max(push, A.fromArray(p.pos[j]).distanceTo(B.fromArray(c.pos[j]))); } o.scale.x = 1.26 - Math.max(0, push - .004) / .036; }   // pressed in
    const a = food?.[Math.min(i, food.length - 1)], b = food?.[Math.min(i + 1, food.length - 1)], num = (g, z = 0) => { const p = a && g(a), q = b && g(b); return p == null ? z : p + ((q ?? p) - p) * k; };
    const sides = [0, 1].map(s => num(q => q.patty_sides?.[s] ?? q.patty)); patty.cook(...sides);
    patty.season(a?.season); cheese.melt(num(q => q.melt)); items.bottom.toast(num(q => q.toast_each?.[0] ?? q.toast)); items.top.toast(num(q => q.toast_each?.[1] ?? q.toast));
    for (const s in lines) { if (dripped[s]) lines[s].on.upTo(x); else lines[s].on.share(num(q => q.sauce?.[s])); lines[s].off.upTo(x); }
    // the flame grows when the knob turns and shrinks when it's off
    let on = 0; if (food) for (let j = 0; j < 12; j++) on += food[Math.max(0, Math.min(food.length - 1, i - j))].stove ? 1 / 12 : 0; else if (P.knob) on = 2 * Math.asin(Math.min(1, Math.abs(P.knob.quat[Math.min(i, P.knob.quat.length - 1)][2]))) > .8 ? 1 : 0; burn(on, t);
    const w = patty.group.position, near = patty.group.visible && Math.hypot(w.x - .35, w.y - .78) < .1, hot = num(q => q.hot, 0);
    steam(w, hot * (near ? 1 : .45), Math.max(0, Math.min(1, Math.max(...sides) - 1.15)), t);
    // salt and pepper on the way down, only while some is really landing
    for (const s of [0, 1]) { const g = grains[s], sh = items[s ? 'pepper' : 'salt'].group, more = a?.season && b?.season && [0, 1].some(q => b.season[q][s] > a.season[q][s]); g.count = more ? 16 : 0; if (!more) continue;
      const tip = A.set(0, 0, .038).applyQuaternion(sh.quaternion).add(sh.position); for (let j = 0; j < 16; j++) { const u = (t * 4 + j / 16) % 1, r = .012 + .01 * u; m4.makeTranslation(tip.x + r * Math.cos(j * 2.4), tip.y + r * Math.sin(j * 2.4), tip.z + (w.z + .015 - tip.z) * u * u); g.setMatrixAt(j, m4); } g.instanceMatrix.needsUpdate = true; }
    if (food && a?.plate && !P.bottom) burger.set({ patty: a.patty, toast: a.toast, melt: a.melt, season: a.season, show: a.stack ?? [] });
  }
  load({ pos: [0, 0], meta: {} }); burn(0);
  return { group: K, props, load, seek };
}
