// What Frank looks like. Follows the physics bodies, plus a face with feelings.
// Sim axes: x forward, y left, z up.
import * as THREE from 'three';

const M = (color, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: .5, clearcoat: .35, clearcoatRoughness: .45, ...o });
const skin = M('#7cb85a'), skinDark = M('#649f47'), cream = M('#f3ecc4', { roughness: .65 }), pad = M('#f0a35e');
const white = M('#fffdf7', { roughness: .18, clearcoat: 1 }), black = M('#191512', { roughness: .15, clearcoat: 1 });
const blush = new THREE.MeshStandardMaterial({ color: '#f08a7c', roughness: .9, transparent: true, opacity: .75 });
const mouthMat = new THREE.MeshStandardMaterial({ color: '#4a2a22', roughness: .7 });
const tongueMat = M('#ef7f86');

export function mesh(geo, mat, x = 0, y = 0, z = 0, p) {
  const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; if (p) p.add(m); return m;
}
const ball = (r, mat, x, y, z, p) => mesh(new THREE.SphereGeometry(r, 32, 24), mat, x, y, z, p);
function limb(a, b, r0, r1, mat, p) {          // soft tapered tube
  const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A);
  const m = mesh(new THREE.CylinderGeometry(r1, r0, d.length(), 24), mat, 0, 0, 0, p);
  m.position.copy(A).addScaledVector(d, .5);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
  ball(r0, mat, ...a, p); ball(r1, mat, ...b, p);
}
const tube = (pts, r, mat, p) => {
  const c = new THREE.CatmullRomCurve3(pts.map(v => new THREE.Vector3(...v)));
  const g = new THREE.Group(); p.add(g);
  const m = mesh(new THREE.TubeGeometry(c, 40, r, 10), mat, 0, 0, 0, g); m.castShadow = false;
  for (const e of [pts[0], pts[pts.length - 1]]) ball(r, mat, ...e, g).castShadow = false;
  return g;
};

// head shape helper: point on the front of the head for a side angle and height
const HX = .105, HZ = .055, RX = .132, RY = .135, RZ = .088;
const onHead = (deg, z, out = 1.0) => {
  const a = deg * Math.PI / 180, k = Math.sqrt(Math.max(0, 1 - (z / RZ) ** 2)) * out;
  return [HX + RX * k * Math.cos(a), RY * k * Math.sin(a), HZ + z];
};

export function makeFrank() {
  const parts = {}, root = new THREE.Group();
  for (const n of ['frank', 'l_thigh', 'l_shin', 'l_foot', 'l_arm', 'l_hand', 'r_thigh', 'r_shin', 'r_foot', 'r_arm', 'r_hand'])
    root.add(parts[n] = new THREE.Group());

  // ---- body
  const b = parts.frank;
  ball(1, skin, 0, 0, 0, b).scale.set(.18, .14, .1);
  ball(1, cream, .012, 0, -.012, b).scale.set(.168, .126, .096);
  ball(1, skin, HX, 0, HZ, b).scale.set(RX, RY, RZ);
  ball(1, cream, HX + .002, 0, HZ - .012, b).scale.set(RX * .985, RY * .97, RZ * .93);
  for (const [x, y, r] of [[-.08, .05, .02], [-.11, -.02, .024], [-.05, -.06, .017], [-.03, .01, .014]]) {
    const z = .1 * Math.sqrt(Math.max(0, 1 - (x / .18) ** 2 - (y / .14) ** 2));
    ball(1, skinDark, x, y, z - .002, b).scale.set(r, r, .006);
  }

  // ---- limbs
  for (const s of ['l', 'r']) {
    const y = s === 'l' ? 1 : -1;
    limb([0, 0, 0], [.125, .045 * y, 0], .05, .034, skin, parts[s + '_thigh']);
    limb([0, 0, 0], [-.125, 0, -.055], .03, .021, skin, parts[s + '_shin']);
    const f = parts[s + '_foot'];
    for (const t of [-1, 0, 1]) {
      const tip = [.135 - Math.abs(t) * .015, .012 * y + t * .05, -.016];
      limb([0, 0, -.006], tip, .017, .011, skin, f);
      ball(1, pad, ...tip, f).scale.set(.021, .021, .014);
    }
    const web = new THREE.Shape(); web.moveTo(0, 0); web.lineTo(.105, .055); web.quadraticCurveTo(.1, 0, .105, -.055); web.lineTo(0, 0);
    mesh(new THREE.ExtrudeGeometry(web, { depth: .005, bevelEnabled: false }), skinDark, 0, .012 * y, -.021, f);
    limb([0, 0, 0], [-.01, .03 * y, -.055], .027, .02, skin, parts[s + '_arm']);
    const h = parts[s + '_hand'];
    limb([0, 0, 0], [.02, 0, -.045], .02, .015, skin, h);
    for (const t of [-1, 0, 1]) {
      const tip = [.055 - Math.abs(t) * .01, t * .026, -.063];
      limb([.018, 0, -.05], tip, .011, .008, skin, h);
      ball(1, pad, ...tip, h).scale.set(.014, .014, .011);
    }
  }

  // ---- face
  const eyes = [];
  for (const y of [1, -1]) {
    const e = new THREE.Group(); e.position.set(HX + .045, .068 * y, HZ + .083); e.rotation.z = .16 * y; b.add(e);
    ball(.052, skin, -.014, 0, -.008, e);
    ball(.045, white, .004, 0, .002, e);
    const look = new THREE.Group(); look.position.set(.004, 0, .002); e.add(look);
    const pupil = ball(1, black, .034, 0, 0, look); pupil.scale.set(.014, .025, .027); pupil.castShadow = false;
    const glint = ball(.0075, new THREE.MeshBasicMaterial({ color: '#fff' }), .046, .007, .01, look); glint.castShadow = false;
    const glint2 = ball(.0035, glint.material, .0465, -.007, -.008, look); glint2.castShadow = false;
    // eyelids are half shells that rotate over the eye
    const lidG = new THREE.SphereGeometry(.0475, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2); lidG.rotateX(Math.PI / 2);
    const lid = mesh(lidG, skin, .004, 0, .002, e), low = mesh(lidG, skin, .004, 0, .002, e);
    // little round glasses
    const rim = mesh(new THREE.TorusGeometry(.046, .0045, 14, 48), M('#3a2418', { roughness: .2, clearcoat: 1 }), .05, 0, -.001, e); rim.rotation.y = Math.PI / 2;
    const lens = mesh(new THREE.CircleGeometry(.045, 40), new THREE.MeshPhysicalMaterial({ color: '#fff', transparent: true, opacity: .1, roughness: 0, clearcoat: 1 }), .05, 0, -.001, e);
    lens.rotation.y = Math.PI / 2; lens.castShadow = false;
    const brow = tube([[.012, -.024, .046], [.017, 0, .052], [.012, .024, .046]], .0045, skinDark, e);
    eyes.push({ e, y, look, pupil, glint, glint2, lid, low, brow });
  }
  const frame = M('#3a2418', { roughness: .2, clearcoat: 1 });
  tube([[HX + .098, .024, HZ + .086], [HX + .104, 0, HZ + .093], [HX + .098, -.024, HZ + .086]], .004, frame, b);

  const cheeks = [1, -1].map(y => { const c = ball(1, blush, ...onHead(50 * y, -.012, 1.0), b); c.scale.set(.007, .019, .014); c.rotation.z = 50 * y * Math.PI / 180; c.castShadow = false; return c; });
  for (const y of [1, -1]) ball(.0035, mouthMat, ...onHead(7 * y, .022, 1.0), b).castShadow = false;

  const arc = (half, mid, end, n = 14) => Array.from({ length: n + 1 }, (_, i) => { const u = i / n * 2 - 1; return onHead(u * half, mid + (end - mid) * u * u, 1.005); });
  const openMouth = (w, h, z) => {
    const g = new THREE.Group(); b.add(g);
    const m = ball(1, mouthMat, ...onHead(0, z, .985), g); m.scale.set(.012, w, h); m.castShadow = false;
    const t = ball(1, tongueMat, ...onHead(0, z - h * .45, .995), g); t.scale.set(.008, w * .6, h * .4); t.castShadow = false;
    return g;
  };
  const grin = new THREE.Group(); b.add(grin);
tube(arc(56, -.034, .014), .0046, mouthMat, grin);
  const mouths = {
    happy: grin,
    smug: tube(Array.from({ length: 15 }, (_, i) => { const u = i / 14 * 2 - 1; return onHead(u * 36, -.018 + .012 * u * u + .010 * u, 1.005); }), .0042, mouthMat, b),
    focus: tube(arc(30, -.016, -.008), .0042, mouthMat, b),
    sad: tube(arc(26, -.010, -.030), .0045, mouthMat, b),
    panic: openMouth(.026, .021, -.024),
    dizzy: tube(Array.from({ length: 25 }, (_, i) => { const u = i / 24 * 2 - 1; return onHead(u * 32, -.018 + .005 * Math.sin(u * 11), 1.005); }), .0042, mouthMat, b),
  };

  // ---- outfit
  const red = M('#d8472b', { roughness: .75, clearcoat: 0 }), redDark = M('#b23620', { roughness: .8, clearcoat: 0 });
  const tie = new THREE.Group(); tie.position.set(HX + .105, 0, -.028); tie.rotation.y = .5; b.add(tie);
  for (const y of [1, -1]) {
    const c = mesh(new THREE.ConeGeometry(.03, .058, 28), red, 0, .031 * y, 0, tie); c.scale.set(.55, 1, 1); c.rotation.x = y > 0 ? Math.PI : 0;
    const cap = ball(1, red, 0, .058 * y, 0, tie); cap.scale.set(.0165, .008, .03);
    for (const [dy, dz] of [[.04, .009], [.05, -.008]]) ball(.0035, cream, .0135, dy * y, dz, tie).castShadow = false;
  }
  ball(1, redDark, .003, 0, 0, tie).scale.set(.014, .012, .014);

  // the ridiculously tiny hat
  const hat = new THREE.Group(); hat.position.set(HX + .02, .008, HZ + .081); hat.rotation.set(-.22, .12, 0); hat.scale.setScalar(1.15); b.add(hat);
  const cloth = M('#fffaf0', { roughness: .85, clearcoat: 0 });
  const band = mesh(new THREE.CylinderGeometry(.017, .016, .022, 28), cloth, 0, 0, .011, hat); band.rotation.x = Math.PI / 2;
  for (let i = 0; i < 6; i++) ball(.0125, cloth, .0125 * Math.cos(i * 1.047), .0125 * Math.sin(i * 1.047), .027, hat);
  ball(.0155, cloth, 0, 0, .032, hat);

  // ---- feelings floating around him
  const fx = new THREE.Group(); root.add(fx);
  const tearM = new THREE.MeshPhysicalMaterial({ color: '#8fd0ee', roughness: .1, clearcoat: 1, transparent: true, opacity: .9 });
  const dropG = new THREE.LatheGeometry([[0, 0], [.008, .004], [.0105, .011], [.008, .018], [.003, .027], [0, .032]].map(p => new THREE.Vector2(...p)), 20); dropG.rotateX(Math.PI / 2);
  const drops = [0, 1].map(() => { const m = mesh(dropG, tearM, 0, 0, 0, fx); m.castShadow = false; return m; });
  // [upper lid, lower lid] 0 = open, 1 = shut. brow tilt + = worried, - = determined
  const FACE = {
    focus: { lid: .28, low: .05, brow: -.12, up: 0, pupil: 1 },
    happy: { lid: .12, low: .42, brow: .05, up: .006, pupil: 1.12 },
    smug: { lid: .5, low: .1, brow: 0, up: .002, pupil: 1 },
    sad: { lid: .38, low: 0, brow: .42, up: .002, pupil: 1.18 },
    panic: { lid: 0, low: 0, brow: .28, up: .013, pupil: .6 },
    dizzy: { lid: .1, low: .1, brow: .2, up: .004, pupil: 1 },
  };

  // feel: name, w: seconds since this feeling started, t: clock, look: [yaw,pitch]
  function face(feel, prev, w, t, look = [0, 0]) {
    const F = FACE[feel] || FACE.focus, P = FACE[prev] || F, k = Math.min(1, w / .18), e = k * k * (3 - 2 * k);
    const mix = n => P[n] + (F[n] - P[n]) * e;
    const bl = (t * .29) % 1, blink = feel === 'panic' || feel === 'dizzy' ? 0 : bl < .035 ? Math.sin(bl / .035 * Math.PI) : 0;
    const diz = feel === 'dizzy';
    for (const o of eyes) {
      const lid = Math.max(mix('lid'), blink);
      o.lid.rotation.y = -Math.PI * .5 + Math.PI * .5 * (lid * 1.05) + .1;
      o.low.rotation.y = -Math.PI * .5 - Math.PI * .5 * mix('low') - .15;
      o.low.rotation.x = 0; o.lid.scale.setScalar(1);
      o.low.visible = mix('low') > .03;
      
      const s = mix('pupil'); o.pupil.scale.set(.014, .025 * s, .027 * s);
      diz ? o.look.rotation.set(0, .3 * Math.sin(t * 5 + o.y), .3 * Math.cos(t * 5 + o.y)) : o.look.rotation.set(0, look[1], look[0]);
      o.brow.position.z = mix('up'); o.brow.rotation.x = -mix('brow') * o.y;
      if (feel === 'smug' && o.y > 0) o.brow.position.z += .012 * e;
    }
    for (const n in mouths) mouths[n].visible = n === (mouths[feel] ? feel : 'focus');
    for (const c of cheeks) c.material.opacity = feel === 'happy' || feel === 'smug' ? .9 : .6;

    const p = b.position;
    drops.forEach((m, i) => {
      m.visible = feel === 'sad';
      const u = (t * .55 + i * .5) % 1, q = new THREE.Vector3(HX + .1, (i ? -1 : 1) * .085, HZ + .05).applyQuaternion(b.quaternion).add(p);
      m.position.set(q.x, q.y, Math.max(.01, q.z - u * u * .16)); m.scale.setScalar(.7 * Math.min(1, u * 4));
    });
  }
  return { root, parts, face, fx };
}
