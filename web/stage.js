// Plays one saved run in 3D. Used by the live page AND by the camera crew, so what you see is what gets filmed.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { makeFrank } from './frank.js';
import { makeKitchen } from './kitchen.js';
import { Cameras, SHOTS, MOVES } from './camera.js';   // every camera move lives there

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const sim2three = v => V(v.x, v.z, -v.y);
export { SHOTS, MOVES };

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

  // cut = {from, to, at}: which piece is being filmed and when it goes wrong. the page doesn't need it
  load(run, cut) {
    const n = run.pos.length, hold = Math.round(run.fps * .35);
    // stop feelings from flickering: each one lasts at least a third of a second
    const f = run.feel.slice(); let start = 0;
    for (let i = 1; i < n; i++) if (f[i] !== f[start]) { if (i - start < hold && start > 0) for (let j = start; j < i; j++) f[j] = f[start - 1]; start = i; }
    this.feelStart = [0]; for (let i = 1; i < n; i++) this.feelStart[i] = f[i] === f[i - 1] ? this.feelStart[i - 1] : i;
    this.feel = f;
    this.cut = cut; this.cams = null;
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
    const c = this.cam; if (!this.cams || this.cams.aspect !== c.aspect) this.cams = new Cameras(this.run, { cut: this.cut, aspect: c.aspect });
    const v = this.cams.at_(this.shot, i, k); this.frank.root.visible = !v.hide; this.set(v.set);
    c.position.copy(sim2three(V(...v.pos))); c.fov = v.fov / this.zoom; c.updateProjectionMatrix(); c.lookAt(sim2three(V(...v.at)));
  }
  // the fridge cam: take the fridge away and shoot from inside a liner, like a real film set
  set(name) {
    if (!this.liner && !name) return; const f = this.kitchen.props.fridge.group;
    if (!this.liner) { const m = new THREE.MeshStandardMaterial({ color: '#fbf6ea', roughness: .5, side: THREE.DoubleSide }), g = this.liner = new THREE.Group(); this.world.add(g);
      const wall = (w, d, h, x, y, z) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, d, h), m); b.position.set(x, y, z); g.add(b); };
wall(.03, .6, .7, -2.49, .96, .35); wall(.03, .6, .7, -1.87, .96, .35); wall(.65, .6, .03, -2.18, .96, .7); wall(.65, .6, .03, -2.18, .96, .015); }
    this.liner.visible = name === 'fridge'; f.visible = name !== 'fridge';
  }
  draw() { this.r.render(this.scene, this.cam); }
}
