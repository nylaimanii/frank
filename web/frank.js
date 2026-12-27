// What Frank looks like. Follows the physics bodies, plus a face that acting.js moves.
// Sim axes: x forward, y left, z up.
import * as THREE from 'three';
import { act, past } from './acting.js';
// how his tries have been going, for his mood. see past() in acting.js
const LOG = '/api/state', lines = t => { try { return JSON.parse(t).runs ?? []; } catch { return []; } };
let log = await fetch(LOG).then(q => q.ok ? q.text() : '').then(lines).catch(() => []);

const M = (color, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: .5, clearcoat: .35, clearcoatRoughness: .45, ...o });
const V = (...a) => new THREE.Vector3(...a), D = Math.PI / 180;
const step = (a, b, v) => { v = Math.max(0, Math.min(1, (v - a) / (b - a))); return v * v * (3 - 2 * v); }, clamp = (v, m) => Math.max(-m, Math.min(m, v));

export function mesh(geo, mat, x = 0, y = 0, z = 0, p) {
  const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; if (p) p.add(m); return m;
}

// ---- colors. skin is a little bit wet
const GREEN = new THREE.Color('#6fae4c'), DEEP = new THREE.Color('#58963c'), CREAM = new THREE.Color('#fff3c9'), BLUSH = new THREE.Color('#ef8f7d'), PAD = new THREE.Color('#f0a764');
const WET = { roughness: .48, clearcoat: .55, clearcoatRoughness: .3 };
const skin = M('#fff', { vertexColors: true, ...WET }), lidMat = M(GREEN, WET), lidEdge = M('#4d8236', { roughness: .6 }), browMat = M('#477a32', { roughness: .6 });
// at the very edge of him the smoothing reads colors from just outside a triangle, which gives stray pink and green dots. centroid keeps it inside
skin.onBeforeCompile = s => { for (const k of ['vertexShader', 'fragmentShader']) s[k] = s[k].replace(k[0] === 'v' ? '#include <color_pars_vertex>' : '#include <color_pars_fragment>', 'centroid varying vec3 vColor;'); };
const line = new THREE.MeshStandardMaterial({ color: '#46281f', roughness: .7 }), tongueMat = M('#ef7f86');

// ---- one smooth body: belly, head and eye bumps melted together
const HX = .105, HZ = .055, EYE = [HX + .045, .068, HZ + .083], TURN = .16;
const oval = (x, y, z, a, b, c) => { const k = Math.hypot(x / a, y / b, z / c), g = Math.hypot(x / a / a, y / b / b, z / c / c); return g ? k * (k - 1) / g : -c; };
const melt = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k / 4; };
const bump = (x, y, z) => Math.hypot(x - EYE[0] + .014, y - EYE[1], z - EYE[2] + .008) - .051;
const body = (x, y, z) => melt(melt(melt(oval(x, y, z, .18, .14, .1), oval(x - HX, y, z - HZ, .132, .135, .088), .05), bump(x, y, z), .024), bump(x, -y, z), .024);
const reach = (o, d) => { let a = 0, b = .4; for (let i = 0; i < 22; i++) { const m = (a + b) / 2; body(o[0] + d[0] * m, o[1] + d[1] * m, o[2] + d[2] * m) < 0 ? a = m : b = m; } return a; };
// a point on the front of his face: side angle in degrees, height from the middle of the head
const onFace = (deg, z, out = 0) => { const c = Math.cos(deg * D), s = Math.sin(deg * D), o = [HX, 0, HZ + z], r = reach(o, [c, s, 0]) + out; return [HX + r * c, r * s, HZ + z]; };

const NECK = V(.03, 0, .02), THROAT = V(.17, 0, -.005);
const SPOTS = [[-.075, .055, .021], [-.115, -.022, .025], [-.045, -.062, .016], [-.03, .012, .013], [-.135, .035, .011]];
function bodyGeo(U = 224, W = 144) {
  const P = [], N = [], C = [], SI = [], SW = [], I = [], c = new THREE.Color(), o = [.07, 0, .025], e = .0006, cheek = [1, -1].map(y => onFace(52 * y, -.012));
  for (let j = 0; j <= W; j++) for (let i = 0; i <= U; i++) {
    const a = i / U * 2 * Math.PI, f = j / W * Math.PI, d = [Math.sin(f) * Math.cos(a), Math.sin(f) * Math.sin(a), Math.cos(f)], r = reach(o, d), x = o[0] + d[0] * r, y = o[1] + d[1] * r, z = o[2] + d[2] * r;
    P.push(x, y, z); const q = V(body(x + e, y, z) - body(x - e, y, z), body(x, y + e, z) - body(x, y - e, z), body(x, y, z + e) - body(x, y, z - e)).normalize(); N.push(q.x, q.y, q.z);
    c.copy(GREEN).lerp(DEEP, .3 * step(.02, .1, z) * step(.12, -.05, x));
    for (const [sx, sy, sr] of SPOTS) c.lerp(DEEP, .85 * step(sr + .003, sr - .003, Math.hypot(x - sx, y - sy)) * step(0, .03, z));
    const l = -.034 + .054 * step(.0, .17, x); c.lerp(CREAM, step(l + .0045, l - .0045, z));
    for (const k of cheek) c.lerp(BLUSH, .72 * step(.024, .006, Math.hypot(x - k[0], y - k[1], (z - k[2]) * 1.25)));
    C.push(c.r, c.g, c.b);
    const th = .9 * step(.06, .015, Math.hypot(x - .2, y * .7, z + .0)), hd = step(-.02, .09, x + z * .35 - .012); SI.push(0, 1, 2, 0); SW.push((1 - hd) * (1 - th), hd * (1 - th), th, 0);
  }
  for (let j = 0; j < W; j++) for (let i = 0; i < U; i++) { const a = j * (U + 1) + i, b = a + U + 1; I.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); for (const [n, a, k] of [['position', P, 3], ['normal', N, 3], ['color', C, 3], ['skinWeight', SW, 4]]) g.setAttribute(n, new THREE.Float32BufferAttribute(a, k));
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(SI, 4)); g.setIndex(I); return g;
}

// ---- limbs are baked into one mesh per physics body
class Clay {
  P = []; N = []; C = []; I = [];
  add(g, m, color) {
    const p = g.attributes.position, q = g.attributes.normal, n = new THREE.Matrix3().getNormalMatrix(m), v = V(), o = this.P.length / 3;
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(m); this.P.push(v.x, v.y, v.z); v.fromBufferAttribute(q, i).applyMatrix3(n).normalize(); this.N.push(v.x, v.y, v.z); this.C.push(color.r, color.g, color.b); }
    const ix = g.index ? g.index.array : [...Array(p.count).keys()]; for (const i of ix) this.I.push(i + o); return this;
  }
  ball(r, [x, y, z], color = GREEN, s = [1, 1, 1]) { return this.add(new THREE.SphereGeometry(r, 24, 18), new THREE.Matrix4().makeScale(...s).setPosition(x, y, z), color); }
  limb(a, b, r0, r1, fat = 0, color = GREEN) {        // soft tube with round ends and a bit of muscle
    const A = V(...a), B = V(...b), d = B.clone().sub(A), L = d.length(), pts = [], n = 10;
    for (let i = 0; i <= n; i++) { const t = -Math.PI / 2 + i / n * Math.PI / 2; pts.push(new THREE.Vector2(Math.max(1e-5, r0 * Math.cos(t)), r0 * Math.sin(t))); }
    for (let i = 1; i < 14; i++) { const u = i / 14; pts.push(new THREE.Vector2(r0 + (r1 - r0) * step(0, 1, u) + fat * Math.sin(Math.PI * u) ** 2, L * u)); }
    for (let i = 0; i <= n; i++) { const t = i / n * Math.PI / 2; pts.push(new THREE.Vector2(Math.max(1e-5, r1 * Math.cos(t)), L + r1 * Math.sin(t))); }
    return this.add(new THREE.LatheGeometry(pts, 24), new THREE.Matrix4().compose(A, new THREE.Quaternion().setFromUnitVectors(V(0, 1, 0), d.normalize()), V(1, 1, 1)), color);
  }
  mesh(mat, p) { const g = new THREE.BufferGeometry(); for (const [n, a] of [['position', this.P], ['normal', this.N], ['color', this.C]]) g.setAttribute(n, new THREE.Float32BufferAttribute(a, 3)); g.setIndex(this.I); return mesh(g, mat, 0, 0, 0, p); }
}

// ---- eyeball: pupil and shine are painted on, so a lid can slide right over them
function eyeball() {
  const u = { uS: { value: 1 }, uA: { value: V(1, .2, .3) }, uB: { value: V(1, -.2, -.2) } }, m = M('#fffdf6', { roughness: .3, clearcoat: .6, clearcoatRoughness: .12 });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vEye;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvEye = position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vEye; uniform float uS; uniform vec3 uA, uB; float gEye, gDot;
      float disc(float d, float r) { float w = max(fwidth(d), .004); return 1. - smoothstep(r - w, r + w, d); }`)
      .replace('#include <color_fragment>', `#include <color_fragment>
      { vec3 n = normalize(vEye); float d = n.x > 0. ? length(vec2(n.y * 1.05, n.z)) : 9., r = .61 * uS;
        gEye = disc(d, r); vec3 ink = mix(vec3(.007, .005, .004), vec3(.075, .036, .016), smoothstep(.35, 1., d / r) * smoothstep(.25, -.6, n.z / r));
        gDot = max(disc(distance(n, uA), .165), .85 * disc(distance(n, uB), .075));
        diffuseColor.rgb = mix(diffuseColor.rgb, ink, gEye); }`)
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.clearcoat *= 1. - .75 * gEye; material.specularColor *= 1. - .7 * gEye;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += vec3(2.2) * gDot * gEye;');
  };
  return { m, u };
}

// ---- mouth: one line that bends into every mood
const MN = 40, MR = 8;
function mouthLine(p) {
  const g = new THREE.BufferGeometry(), n = (MN + 1) * MR, I = []; for (const k of ['position', 'normal']) g.setAttribute(k, new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
  for (let i = 0; i < MN; i++) for (let j = 0; j < MR; j++) { const a = i * MR + j, b = i * MR + (j + 1) % MR; I.push(a, b, a + MR, b, b + MR, a + MR); } g.setIndex(I);
  const m = mesh(g, line, 0, 0, 0, p); m.castShadow = false; m.frustumCulled = false; const P = g.attributes.position, N = g.attributes.normal, t = V(), o = V(), b = V(), v = V(); let was = '';
  return a => {
    m.visible = a.mo < .25; if (!m.visible) return; const key = [a.mw, a.mm, a.me, a.ms, a.mv].map(x => x.toFixed(5)).join(); if (key === was) return; was = key;
    const pts = Array.from({ length: MN + 1 }, (_, i) => { const u = i / MN * 2 - 1; return V(...onFace(u * a.mw, a.mm + (a.me - a.mm) * u * u - a.ms * u + a.mv * Math.sin(u * 9.5) * (1 - .3 * u * u), -.0006)); });
    pts.forEach((c, i) => {
      t.copy(pts[Math.min(MN, i + 1)]).sub(pts[Math.max(0, i - 1)]).normalize(); o.set(c.x - HX, c.y, 0).normalize(); b.crossVectors(t, o).normalize(); o.crossVectors(b, t);
      const u = Math.abs(i / MN * 2 - 1), r = .0036 * Math.sqrt(Math.max(.0001, 1 - u ** 14)) * (1 - .25 * u * u);
      for (let j = 0; j < MR; j++) { const q = j / MR * 2 * Math.PI; v.copy(o).multiplyScalar(Math.cos(q)).addScaledVector(b, Math.sin(q)); N.setXYZ(i * MR + j, v.x, v.y, v.z); P.setXYZ(i * MR + j, c.x + v.x * r, c.y + v.y * r, c.z + v.z * r); }
    });
    P.needsUpdate = N.needsUpdate = true;
  };
}

// ---- cloth
function weave() {
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'); g.fillStyle = '#808080'; g.fillRect(0, 0, 64, 64);
  for (let i = 0; i < 16; i++) for (let j = 0; j < 16; j++) { g.fillStyle = (i + j) % 2 ? '#a8a8a8' : '#5c5c5c'; (i + j) % 2 ? g.fillRect(i * 4, j * 4 + 1, 4, 2) : g.fillRect(i * 4 + 1, j * 4, 2, 4); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(5, 5); t.anisotropy = 8; return t;
}
function sheet(U, W, f) {      // closed-around surface from f(u 0..1, angle)
  const P = [], T = [], I = []; for (let i = 0; i <= U; i++) for (let j = 0; j <= W; j++) { P.push(...f(i / U, j / W * 2 * Math.PI)); T.push(i / U, j / W); }
  for (let i = 0; i < U; i++) for (let j = 0; j < W; j++) { const a = i * (W + 1) + j, b = a + W + 1; I.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(T, 2)); g.setIndex(I); g.computeVertexNormals(); return g;
}

export function makeFrank() {
  const parts = {}, root = new THREE.Group();
  for (const n of ['frank', 'l_thigh', 'l_shin', 'l_foot', 'l_arm', 'l_hand', 'r_thigh', 'r_shin', 'r_foot', 'r_arm', 'r_hand']) root.add(parts[n] = new THREE.Group());
  const b = parts.frank;

  // ---- body. the head can turn a little on top of the physics
  const chest = new THREE.Bone(), neck = new THREE.Bone(), throat = new THREE.Bone(); neck.position.copy(NECK); throat.position.copy(THROAT).sub(NECK); neck.add(throat);
  const bod = new THREE.SkinnedMesh(bodyGeo(), skin); bod.castShadow = bod.receiveShadow = true; bod.frustumCulled = false; b.add(bod); bod.add(chest, neck); bod.updateMatrixWorld(true); bod.bind(new THREE.Skeleton([chest, neck, throat]));
  const head = new THREE.Group(); head.position.copy(NECK).negate(); neck.add(head);

  const paws = {}, soles = {};
  // ---- limbs. 4 fingers in front, 5 webbed toes in back, like a real one
  for (const s of ['l', 'r']) {
    const y = s === 'l' ? 1 : -1;
    new Clay().limb([0, 0, 0], [.125, .045 * y, 0], .05, .031, .006).mesh(skin, parts[s + '_thigh']);
    new Clay().limb([0, 0, 0], [-.125, 0, -.055], .031, .0185, .004).mesh(skin, parts[s + '_shin']);
    const f = new Clay().limb([0, 0, 0], [.045, .006 * y, -.012], .0205, .017), toes = [];
    for (let i = 0; i < 5; i++) { const t = i / 2 - 1, L = .142 - .03 * t * t, a = t * .5 + .06 * y, tip = [L * Math.cos(a), L * Math.sin(a), -.0185]; toes.push(tip); f.limb([.03, .004 * y + t * .012, -.012], tip, .0125, .0075).ball(1, tip, PAD, [.0155, .0155, .0105]); }
    const web = new THREE.Shape(); web.moveTo(.02, -.012); toes.forEach((p, i) => { const k = .84; if (!i) web.lineTo(p[0] * k, p[1] * k); else { const q = toes[i - 1]; web.quadraticCurveTo((p[0] + q[0]) * .33, (p[1] + q[1]) * .33, p[0] * k, p[1] * k); } }); web.lineTo(.02, .012);
    f.add(new THREE.ExtrudeGeometry(web, { depth: .004, bevelEnabled: false, curveSegments: 8 }), new THREE.Matrix4().makeTranslation(0, 0, -.0215), DEEP).mesh(skin, soles[s] = new THREE.Group()); parts[s + '_foot'].add(soles[s]);
    new Clay().limb([0, 0, 0], [-.01, .03 * y, -.055], .0305, .0195).mesh(skin, parts[s + '_arm']);
    new Clay().limb([0, 0, 0], [.022, 0, -.049], .0195, .0145).mesh(skin, parts[s + '_hand']);
    // fingers bend at the wrist, so they lie flat when the palm is on the floor
    const paw = paws[s] = new THREE.Group(), h = new Clay(); paw.position.set(.025, 0, -.05); parts[s + '_hand'].add(paw);
    for (let i = 0; i < 4; i++) { const t = (i - 1.5) / 1.5, a = t * .85, L = .05 - .008 * t * t, tip = [-.009 + L * Math.cos(a), L * Math.sin(a), -.0165]; h.limb([-.005, t * .006, -.002], tip, .0115, .0068).ball(1, tip, PAD, [.0122, .0122, .0095]); }
    h.mesh(skin, paw);
  }

  // ---- eyes and glasses
  const frame = M('#3a2418', { roughness: .22, clearcoat: 1, clearcoatRoughness: .1 }), lens = M('#000', { transparent: true, opacity: .05, roughness: 0, clearcoat: 1, clearcoatRoughness: 0, depthWrite: false });
  const rod = (pts, r, mat, p, n = 40) => { const m = mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map(v => V(...v))), n, r, 12), mat, 0, 0, 0, p); for (const e of [pts[0], pts[pts.length - 1]]) mesh(new THREE.SphereGeometry(r, 12, 10), mat, ...e, p); return m; };
  const R = .0472, shell = new THREE.SphereGeometry(R, 40, 20, 0, Math.PI * 2, 0, Math.PI / 2); shell.rotateX(Math.PI / 2);
  const eyes = [1, -1].map(y => {
    const e = new THREE.Group(); e.position.set(EYE[0], EYE[1] * y, EYE[2]); e.rotation.z = TURN * y; head.add(e);
    const c = new THREE.Group(); c.position.set(.004, 0, .002); e.add(c);
    const { m, u } = eyeball(), ball = mesh(new THREE.SphereGeometry(.045, 56, 40), m, 0, 0, 0, c);
    const lid = () => { const g = new THREE.Group(); g.rotation.order = 'XYZ'; c.add(g); mesh(shell, lidMat, 0, 0, 0, g); const k = mesh(new THREE.TorusGeometry(R, .0013, 8, 64), lidEdge, 0, 0, 0, g); k.castShadow = false; return g; };
    const up = lid(), lo = lid(); lo.scale.setScalar(.996);
    const rim = mesh(new THREE.TorusGeometry(.046, .0042, 16, 64), frame, .051, 0, -.001, e); rim.rotation.y = Math.PI / 2;
    const gl = mesh(new THREE.CircleGeometry(.045, 48), lens, .051, 0, -.001, e); gl.rotation.y = Math.PI / 2; gl.castShadow = gl.receiveShadow = false;
    rod([[.05, .047 * y, .004], [.03, .053 * y, .005], [-.03, .052 * y, .002], [-.052, .043 * y, -.004]], .0027, frame, e);
    const brow = new THREE.Group(); e.add(brow); rod([[.02, -.023, .05], [.024, 0, .0555], [.02, .023, .05]], .0046, browMat, brow, 20).castShadow = false;
    return { y, e, c, ball, u, up, lo, brow };
  });
  rod([[HX + .098, .024, HZ + .087], [HX + .105, 0, HZ + .094], [HX + .098, -.024, HZ + .087]], .0038, frame, head);

  // ---- nose and mouth
  for (const y of [1, -1]) { const m = mesh(new THREE.SphereGeometry(.0034, 14, 10), line, ...onFace(7.5 * y, .014, -.001), head); m.castShadow = false; }
  const mouth = mouthLine(head), gasp = new THREE.Group(); gasp.position.set(...onFace(0, -.0235, -.001)); gasp.rotation.y = 24 * D; head.add(gasp);
  { const m = mesh(new THREE.SphereGeometry(1, 28, 20), line, 0, 0, 0, gasp); m.scale.set(.0055, .02, .0155); m.castShadow = false; const t = mesh(new THREE.SphereGeometry(1, 20, 14), tongueMat, .0012, 0, -.0075, gasp); t.scale.set(.0048, .0115, .0055); t.castShadow = false; }

  // ---- red bow tie, soft cloth
  const tie = new THREE.Group(), wv = weave(), red = M('#c22a1a', { roughness: .85, clearcoat: 0, sheen: .5, sheenRoughness: .5, sheenColor: new THREE.Color('#e2604c'), bumpMap: wv, bumpScale: .6 }), side = THREE.DoubleSide; red.side = side;
  { const d = [Math.cos(-48 * D), 0, Math.sin(-48 * D)], o = [.12, 0, 0], r = reach(o, d); tie.position.set(o[0] + d[0] * (r + .007), 0, o[2] + d[2] * (r + .007)); tie.rotation.y = .42; b.add(tie); }
  const tieP = tie.position.clone(), tieQ = tie.quaternion.clone();
  for (const y of [1, -1]) mesh(sheet(30, 72, (u, a) => {
    const c = Math.cos(a), s = Math.sin(a), q = step(0, 1, u), H = (.0085 + .0225 * q ** .8) * (1 - .1 * step(.9, 1, u)), shut = Math.sqrt(Math.max(0, 1 - Math.max(0, (u - .82) / .18) ** 2));
    const T = (.0065 + .0065 * Math.sin(Math.PI * Math.min(1, u * 1.05)) ** .8) * (.12 + .88 * shut), fold = 1 + .3 * (1 - u) * Math.cos(s * 9);
    return [Math.sign(c) * Math.abs(c) ** .8 * T * fold, y * (.004 + .058 * u + .004 * Math.abs(s) * u), s * H * (.985 + .015 * shut)];
  }), red, 0, 0, 0, tie);
  { const k = mesh(sheet(24, 40, (u, a) => { const f = (u - .5) * Math.PI, e = Math.cos(f) ** .5; return [.0115 * e * Math.cos(a), .0098 * e * Math.sin(a) * (1 + .06 * Math.cos(f * 2)), .0135 * Math.sin(f)]; }), red.clone(), .002, 0, 0, tie); k.material.color.set('#a82416'); }

  // ---- the ridiculously tiny hat
  const hat = new THREE.Group(); hat.position.set(HX + .004, 0, 0); hat.position.z = reach([HX + .004, 0, .05], [0, 0, 1]) + .05 - .004; hat.scale.setScalar(1.3); head.add(hat);
  const cloth = M('#fffdf8', { emissive: '#fff4e2', emissiveIntensity: .13, roughness: .88, clearcoat: 0, sheen: .4, sheenColor: new THREE.Color('#fff'), bumpMap: wv, bumpScale: .3 });
  { const g = new THREE.LatheGeometry([[0, 0], [.0165, 0], [.0172, .001], [.0172, .021], [.0165, .0225], [0, .0225]].map(p => new THREE.Vector2(...p)), 40); g.rotateX(Math.PI / 2); mesh(g, cloth, 0, 0, 0, hat); }
  mesh(sheet(30, 96, (u, a) => { const f = u * Math.PI, r = .0268 * Math.sin(f) ** .75 * (1 + .075 * Math.cos(a * 8) * Math.sin(f) ** 2) + .0001; return [r * Math.cos(a), r * Math.sin(a), .0315 - .0145 * Math.cos(f)]; }), cloth, 0, 0, 0, hat).material.side = side;

  // ---- soft dark patch where he touches the floor. the film camera does this properly, so it hides it
  const blob = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { o: { value: 0 } }, vertexShader: 'varying vec2 v; void main(){ v = uv * 2. - 1.; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: 'varying vec2 v; uniform float o; void main(){ float d = max(0., 1. - length(v)); gl_FragColor = vec4(.16, .11, .06, o * d * d); }' }));
  root.add(blob);

  // ---- tongue. comes straight from the physics: where the tip is and if it's stuck to something
  const wetTongue = M('#ee7d86', { roughness: .35, clearcoat: .8, clearcoatRoughness: .2 }), tongue = new THREE.Group(), strip = mesh(new THREE.CylinderGeometry(.0085, .0115, 1, 20, 1, true), wetTongue, 0, 0, 0, tongue), tip = mesh(new THREE.SphereGeometry(1, 24, 18), wetTongue, 0, 0, 0, tongue);
  root.add(tongue); let run = null; const p0 = V(), p1 = V(), Y = V(0, 1, 0);
  function lick(x, far) {
    const t = run?.tongue; if (!t) return void (tongue.visible = false);
    const i = Math.min(t.out.length - 1, Math.max(0, Math.floor(x))), j = Math.min(t.out.length - 1, i + 1), k = x - i, out = t.out[i] + (t.out[j] - t.out[i]) * k; tongue.visible = out > .008; if (!tongue.visible) return;
    p1.set(...t.tip[i]).lerp(w.set(...t.tip[j]), k); p0.copy(gasp.position).sub(NECK).applyQuaternion(neck.quaternion).add(neck.position).applyQuaternion(b.quaternion).add(b.position); p1.z -= root.position.z;
    const d = w.copy(p1).sub(p0), L = d.length(), thin = 1 - .3 * Math.min(1, L / .34), hit = t.stuck[i] ? 1 : 0; d.normalize();
    strip.position.copy(p0).addScaledVector(d, L / 2); strip.quaternion.setFromUnitVectors(Y, d); strip.scale.set(thin * (1 + .6 * far), L, thin * (1 + .6 * far));
    tip.position.copy(p1); tip.quaternion.copy(strip.quaternion); tip.scale.set(.013 + .004 * hit, .013 - .004 * hit, .013 + .004 * hit).multiplyScalar(1 + .5 * far);
    gasp.visible = true; gasp.scale.setScalar(Math.max(.85, gasp.scale.x)); mouth({ mo: 1 });      // mouth open
  }

  // ---- acting
  let show = null; const inv = new THREE.Quaternion(), up = V(), Z = V(0, 0, 1), bend = new THREE.Quaternion(), c = V(), w = V(), eul = new THREE.Euler(0, 0, 0, 'ZYX');
  const load = r => {
    // a new recording the list doesn't know yet: read the list again first, so every angle of a try gets the same Frank. it's a small local file
    const id = r.meta?.id ?? '', saved = /^L\d/.test(id) && r.meta.tag !== 'timelapse';
    if (saved && !log.some(m => m.id === id)) try { const q = new XMLHttpRequest(); q.open('GET', LOG, false); q.send(); if (q.status === 200) log = lines(q.responseText); } catch {} else if (!saved) fetch(LOG).then(q => q.ok ? q.text() : '').then(t => { if (t) log = lines(t); }).catch(() => {});
    run = r; show = act(r, past(r, log));
  };
  // x: frame number (can be in between), cam: where the camera is, in sim axes
  // fov: together with the distance it says how small he is on screen. the smaller he is, the more his body acts. his legs and arms always stay true to the run
  function play(x, cam, fov = 34) {
    if (!show) return; const a = show.at(x);
    const far = step(.6, 1.25, cam.distanceTo(b.position) * Math.tan(fov * D / 2)), big = .3 + .7 * far, T = a.t;
    c.copy(cam).sub(b.position).applyQuaternion(inv.copy(b.quaternion).invert());      // camera, seen from his body
    let az = Math.atan2(c.y, c.x - HX); if (!show.posed && Math.abs(az) > 130 * D && az * a.sh < 0) az += (a.sh < 0 ? -2 : 2) * Math.PI;      // behind him: over the shoulder he picked
    const el = Math.atan2(c.z - HZ, Math.hypot(c.x - HX, c.y)), turn = az * (a.sh < 0 ? -1 : 1), front = show.posed ? 1 - step(28 * D, 70 * D, Math.abs(az)) : step(-130 * D, -95 * D, turn) * step(230 * D, 205 * D, turn), back = show.posed ? 0 : step(100 * D, 150 * D, Math.abs(az)), on = Math.max(0, a.cam) * front, off = Math.max(0, -a.cam), shy = az > 0 ? -1 : 1, twist = on * back * clamp(az * .15, 22 * D);      // from behind, his shoulders come round with him
    const hy = a.hy * D * (1 - on) * (1 - off) + on * clamp(az * (.5 + .2 * far), (24 + 22 * far + 22 * back) * D) + twist + off * shy * (20 + 24 * back) * D, hp = (a.hp - 7 * off * back) * D * (1 + far) * (1 - on) - on * clamp(el * .4, 13 * D);
    neck.quaternion.setFromEuler(eul.set((a.hr * (1 + far) + a.jit * big * 2.2 * Math.sin(T * 57)) * D, hp, hy)); const hop = a.bob * big * .011 * Math.abs(Math.sin(T * 9.5)), puff = 1 + a.br * (1 + 1.4 * far) + a.puff * big, sq = 1 + a.sq * big;
    chest.scale.set(1 + (puff - 1) * .4, puff * (1 - (sq - 1) * .5), puff * sq); chest.position.set(0, 0, hop + (sq - 1) * .04);
    chest.quaternion.setFromEuler(eul.set(a.hr * .7 * D * big, (-a.lean * big + a.diz * 5 * far * Math.cos(T * 5.2)) * D, twist));
    neck.position.copy(NECK).add(w.set(a.lean * -.0006, 0, a.up + a.lean * .0009).multiplyScalar(big)); neck.position.z += hop * 1.5 + (puff - 1) * .03;
    throat.position.copy(THROAT).sub(NECK).add(w.set(.0028, 0, -.0035).multiplyScalar(a.th));
    c.sub(neck.position).applyQuaternion(inv.copy(neck.quaternion).invert()).add(NECK);         // and from his head
    for (const o of eyes) {
      const L = o.y > 0, d = w.copy(c).sub(o.e.position), cy = clamp(Math.atan2(d.y, d.x) - TURN * o.y, .8), cp = clamp(Math.atan2(d.z, Math.hypot(d.x, d.y)), .55);
      const spin = 5.2 * a.t + (L ? 0 : 1.1), gy = (a.gy - hy * (1 - on)) * (1 - off) + off * shy * .6;
      let yaw = clamp(gy - TURN * o.y * .6, .62) * (1 - on) + cy * on, pit = clamp(a.gp + hp * .5, .45) * (1 - on) + cp * on;
      if (a.ec) { const k = a.ec * step(1.35, .95, Math.abs(Math.atan2(d.y, d.x))); yaw += (clamp(cy, .75) - yaw) * k; pit += (cp - pit) * k; }
      yaw += a.diz * (.32 * Math.sin(spin) - yaw); pit += a.diz * (.32 * Math.cos(spin) - pit);
      o.ball.rotation.set(0, -pit, yaw, 'ZYX'); o.u.uS.value = a.pup; o.u.uA.value.set(1, .24 - .35 * yaw, .32 - .35 * pit).normalize(); o.u.uB.value.set(1, -.24 - .35 * yaw, -.24 - .35 * pit).normalize();
      o.e.scale.setScalar(1 + a.eye * big);
      const shut = a.bk, up = (L ? a.upL : a.upR) + Math.max(-14, Math.min(8, pit / D * .35)) * (1 - a.diz), u = up + (-23 - up) * shut, lo = a.lo + Math.min(0, pit / D) * .8, l = lo + (-22 - lo) * shut;
      o.up.rotation.set(-a.tilt * D * o.y * (1 - shut), -Math.min(88, u) * D, 0); o.lo.rotation.set(0, Math.PI - Math.max(-88, l) * D, 0);
      o.brow.position.z = (L ? a.brL : a.brR) - .004 * shut; o.brow.rotation.x = -a.brT * o.y;
    }
    // the tie rides on both the chest and the head
    w.copy(tieP).sub(NECK).applyQuaternion(neck.quaternion).add(neck.position); tie.position.copy(tieP).multiply(chest.scale).applyQuaternion(chest.quaternion).add(chest.position).lerp(w, .7); tie.position.x += Math.max(0, hp) * .05;
    tie.quaternion.copy(chest.quaternion).slerp(neck.quaternion, .5).multiply(inv.setFromAxisAngle(w.set(1, 0, 0), a.tk * D)).multiply(tieQ);
    mouth(a); gasp.visible = a.mo > .03; gasp.scale.setScalar(Math.max(.01, a.mo * (1 + .5 * far)));
    hat.rotation.set(-.1 - a.ht + a.hk * D, .1 + a.hx, 0);
    // on his back, the drawn head is bigger than the physics one. lift the drawing so his face rests on the floor instead of in it
    let low = 0; const under = (x, y, z, r, flat) => { w.set(x, y, z).sub(NECK).applyQuaternion(neck.quaternion).add(neck.position).applyQuaternion(b.quaternion); if (flat) r *= Math.sqrt(Math.max(0, 1 - up.x * up.x)); low = Math.min(low, b.position.z + w.z - r); };
    up.set(0, 0, 1).applyQuaternion(inv.copy(b.quaternion).invert()).applyQuaternion(inv.copy(neck.quaternion).invert());
    for (const y of [1, -1]) { under(EYE[0] - .014, EYE[1] * y, EYE[2] - .008, .051); under(EYE[0] + .051, EYE[1] * y * 1.12, EYE[2], .05, true); under(EYE[0] + .02, EYE[1] * y, EYE[2] + .052, .006); }
    under(hat.position.x, 0, hat.position.z + .042, .034);
    root.position.z = b.position.z > -.05 && Math.abs(b.position.x) < 2.7 && b.position.y > -1.2 ? -low : 0;
    for (const s in paws) {
      const h = parts[s + '_hand'], paw = paws[s]; w.copy(paw.position).applyQuaternion(h.quaternion).add(h.position);
      up.set(0, 0, 1).applyQuaternion(inv.copy(h.quaternion).invert()); const ang = up.angleTo(Z), down = step(.055, .03, w.z) * step(-.03, .0, w.z) * step(80 * D, 55 * D, ang);
      paw.quaternion.identity().slerp(bend.setFromUnitVectors(Z, up), down);
      // the physics foot rests on its heel. lay the drawn one flat, unless he's pushing off
      const f = parts[s + '_foot'], sole = soles[s], fz = f.position.z; up.set(0, 0, 1).applyQuaternion(inv.copy(f.quaternion).invert());
      const flat = step(.046, .034, fz) * step(-.01, .015, fz) * step(45 * D, 28 * D, up.angleTo(Z)); sole.quaternion.identity().slerp(bend.setFromUnitVectors(Z, up), flat); sole.position.copy(up).multiplyScalar((.029 - fz) * flat);
    }
    lick(x, far);
    const z = b.position.z, over = Math.abs(b.position.x) < 2.65 && b.position.y > -1.1 && b.position.y < .75; blob.visible = over; blob.position.set(b.position.x, b.position.y, .003 - root.position.z); blob.scale.setScalar(.52 + z * .5); blob.material.uniforms.o.value = .75 * step(.42, .08, z);
  }
  // film light comes from many directions at once, so tiny sharp highlights would show up as dots
  const soften = () => { for (const m of [skin, lidMat]) m.clearcoatRoughness = .42; for (const o of eyes) o.ball.material.clearcoatRoughness = .4; };
  return { root, parts, load, play, soften, blob, eyes, head };
}
