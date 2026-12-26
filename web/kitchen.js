// Frank's kitchen. Same axes as the physics: x along the counter, y toward the back wall, z up.
// Everything he can use is in `props`, so other files can move, recolor or animate it.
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

// Every burger layer. cook values go 0 (raw) to 1 (perfect) to 2 (burnt).
const ramp = (stops, v) => { const i = Math.min(stops.length - 2, Math.floor(v)); return new THREE.Color(stops[i]).lerp(new THREE.Color(stops[i + 1]), Math.min(1, v - i)); };
export function makeBurger() {
  const g = new THREE.Group(), L = {};
  const patty = S('#8a4a32', { roughness: .85 }), bunIn = S('#f7e3b5', { roughness: .85 }), crust = S('#d99a4e', { roughness: .45, clearcoat: .35 }), cheese = S('#f7b52c', { roughness: .4, clearcoat: .5 });
  const add = (n, z) => (L[n] = group(0, 0, z, g));
  let p = add('bottom', .018); cyl(.098, .104, .032, crust, 0, 0, 0, p); cyl(.1, .1, .004, bunIn, 0, 0, .017, p);
  const squiggle = (mat, r, ph) => { const pts = []; for (let i = 0; i <= 60; i++) { const u = i / 60 * 2 - 1; pts.push(new THREE.Vector3(u * .075, Math.sin(u * 13 + ph) * .055 * Math.sqrt(1 - u * u * .8), 0)); } return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 120, r, 8); };
  p = add('ketchup', .040); mesh(squiggle(0, .0075, 0), S('#c8281c', { roughness: .15, clearcoat: 1 }), 0, 0, 0, p);
  p = add('patty', .057); mesh(new RoundedBoxGeometry(.01, .01, .01), patty, 0, 0, 0, p).visible = false;
  { const geo = new THREE.CylinderGeometry(.108, .108, .03, 56, 3); const a = geo.attributes.position; for (let i = 0; i < a.count; i++) { const k = 1 + (rnd() - .5) * .05; a.setX(i, a.getX(i) * k); a.setZ(i, a.getZ(i) * k); } geo.computeVertexNormals(); const m = mesh(geo, patty, 0, 0, 0, p); m.rotation.x = Math.PI / 2; }
  p = add('cheese', .075); mesh(new RoundedBoxGeometry(.172, .172, .006, 3, .003), cheese, 0, 0, 0, p);
  const flaps = [0, 1, 2, 3].map(i => { const piv = new THREE.Group(); piv.rotation.z = i * Math.PI / 2; p.add(piv); const h = group(.08, 0, 0, piv); const t = new THREE.Shape(); t.moveTo(0, -.05); t.lineTo(0, .05); t.quadraticCurveTo(.055, .012, .05, 0); t.quadraticCurveTo(.055, -.012, 0, -.05); mesh(new THREE.ExtrudeGeometry(t, { depth: .005, bevelEnabled: true, bevelSize: .002, bevelThickness: .001 }), cheese, 0, 0, -.003, h); return h; });
  p = add('tomato', .083); for (const [x, y] of [[-.04, .02], [.042, .03], [0, -.045]]) { cyl(.05, .05, .01, S('#d9402b', { roughness: .25, clearcoat: .8 }), x, y, 0, p); for (let k = 0; k < 5; k++) orb(.008, S('#f2977c'), x + .027 * Math.cos(k * 1.256), y + .027 * Math.sin(k * 1.256), .004, p, 1, 1, .4); }
  p = add('pickles', .092); for (let k = 0; k < 5; k++) cyl(.024, .024, .006, S('#93a83a', { roughness: .3, clearcoat: .7 }), .055 * Math.cos(k * 1.256), .055 * Math.sin(k * 1.256), 0, p);
  p = add('lettuce', .100); { const geo = new THREE.CircleGeometry(.118, 72, 0, Math.PI * 2), a = geo.attributes.position; const g2 = new THREE.RingGeometry(.002, .122, 72, 6), b = g2.attributes.position; for (let i = 0; i < b.count; i++) { const x = b.getX(i), y = b.getY(i), r = Math.hypot(x, y) / .122, t = Math.atan2(y, x); b.setZ(i, Math.sin(t * 11) * .012 * r * r - .008 * r * r); } g2.computeVertexNormals(); mesh(g2, S('#8cc152', { side: THREE.DoubleSide, roughness: .5 }), 0, 0, 0, p); }
  p = add('mustard', .108); mesh(squiggle(0, .0065, 1.4), S('#efb810', { roughness: .15, clearcoat: 1 }), 0, 0, 0, p);
  p = add('top', .112); { const m = mesh(new THREE.SphereGeometry(.106, 48, 20, 0, Math.PI * 2, 0, Math.PI / 2), crust, 0, 0, 0, p); m.rotation.x = Math.PI / 2; m.scale.set(1, .72, 1); cyl(.104, .104, .004, bunIn, 0, 0, 0, p); for (let k = 0; k < 34; k++) { const t = rnd() * 6.28, f = rnd() * .95 + .08, x = .106 * Math.sin(f), z = .0765 * Math.cos(f); const s = orb(.0045, S('#fbeecb'), x * Math.cos(t), x * Math.sin(t), z, p, 1.5, .8, .6); s.rotation.z = t; } }
  return {
    group: g, layers: L,
    set({ patty: pt = 1, toast = 1, melt = 1, show } = {}) {
      patty.color = ramp(['#d9796b', '#84472f', '#2a1c17'], pt); bunIn.color = ramp(['#fbeccb', '#dca45a', '#33241b'], toast);
      for (const f of flaps) f.rotation.y = .1 + 1.15 * Math.min(1, melt);
      if (show) for (const n in L) L[n].visible = show.includes(n);
    },
  };
}

const m4 = new THREE.Matrix4();
export function makeKitchen() {
  const K = new THREE.Group(), props = {};
  // ---- the room: a little island of floor. past the edge there's nothing, so he can fall off
  const slab = mesh(new RoundedBoxGeometry(5.5, 2.62, .22, 6, .1), C.oak, 0, .1, -.112, K);
  const tiles = mesh(new THREE.PlaneGeometry(5.3, 2.42), S('#fff', { map: floorTexture(), roughness: .4, clearcoat: .25 }), 0, .1, .0005, K); tiles.castShadow = false;
  // cabinets with skinny wood slats, stone top
  box(4.45, .6, TOP - .04, C.oakDark, .5, 1.0, (TOP - .04) / 2, K, .03);
  const slats = new THREE.InstancedMesh(new RoundedBoxGeometry(.03, .03, TOP - .1, 3, .012), C.oak, 118); for (let i = 0; i < 118; i++) { m4.makeTranslation(-1.69 + i * .0375, .695, (TOP - .03) / 2); slats.setMatrixAt(i, m4); } slats.castShadow = slats.receiveShadow = true; K.add(slats);
  box(4.5, .7, .045, C.stone, .5, .985, TOP - .022, K, .02);
  // ---- fridge
  const fr = group(-2.18, .98, 0, K); box(.62, .58, 1.02, C.butter, 0, .03, .53, fr, .09); box(.5, .02, .86, S('#fffaf0'), 0, -.262, .53, fr, .03);
  const door = group(-.31, -.27, 0, fr); box(.62, .07, .62, C.butter, .31, 0, .345, door, .035); cyl(.012, .012, .22, C.brass, .54, -.055, .42, door);
  const freezer = group(-.31, -.27, 0, fr); box(.62, .07, .34, C.butter, .31, 0, .845, freezer, .035); cyl(.012, .012, .12, C.brass, .54, -.055, .82, freezer);
  for (const [x, z, c] of [[.2, .9, '#d8472b'], [.29, .82, '#6d9a55']]) orb(.02, S(c), x, -.04, z, freezer, 1, .4, 1);
  props.fridge = { group: fr, door, open: v => (door.rotation.z = -1.9 * v) };
  // ---- cutting board, lettuce, tomato, knife
  const bd = group(-1.15, .93, TOP, K); box(.6, .36, .03, C.oakDark, 0, 0, .015, bd, .014);
  const let_ = group(-.16, .02, .03, bd); for (let i = 0; i < 16; i++) { const a = i * 2.4, r = .02 + (i % 4) * .018; const l = orb(.075, S(['#8cc152', '#a5d267', '#78ad43'][i % 3]), r * Math.cos(a), r * Math.sin(a), .07 + (i % 3) * .012, let_, .9, .5, 1); l.rotation.z = a; }
  const tom = group(.05, .03, .03, bd); orb(.062, S('#d9402b', { roughness: .15, clearcoat: 1 }), 0, 0, .053, tom, 1, 1, .88); for (let i = 0; i < 5; i++) { const s = orb(.02, S('#5c8a3a'), .016 * Math.cos(i * 1.256), .016 * Math.sin(i * 1.256), .108, tom, 1, .35, .2); s.rotation.z = i * 1.256; }
  const kn = group(.2, -.02, .034, bd); box(.03, .13, .022, C.dark, 0, -.1, .008, kn, .01); { const b = new THREE.Shape(); b.moveTo(-.02, -.04); b.lineTo(.02, -.04); b.lineTo(.02, .11); b.quadraticCurveTo(-.02, .1, -.02, -.04); mesh(new THREE.ExtrudeGeometry(b, { depth: .004, bevelEnabled: false }), C.steel, 0, 0, .006, kn); }
  props.board = { group: bd, lettuce: let_, tomato: tom, knife: kn };
  // ---- pickle jar
  const jr = group(-.35, .92, TOP, K); cyl(.085, .085, .2, C.glass, 0, 0, .102, jr); cyl(.078, .078, .15, S('#c6cf7a', { transparent: true, opacity: .4, roughness: .1 }), 0, 0, .08, jr);
  const pk = []; for (let i = 0; i < 7; i++) { const p = orb(.02, S('#7d9434', { roughness: .4 }), .045 * Math.cos(i * .9), .045 * Math.sin(i * .9), .08, jr, 1, 1, 3); pk.push(p); }
  const lid = group(0, 0, .212, jr); cyl(.09, .09, .03, S('#d8472b', { roughness: .4, clearcoat: .6 }), 0, 0, 0, lid);
  props.jar = { group: jr, lid, pickles: pk };
  // ---- stove
  const st = group(.55, .95, 0, K); box(.86, .56, .03, C.dark, 0, 0, TOP + .012, st, .012); box(.86, .03, .2, S('#f6efe2', { roughness: .3, clearcoat: .7 }), 0, -.29, TOP - .1, st, .015);
  const flames = []; for (const x of [-.2, .2]) { const ring = mesh(new THREE.TorusGeometry(.1, .012, 12, 48), S('#4a3f38', { emissive: '#ff5a1f', emissiveIntensity: 0 }), x, 0, TOP + .034, st); flames.push(ring); }
  const pan = group(-.2, 0, TOP + .045, st); { const pr = mesh(new THREE.LatheGeometry([[0, 0], [.13, 0], [.15, .035], [.157, .035], [.136, -.008], [0, -.008]].map(p => new THREE.Vector2(...p)), 56), C.dark, 0, 0, .008, pan); pr.rotation.x = Math.PI / 2; box(.035, .2, .02, C.oak, .1, -.2, .035, pan, .009).rotation.z = .45; }
  const pat = makeBurger(); pat.set({ patty: .15, show: ['patty'] }); pat.group.position.z = -.03; pan.add(pat.group);
  const kn2 = [-.2, .2].map(x => { const k = group(x, -.32, TOP - .1, st); const c = mesh(new THREE.CylinderGeometry(.034, .038, .035, 32), C.brass, 0, 0, 0, k); box(.008, .012, .045, C.dark, 0, -.02, .004, k, .003); return k; });
  props.stove = { group: st, pan, patty: pat, knobs: kn2, on: v => { kn2[0].rotation.y = v * 1.6; flames[0].material.emissiveIntensity = v * 2.5; } };
  // ---- ketchup, mustard, buns
  const bottle = (c, x) => { const b = group(x, .9, TOP, K), m = S(c, { roughness: .3, clearcoat: .7 }); const l = mesh(new THREE.LatheGeometry([[0, 0], [.044, 0], [.048, .01], [.048, .13], [.03, .16], [.012, .168], [.005, .215], [0, .216]].map(p => new THREE.Vector2(...p)), 40), m, 0, 0, 0, b); l.rotation.x = Math.PI / 2; const lb = cyl(.0485, .0485, .05, S('#fffaf0'), 0, 0, .075, b); return b; };
  props.ketchup = bottle('#cf3322', 1.22); props.mustard = bottle('#eeb21a', 1.36);
  const bn = group(1.6, .93, TOP, K); box(.24, .24, .014, C.oak, 0, 0, .007, bn, .006); const raw = makeBurger(); raw.set({ toast: 0, show: ['bottom', 'top'] }); raw.layers.top.position.z = .045; raw.group.position.z = .014; bn.add(raw.group); props.buns = { group: bn, burger: raw };
  // ---- plate. the burger here is empty until he earns it
  const pl = group(2.1, .92, TOP, K); { const p = mesh(new THREE.LatheGeometry([[0, .004], [.1, .004], [.165, .022], [.17, .026], [.166, .018], [.1, -.002], [0, -.002]].map(p => new THREE.Vector2(...p)), 64), S('#fffaf2', { roughness: .15, clearcoat: 1 }), 0, 0, .003, pl); p.rotation.x = Math.PI / 2; }
  const burger = makeBurger(); burger.group.position.z = .008; burger.group.scale.setScalar(1.05); burger.set({ show: [] }); pl.add(burger.group); props.plate = { group: pl, burger };
  return { group: K, props };
}
