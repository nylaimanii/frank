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
  constructor(canvas, { shadows = 2048, ratio = Math.min(2, devicePixelRatio), film = 0 } = {}) {
    const r = this.r = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true });
    r.setPixelRatio(ratio); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.12;
    const s = this.scene = new THREE.Scene(); s.background = null; r.setClearColor(0, 0);   // the soft backdrop is css, see .stage
    s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), .04).texture; s.environmentIntensity = .5;
    const sun = this.sun = new THREE.DirectionalLight('#fff0d8', 2.5); sun.position.set(-1.8, 4.2, 3.4); sun.castShadow = true;
    sun.shadow.mapSize.set(shadows, shadows); Object.assign(sun.shadow.camera, { left: -3.3, right: 3.3, top: 2.4, bottom: -2.4, near: .5, far: 10 }); sun.shadow.radius = 5; sun.shadow.bias = -.0004; sun.shadow.normalBias = .01; s.add(sun);
    const sky = this.sky = new THREE.HemisphereLight('#fff3df', '#ffe0b4', .95); s.add(sky);
    this.film = film; if (film) this.filmLights(shadows);
    const w = this.world = new THREE.Group(); w.rotation.x = -Math.PI / 2; s.add(w);
    this.frank = makeFrank(); w.add(this.frank.root);
    this.kitchen = makeKitchen(); w.add(this.kitchen.group);
    const mk = new THREE.MeshBasicMaterial({ color: '#d8472b', transparent: true });
    this.marker = new THREE.Group(); w.add(this.marker);
    this.marker.add(new THREE.Mesh(new THREE.RingGeometry(.125, .15, 48), mk)); const dot = new THREE.Mesh(new THREE.CircleGeometry(.03, 24), mk); this.marker.add(dot);
    this.cam = new THREE.PerspectiveCamera(35, 16 / 9, .02, 40);
    this.shot = 'follow'; this.run = null; this.zoom = 1;
  }
  size(w, h) { this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); }

  // cut = {from, to, at}: which piece is being filmed and when it goes wrong. the page doesn't need it
  load(run, cut) {
    const n = run.pos.length; this.kitchen.load(run); this.frank.load(run);     // works out his acting for the whole run, see acting.js
    this.cut = cut; this.cams = null;
    this.run = run; this.dur = (n - 1) / run.fps;
  }

  seek(t) {
    const R = this.run; if (!R) return; const x = Math.min(this.dur, Math.max(0, t)) * R.fps, i = Math.min(R.pos.length - 2, Math.floor(x)), k = x - i;
    this.kitchen.seek(x, t);                          // food, stove, steam
    const A = V(), B = V(), qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
    R.bodies.forEach((n, b) => {
      const g = this.frank.parts[n]; g.position.copy(A.set(...R.pos[i][b]).lerp(B.set(...R.pos[i + 1][b]), k));
      const p = R.quat[i][b], q = R.quat[i + 1][b]; g.quaternion.copy(qa.set(p[1], p[2], p[3], p[0]).slerp(qb.set(q[1], q[2], q[3], q[0]), k));
    });
    const tg = R.target[i];
    this.marker.position.set(tg[0], tg[1], .004); this.marker.scale.setScalar(1 + .08 * Math.sin(t * 5));
    this.camera(t, i, k); const c = this.cam.position; this.frank.play(x, V(c.x, -c.z, c.y), this.cam.fov);     // camera goes first, so he can look at it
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

  // ---- film quality. each frame is really `film` frames averaged, with the sun, the sky and the lens moved a hair each time.
  // that gives soft shadows, dark corners where things touch, smooth edges and a bit of blur behind him on face shots. too slow for the live page
  filmLights(shadows) {
    const d = this.dome = new THREE.DirectionalLight('#fff1dc', 1.3), c = d.shadow.camera; d.castShadow = true; d.shadow.mapSize.set(shadows, shadows); Object.assign(c, { left: -3.4, right: 3.4, top: 3.4, bottom: -3.4, near: .5, far: 12 }); d.shadow.bias = -.0006; d.shadow.normalBias = .012; d.shadow.radius = 3; this.scene.add(d);
    this.sky.intensity = .6; this.scene.environmentIntensity = .36; this.sunAt = this.sun.position.clone();
    const pass = (frag, blending, tone) => { const m = new THREE.ShaderMaterial({ uniforms: { map: { value: null }, k: { value: 1 } }, depthTest: false, depthWrite: false, transparent: true, blending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, toneMapped: tone, vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: frag }); const q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m), sc = new THREE.Scene(); q.frustumCulled = false; sc.add(q); return { m, sc }; };
    this.addUp = pass('uniform sampler2D map; uniform float k; varying vec2 v; void main(){ vec4 c = texture2D(map, v); gl_FragColor = vec4(min(c.rgb, vec3(6.)), c.a) * k; }', THREE.CustomBlending, false);
    this.develop = pass('uniform sampler2D map; varying vec2 v; void main(){ vec4 c = texture2D(map, v); float a = clamp(c.a, 0., 1.); gl_FragColor = vec4(c.rgb / max(a, 1e-4), 1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\ngl_FragColor = vec4(gl_FragColor.rgb * a, a); }', THREE.NoBlending, true);
    this.flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  }
  draw() {
    const { r, scene, cam, film: N } = this; if (!N) return r.render(scene, cam);
    const w = r.domElement.width, h = r.domElement.height, T = o => new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, ...o });
    if (this.one?.width !== w || this.one?.height !== h) { this.one?.dispose(); this.sum?.dispose(); this.one = T({ samples: 4 }); this.sum = T({ depthBuffer: false }); }
    if (!this.soft) { this.soft = true; this.frank.soften(); }
    const home = cam.position.clone(), turn = cam.quaternion.clone(), X = V(1, 0, 0).applyQuaternion(turn), Y = V(0, 1, 0).applyQuaternion(turn), F = V(0, 0, -1).applyQuaternion(turn);
    const him = this.frank.eyes[0].e.getWorldPosition(V()).add(this.frank.eyes[1].e.getWorldPosition(V())).multiplyScalar(.5), far = Math.max(.3, him.sub(home).dot(F)), look = home.clone().addScaledVector(F, far), lens = this.shot === 'face' ? .008 : 0;
    this.frank.blob.visible = false; const auto = r.autoClear; r.setRenderTarget(this.sum); r.clear();
    for (let i = 0; i < N; i++) {
      const u = (i + .5) / N, a = i * 2.39996, q = Math.sqrt(u), b = (i * .7548777 + .5) % 1, c = (i * .5698403 + .5) % 1;
      this.sun.position.copy(this.sunAt).add(V(Math.cos(a) * q * .3, 0, Math.sin(a) * q * .3));
      const e = Math.sqrt(1 - u * .93), z = Math.sqrt(1 - e * e); this.dome.position.set(Math.cos(a) * e * 5.5 * (z < .05 ? 0 : 1), Math.max(.12, z) * 5.5, Math.sin(a) * e * 5.5);
      const p = b * 2 * Math.PI, l = lens * Math.sqrt(c); cam.position.copy(home).addScaledVector(X, Math.cos(p) * l).addScaledVector(Y, Math.sin(p) * l); if (l) cam.lookAt(look);
      cam.setViewOffset(w, h, b - .5, c - .5, w, h);
      r.autoClear = true; r.setRenderTarget(this.one); r.render(scene, cam);
      r.autoClear = false; r.setRenderTarget(this.sum); this.addUp.m.uniforms.map.value = this.one.texture; this.addUp.m.uniforms.k.value = 1 / N; r.render(this.addUp.sc, this.flat);
    }
    cam.clearViewOffset(); cam.position.copy(home); cam.quaternion.copy(turn); cam.updateMatrixWorld(); this.sun.position.copy(this.sunAt);
    r.setRenderTarget(null); r.clear(); this.develop.m.uniforms.map.value = this.sum.texture; r.render(this.develop.sc, this.flat); r.autoClear = auto;
  }
}
