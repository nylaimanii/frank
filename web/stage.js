// Plays one saved run in 3D. Used by the live page AND by the camera crew, so what you see is what gets filmed.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { makeFrank } from './frank.js';
import { makeKitchen } from './kitchen.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const sim2three = v => V(v.x, v.z, -v.y);
export const SHOTS = ['follow', 'wide', 'face', 'low', 'top', 'orbit', 'pov'];

export class Stage {
  constructor(canvas, { shadows = 2048, ratio = Math.min(2, devicePixelRatio) } = {}) {
    const r = this.r = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true });
    r.setPixelRatio(ratio); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.12;
    const s = this.scene = new THREE.Scene(); s.background = null; r.setClearColor(0, 0);   // the soft backdrop is css, see .stage
    s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), .04).texture; s.environmentIntensity = .5;
    const sun = this.sun = new THREE.DirectionalLight('#fff0d8', 2.5); sun.position.set(-1.8, 4.2, 3.4); sun.castShadow = true;
    sun.shadow.mapSize.set(shadows, shadows); Object.assign(sun.shadow.camera, { left: -3.3, right: 3.3, top: 2.4, bottom: -2.4, near: .5, far: 10 }); sun.shadow.radius = 5; sun.shadow.bias = -.0004; sun.shadow.normalBias = .01; s.add(sun);
    s.add(new THREE.HemisphereLight('#fff3df', '#d6b48c', .5));
    const w = this.world = new THREE.Group(); w.rotation.x = -Math.PI / 2; s.add(w);
    this.frank = makeFrank(); w.add(this.frank.root);
    this.kitchen = makeKitchen(); w.add(this.kitchen.group);
    const mk = new THREE.MeshBasicMaterial({ color: '#d8472b', transparent: true, opacity: .85 });
    this.marker = new THREE.Group(); w.add(this.marker);
    this.marker.add(new THREE.Mesh(new THREE.RingGeometry(.125, .15, 48), mk)); const dot = new THREE.Mesh(new THREE.CircleGeometry(.03, 24), mk); this.marker.add(dot);
    this.cam = new THREE.PerspectiveCamera(35, 16 / 9, .02, 40);
    this.shot = 'follow'; this.run = null; this.zoom = 1;
  }
  size(w, h) { this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); }

  load(run) {
    const n = run.pos.length, hold = Math.round(run.fps * .35);
    // stop feelings from flickering: each one lasts at least a third of a second
    const f = run.feel.slice(); let start = 0;
    for (let i = 1; i < n; i++) if (f[i] !== f[start]) { if (i - start < hold && start > 0) for (let j = start; j < i; j++) f[j] = f[start - 1]; start = i; }
    this.feelStart = [0]; for (let i = 1; i < n; i++) this.feelStart[i] = f[i] === f[i - 1] ? this.feelStart[i - 1] : i;
    this.feel = f;
    const head = run.quat.map(q => { const a = V(1, 0, 0).applyQuaternion(new THREE.Quaternion(q[0][1], q[0][2], q[0][3], q[0][0])); return [a.x, a.y, 0]; });
    const smooth = (a, k) => { const o = a.map(v => v.slice()); for (let p = 0; p < 2; p++) { for (let i = 1; i < n; i++) for (let j = 0; j < 3; j++) o[i][j] = o[i - 1][j] + (o[i][j] - o[i - 1][j]) * k; for (let i = n - 2; i >= 0; i--) for (let j = 0; j < 3; j++) o[i][j] = o[i + 1][j] + (o[i][j] - o[i + 1][j]) * k; } return o; };
    const spot = run.pos.map(p => [p[0][0], p[0][1], Math.max(.1, p[0][2])]);   // don't chase him off the edge
    this.path = smooth(spot, .07); this.near = smooth(spot, .2); this.head = smooth(head, .06);
    this.run = run; this.dur = (n - 1) / run.fps;
  }

  seek(t) {
    const R = this.run; if (!R) return; const x = Math.min(this.dur, Math.max(0, t)) * R.fps, i = Math.min(R.pos.length - 2, Math.floor(x)), k = x - i;
    const A = V(), B = V(), qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
    R.bodies.forEach((n, b) => {
      const g = this.frank.parts[n]; g.position.copy(A.set(...R.pos[i][b]).lerp(B.set(...R.pos[i + 1][b]), k));
      const p = R.quat[i][b], q = R.quat[i + 1][b]; g.quaternion.copy(qa.set(p[1], p[2], p[3], p[0]).slerp(qb.set(q[1], q[2], q[3], q[0]), k));
    });
    const body = this.frank.parts.frank, tg = R.target[i];
    const to = V(tg[0], tg[1], .05).sub(body.position).applyQuaternion(body.quaternion.clone().invert());
    const cl = (v, m) => Math.max(-m, Math.min(m, v)), s0 = this.feelStart[i];
    this.frank.face(this.feel[i], s0 ? this.feel[s0 - 1] : this.feel[i], (x - s0) / R.fps, t, [cl(Math.atan2(to.y, to.x), .45), cl(-Math.atan2(to.z, Math.hypot(to.x, to.y)), .3)]);
    this.marker.position.set(tg[0], tg[1], .004); this.marker.scale.setScalar(1 + .08 * Math.sin(t * 5));
    this.camera(t, i, k);
  }

  camera(t, i, k) {
    const mix = a => V(...a[i]).lerp(V(...a[i + 1]), k), p = mix(this.path), q = mix(this.near), h = mix(this.head); h.z = 0; h.normalize();
    let pos, at, fov = 34; this.frank.root.visible = true;
    switch (this.shot) {
      case 'wide': pos = V(p.x * .25, -4.5, 1.75); at = V(p.x * .3, .25, .3); fov = 35; break;
      case 'face': pos = q.clone().addScaledVector(h, 1.15).add(V(-.12 * h.y, .12 * h.x - .1, .2)); at = q.clone().addScaledVector(h, .08).add(V(0, 0, .09)); fov = 27; break;
      case 'low': pos = V(p.x - .55, p.y - 1.15, .07); at = q.clone().add(V(0, 0, .1)); fov = 34; break;
      case 'top': pos = V(p.x, p.y - .5, 2.4); at = p.clone(); break;
      case 'orbit': { const a = -1.4 + t * .45; pos = V(q.x + 1.25 * Math.cos(a), q.y + 1.25 * Math.sin(a), .55); at = q.clone().add(V(0, 0, .06)); break; }
      case 'pov': pos = q.clone().addScaledVector(h, .26).add(V(0, 0, .16)); at = pos.clone().add(h).add(V(0, 0, -.12)); fov = 75; this.frank.root.visible = false; break;
      default: pos = V(p.x * .93 + .15, p.y - 1.75, .72); at = p.clone().add(V(0, .12, .12));
    }
    pos.z = Math.max(.05, pos.z); if (pos.y > .6 && pos.y < 1.45 && Math.abs(pos.x) < 2.8) pos.z = Math.max(.85, pos.z);
    const c = this.cam; c.position.copy(sim2three(pos)); c.fov = fov / this.zoom; c.updateProjectionMatrix(); c.lookAt(sim2three(at));
  }
  draw() { this.r.render(this.scene, this.cam); }
}
