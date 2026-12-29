// Every camera move. Plain math, no three.js, so `node film.mjs --check` can test all of it without a browser.
// Sim axes: x along the counter, y toward the back, z up. Front of the kitchen is -y, and we always shoot from there,
// so left stays left. A "cut" is {from, to, at}: the piece being filmed, and the moment it goes wrong.
export const SHOTS = ['follow', 'wide', 'face', 'low', 'top', 'orbit', 'pov'];                                  // buttons on the page
export const MOVES = ['lock', 'spot', 'push', 'whip', 'crash', 'shoulder', 'counter', 'plate', 'fridge', 'board', 'pan', 'tip', 'near', 'nearlow', 'nearface'];      // the camera crew's own

// the intro. the only posed thing we film: how he sits at the end of a run he passed, standing still, facing front, and the camera drifts a little.
// [what to look at, where the camera is from there, how much fits top to bottom]. all in his own directions: forward, his left, up
export const POSE = { pose_front: [[.03, 0, .03], [1, 0, .14], .5], pose_side: [[.02, 0, .03], [.06, 1, .1], .5], pose_orbit: [[.02, 0, .03], [1, 0, .2], .54], pose_glasses: [[.16, 0, .125], [1, .22, .1], .22], pose_eyes: [[.15, .068, .135], [1, .3, .05], .13],
  pose_tie: [[.2, 0, -.02], [1, -.3, .06], .17], pose_hat: [[.11, .008, .14], [-.8, .75, .3], .2], pose_hands: ['l_hand', [1, .45, .5], .15, [.03, .01, -.04]], pose_legs: ['l_shin', [-.12, 1, .15], .3, [-.08, 0, -.02]], pose_belly: [[.09, .01, -.075], [1, .12, -.02], .19] };
export function poseRun(run, secs = 16) {
  const L = run.pos.length - 1, [w, x, y, z] = run.quat[L][0], turn = -Math.PI / 2 - Math.atan2(2 * (x * y + w * z), 1 - 2 * (y * y + z * z)), c = Math.cos(turn), s = Math.sin(turn), h = [Math.cos(turn / 2), Math.sin(turn / 2)], o = run.pos[L][0], home = [0, -.5];
  const pos = run.pos[L].map(p => [home[0] + c * (p[0] - o[0]) - s * (p[1] - o[1]), home[1] + s * (p[0] - o[0]) + c * (p[1] - o[1]), p[2]]), quat = run.quat[L].map(q => [h[0] * q[0] - h[1] * q[3], h[0] * q[1] - h[1] * q[2], h[0] * q[2] + h[1] * q[1], h[0] * q[3] + h[1] * q[0]]);
  const n = secs * run.fps + 1, all = v => Array(n).fill(v); return { meta: { id: 'pose', attempt: 0, events: [] }, fps: run.fps, bodies: run.bodies, pos: all(pos), quat: all(quat), feel: all('calm'), target: all([0, -3]), calm: all(100), got: all(0), posed: true };
}

export const COUNTER = { x: [-1.75, 2.75], y: [.62, 1.35], z: [0, .37] }, FRIDGE = { x: [-2.52, -1.84], y: [.62, 1.32], z: [0, 1.1] };
const PLATE_AT = lesson => [lesson >= 11 ? -.01 : 2.1, .78, .38], FACE_Z = .09, D = Math.PI / 180;
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], mul = (a, k) => a.map(v => v * k);
const len = a => Math.hypot(...a), norm = a => mul(a, 1 / (len(a) || 1)), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const mix = (a, b, k) => Array.isArray(a) ? a.map((v, i) => v + (b[i] - v) * k) : a + (b - a) * k;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = k => { k = clamp(k, 0, 1); return k * k * k * (k * (k * 6 - 15) + 10); };

// smooth forwards then backwards, so the camera never lags behind him
function smooth(a, k) {
  const o = a.map(v => v.slice()), n = o.length, m = o[0].length;
  for (let p = 0; p < 2; p++) { for (let i = 1; i < n; i++) for (let j = 0; j < m; j++) o[i][j] = mix(o[i - 1][j], o[i][j], k); for (let i = n - 2; i >= 0; i--) for (let j = 0; j < m; j++) o[i][j] = mix(o[i + 1][j], o[i][j], k); }
  return o;
}
const basis = (pos, at) => { const f = norm(sub(at, pos)), r = norm(cross(f, [0, 0, 1])); return { f, r, u: cross(r, f) }; };
// where a point lands on screen. -1..1 is inside the frame.
export function project(c, p, aspect) { const { f, r, u } = basis(c.pos, c.at), d = sub(p, c.pos), z = dot(d, f), h = Math.tan(c.fov * D / 2); return z < .02 ? [9, 9, z] : [dot(d, r) / z / h / aspect, dot(d, u) / z / h, z]; }

export class Cameras {
  constructor(run, { cut, aspect = 16 / 9 } = {}) {
    const n = run.pos.length; this.run = run; this.n = n; this.fps = run.fps; this.dur = (n - 1) / run.fps; this.aspect = aspect; this.tracks = {};
    const fall = run.pos.findIndex(p => p[0][2] < -.1); this.fall = fall < 0 ? n : fall;
    const ev = (run.meta?.events ?? []).find(e => ['flipped', 'out', 'stuck'].includes(e.type));
    const at = cut?.at ?? ev?.t; this.at = at ?? this.dur * .5;
    this.ask = cut?.cam ?? {};                                                  // an angle picked by hand: {az, el}
    this.cut = { from: cut?.from ?? (at == null ? 0 : Math.max(0, at - 2.5)), to: cut?.to ?? (at == null ? this.dur : Math.min(this.dur, at + 2)) };
    // once he drops off the edge the camera stays put and lets him go
    const spot = run.pos.map((p, i) => { const q = run.pos[Math.min(i, this.fall)][0]; return [q[0], q[1], Math.max(.1, q[2])]; });
    this.path = smooth(spot, .07); this.near = smooth(spot, .2);
    this.plate = PLATE_AT(run.meta?.lesson ?? 0);      // the same place kitchen.js draws it
    this.goal = smooth(run.target.map(t => [t[0], t[1], 0]), .05);
    // which way he faces, as an angle away from "facing the front". held within 85 degrees so we never end up in the counter
    const facing = (off) => { let side = 0; return run.quat.map((_, i) => {
      const [w, x, y, z] = run.quat[Math.min(i, this.fall)][0], a = Math.atan2(2 * (x * y + w * z), 1 - 2 * (y * y + z * z));
      let b = a / D + 90 + off; b = ((b + 180) % 360 + 360) % 360 - 180;
      if (Math.abs(b) <= 85) side = Math.sign(b) || 1; else { if (!side) side = Math.sign(b); if (Math.sign(b) !== side && Math.abs(b) < 140) side = Math.sign(b); b = 85 * side; }
      return [b];
    }); };
    this.back = smooth(facing(180), .05);
    const ang = facing(0);
    this.ang = smooth(ang, .05);
    this.head = smooth(run.quat.map((_, i) => { const [w, x, y, z] = run.quat[Math.min(i, this.fall)][0]; return [1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 0]; }), .06);
  }
  front(b, r, z) { const a = (b - 90) * D; return [r * Math.cos(a), r * Math.sin(a), z]; }
  // one camera that never moves and still sees the whole thing: the target, the mistake and where he ends up
  lock() {
    if (this.fit) return this.fit;
    const { to } = this.cut, F = this.fps, gone = this.fall / F < to, from = gone ? Math.max(this.cut.from, this.fall / F - 1.7) : this.cut.from, pts = [], R = this.run, box = (p, r) => { for (const x of [-r, r]) for (const y of [-r, r]) for (const z of [-r * .6, r]) pts.push([p[0] + x, p[1] + y, Math.max(p[2] + z, p[2] < 0 ? -.3 : 0)]); };
    const a = Math.floor(from * F), b = Math.min(this.n - 1, Math.ceil(to * F));
    for (let i = a; i <= b; i += 3) { if (i <= this.fall + 6) box(R.pos[i][0], .2); if (i / F <= this.at && !gone) { const p = R.pos[i][0], t = R.target[i], d = Math.hypot(t[0] - p[0], t[1] - p[1]), k = Math.min(1, 1.3 / (d || 1)); pts.push([mix(p[0], t[0], k), mix(p[1], t[1], k), 0]); } }
    const lo = [0, 1, 2].map(j => Math.min(...pts.map(p => p[j]))), hi = [0, 1, 2].map(j => Math.max(...pts.map(p => p[j]))), c = mix(lo, hi, .5), dir = norm([-.18, -1, .24]), fov = 30;
    let d = 1.3; for (; d < 7; d += .05) { const cam = { pos: add(c, mul(dir, d)), at: c, fov }; if (pts.every(p => { const [x, y] = project(cam, p, this.aspect); return Math.abs(x) < .88 && Math.abs(y) < .84; })) break; }
    const pos = add(c, mul(dir, d)); pos[2] = Math.max(.12, pos[2]); return this.fit = { pos, at: c, fov };
  }
  kitchen() {
    if (this.all) return this.all; const pts = []; for (const x of [-2.72, 2.72]) for (const p of [[-1.2, 0], [-1.2, -.3], [.65, .4]]) pts.push([x, ...p]); pts.push([-2.5, .7, 1.1], [2.2, .9, .6]);
    const at = [0, -.1, .22], dir = norm([0, -1, .34]); let d = 4; while (d < 14 && !pts.every(p => { const [x, y] = project({ pos: add(at, mul(dir, d)), at, fov: 28 }, p, this.aspect); return Math.abs(x) < .97 && Math.abs(y) < .95; })) d += .05;
    return this.all = { pos: add(at, mul(dir, d)), at, fov: 28 };
  }
  // what he's using right now, if he's close enough to be using it: the food on the board, the jar, the fridge handle, the knob, a thing on the floor, or the target
  thing(i) {
    const R = this.run, p = R.pos[Math.min(i, this.fall)][0], P = R.props ?? {}, t = R.target[i], gap = q => Math.hypot(q[0] - p[0], q[1] - p[1]);
    const c = P.knife ? [[-1, .74, .44], .13] : P.jar_lid ? gap([-.35, .92]) < gap([-2, .7]) ? [[-.35, .92, .46], .1] : [[-1.93, .62, .5], .14] : P.knob ? [[.35, .62, .26], .07] : [[t[0], t[1], .04], .1];
    return gap(c[0]) < (P.knife || P.jar_lid || P.knob ? 1 : .75) ? c : null;
  }
  // food that fell off the counter and lies next to him. he looks at it, so it belongs in the picture. in the grabbing game food starts on the floor, that's what thing() is for
  fallen(i) {
    const R = this.run, P = R.props ?? {}, p = R.pos[Math.min(i, this.fall)][0]; if (!P.knife && !P.knob) return [];
    return Object.entries(P).filter(([n, q]) => !/knife|knob|lid|door|fridge|jar/.test(n) && q.pos?.[0]?.[2] > .25).map(([, q]) => q.pos[Math.min(i, q.pos.length - 1)]).filter(q => q[2] < .2 && q[2] > -.05 && Math.hypot(q[0] - p[0], q[1] - p[1]) < .55).map(q => [q, .06]);
  }
  // food on his tongue or in front of his face. when he stands at the counter his body can hide it, so the side where it shows should win
  held(i) {
    const R = this.run, j = Math.min(i, this.fall), p = R.pos[j][0]; if (i > this.fall) return [];
    return Object.entries(R.props ?? {}).filter(([n]) => !/knife|knob|lid|door|fridge|jar/.test(n)).map(([, q]) => [q.pos?.[0], q.pos?.[Math.min(j, q.pos.length - 1)]]).filter(([a, q]) => a && q && q[2] > .15 && len(sub(q, p)) < .45 && len(sub(q, a)) > .12).map(([, q]) => [q, .06]);
  }
  // the director's camera. tries every side and height, and keeps the one where you see his face, his hands and what he's using, with nothing in the way.
  // all of him and the thing fill about half the picture. bolted down if he stays put, otherwise it glides along with him from the same side.
  best(kind) {
    const F = this.fps, R = this.run, a = Math.floor(this.cut.from * F), b = Math.min(this.n - 1, Math.ceil(this.cut.to * F)), face = kind === 'nearface', low = kind === 'nearlow', fov = 30, th = Math.tan(fov * D / 2), S = [];
    const headAt = i => { const [w, x, y, z] = R.quat[i][0], f = [1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)], u = [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]; return { f, u, head: add(R.pos[i][0], add(mul(f, .12), mul(u, .08))) }; };
    const box = i => { const j = Math.min(i, this.fall), lo = [9, 9, 9], hi = [-9, -9, -9], put = (q, r) => { for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], q[k] - r); hi[k] = Math.max(hi[k], q[k] + r); } };
      if (face) put(headAt(j).head, .15); else { put(R.pos[j][0], .14); R.pos[j].forEach(q => put(q, .05)); const t = !low && this.thing(i); if (t) put(...t); [...this.fallen(j), ...this.held(j)].forEach(q => put(...q)); } lo[2] = Math.max(0, lo[2]); return [lo, hi]; };
    const every = Array.from({ length: this.n }, (_, i) => box(clamp(i, a, b))), mid = smooth(every.map(([l, h]) => mix(l, h, .5)), .035);
    let lo = [9, 9, 9], hi = [-9, -9, -9]; for (let i = a; i <= b; i++) { lo = lo.map((v, k) => Math.min(v, every[i][0][k])); hi = hi.map((v, k) => Math.max(v, every[i][1][k])); } const still = mix(lo, hi, .5);
    for (let i = a; i <= b; i += 4) S.push(i);
    const dots = S.map(i => { const j = Math.min(i, this.fall); if (face) return [[headAt(j).head, .15]]; const t = !low && this.thing(i); return [[R.pos[j][0], .14], [headAt(j).head, .1], ...R.pos[j].slice(1).map(q => [q, .04]), ...(t ? [t] : []), ...this.fallen(j), ...this.held(j)]; });
    const hit = (e, q, k0 = .03) => { for (let k = k0; k < .985; k += .035) { const m = mix(q, e, k); if ([COUNTER, FRIDGE].some(B => ['x', 'y', 'z'].every((n, j) => m[j] > B[n][0] + .01 && m[j] < B[n][1] - .005))) return 1; } return 0; };
    let win = null;
    const H = this.ask; for (const el of H.el != null ? [H.el] : low ? [4] : face ? [6, 16] : [9, 17, 27, 38]) for (let az = -170; az <= 180; az += 10) { if (H.az != null && az !== H.az) continue;
      const c = Math.cos(el * D), dir = [Math.sin(az * D) * c, -Math.cos(az * D) * c, Math.sin(el * D)], f = mul(dir, -1), rt = norm(cross(f, [0, 0, 1])), up = cross(rt, f);
      for (const bolt of face ? [0] : [1, 0]) {
        const ctr = i => bolt ? still : mid[i], need = [];                       // how far back so he and the thing fit, with a little air around them
        for (const [k, i] of S.entries()) { let d = 0; for (const [q, r] of dots[k]) { const v = sub(q, ctr(i)), z = dot(v, f); d = Math.max(d, (Math.abs(dot(v, up)) + r) / th / .8 - z, (Math.abs(dot(v, rt)) + r) / th / this.aspect / .84 - z); } need.push(d); }
        const least = face ? .8 : 1.05, far = Math.max(least, ...need); if (bolt && far > 2 && !H.bolt) continue; if (H.bolt != null && !!H.bolt !== !!bolt) continue;
        const gap = need.map((_, k) => bolt ? far : Math.max(least, ...need.slice(Math.max(0, k - 9), k + 10))), dist = gap.reduce((x, y) => x + y) / gap.length;      // gliding: only as far back as the next second needs
        let sum = 0, W = 0, bad = false;
        for (const [k, i] of S.entries()) {
          const e = add(ctr(i), mul(dir, gap[k])); if (e[2] < .04) e[2] = .04; if ([COUNTER, FRIDGE].some((B, k) => e[0] > B.x[0] - .1 && e[0] < B.x[1] + .1 && e[1] > B.y[0] - .1 && e[1] < B.y[1] + .1 && e[2] < B.z[1] + (k ? .1 : .42))) { bad = true; break; }
          const j = Math.min(i, this.fall), h = headAt(j), drop = low || face ? [] : this.fallen(j), look = drop.length ? norm(add(mul(h.f, .5), norm(sub(drop[0][0], h.head)))) : h.f, to = norm(sub(e, h.head)), see = clamp((dot(look, to) + .25) / .95, 0, 1), w = Math.abs(i / F - this.at) < 1 ? 3 : 1, T = R.tongue?.out?.[j] > .04 ? R.tongue.tip[j] : h.head;
          const part = n => R.pos[j][R.bodies.indexOf(n)], block = .4 * hit(e, h.head) + .15 * hit(e, T) + .1 * hit(e, part('l_hand')) + .1 * hit(e, part('r_hand')) + .125 * hit(e, part('l_foot')) + .125 * hit(e, part('r_foot'));
          const food = low || face ? [] : [...drop, ...this.held(j)], hid = food.length ? food.filter(([q]) => [[R.pos[j][0], .19], [h.head, .15]].some(([c, r]) => { const d = sub(e, q), k = clamp(dot(sub(c, q), d) / dot(d, d), 0, 1); return len(sub(add(q, mul(d, k)), c)) < r; })).length / food.length : 0;      // he looks at food that fell, so the side he turns to counts, and he shouldn't be in front of it
          sum += w * (see - 3 * block - 1.2 * hid); W += w;
        }
        if (bad) continue; let front = 0; for (const k of [0, S.length >> 1, S.length - 1]) { const o = ctr(S[k]), e = add(o, mul(dir, gap[k])), h = gap[k] * th; for (const u of [-.9, -.6, -.3, 0, .3, .6, .9]) for (const v of [-.7, 0, .7]) front += hit(e, add(o, add(mul(rt, u * h * this.aspect), mul(up, v * h))), .25); }
        const score = sum / W - 1.5 * front / 63 + (bolt ? .1 : 0) - .12 * Math.max(0, dist - 1.4) - .0015 * Math.max(0, Math.abs(az) - 60) - (el > 30 ? .08 : 0);
        if (!win || score > win.score) win = { score, az, el, bolt, dist, dir, gap };
      }
    }
    if (!win) return null; this.pick = { ...this.pick, [kind]: { score: +win.score.toFixed(2), az: win.az, el: win.el, bolt: win.bolt, dist: +win.dist.toFixed(2) } };
    const back = smooth(Array.from({ length: this.n }, (_, i) => [win.gap[clamp(Math.floor((i - a) / 4), 0, win.gap.length - 1)]]), .03);
    return Array.from({ length: this.n }, (_, i) => { const at = win.bolt ? still : mid[i], pos = add(at, mul(win.dir, back[i][0])); pos[2] = Math.max(.04, pos[2]); return { pos, at, fov }; });
  }
  // fov that makes something `size` tall fill `part` of the picture from here
  tight(pos, at, size, part) { return clamp(2 * Math.atan(size / part / 2 / len(sub(at, pos))) / D, 5, 40); }

  raw(shot, i) {
    const p = this.path[i], q = this.near[i], g = this.goal[i], b = this.ang[i][0], t = i / this.fps, { from, to } = this.cut, L = () => this.lock();
    if (shot === 'pose_wide') return this.kitchen();
    if (POSE[shot]) {
      const [aim, dir, size, off = [0, 0, 0]] = POSE[shot], o = this.run.pos[0][0], u = clamp((t - from) / Math.max(1, to - from), 0, 1), w = v => [v[1], -v[0], v[2]];
      const at = typeof aim === 'string' ? add(this.run.pos[0][this.run.bodies.indexOf(aim)], w(off)) : add(o, w(aim)), a = shot === 'pose_orbit' ? u * 2 * Math.PI : (u - .5) * .16, d = norm(w(dir)), c = Math.cos(a), s = Math.sin(a);
      return { pos: add(at, mul([d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2]], size * (shot === 'pose_orbit' ? 1 : 1.05 - .1 * u) * 2.35)), at, fov: 24 };
    }
    switch (shot) {
case 'wide': return this.aspect < 1 ? { pos: [p[0] * .9, -4.5, 1.75], at: [p[0] * .95, .25, .3], fov: 35 } : this.kitchen();      // the main clip of every moment. bolted down: whole counter, fridge, floor, and room to fall
      case 'face': return { pos: add(q, this.front(b, 1.2, .16)), at: add(q, [0, 0, FACE_Z - .03]), fov: 28 };
      case 'low': return { pos: [p[0] - .55, p[1] - 1.2, .07], at: add(q, [0, 0, .08]), fov: 34 };
      case 'top': return { pos: [p[0], p[1] - .5, 2.4], at: p, fov: 34 };
      case 'orbit': return { pos: add(q, this.front(65 * Math.sin(t * .28 - .9), 1.35, .32)), at: add(q, [0, 0, .06]), fov: 32 };
      case 'pov': { const h = norm(this.head[i]), e = add(q, [h[0] * .26, h[1] * .26, .16]); e[1] = Math.min(e[1], .54); return { pos: e, at: add(e, [h[0], h[1], -.12]), fov: 75, hide: true }; }
      case 'lock': return L();                                                                     // dead still. the default for a fail
      case 'fixed': return { pos: this.ask.pos, at: this.ask.at, fov: this.ask.fov };              // one camera for a whole time lapse, set by timelapse.py
      case 'spot': return { pos: [.3, -2.7, .55], at: [.3, -.1, .19], fov: 30 };                     // same frame for every try, for the time lapse
      case 'push': { const k = ease((t - from) / Math.max(1, to - from)), m = this.ang[clamp(Math.round((from + to) / 2 * this.fps), 0, this.n - 1)][0] * .7; return { pos: add(p, this.front(m, mix(2.3, 1.15, k), mix(.3, .13, k))), at: add(q, [0, 0, .06]), fov: 30 }; }
      case 'whip': {                                                                               // looks at where he should have gone, then snaps to where he went
        const l = L(), k = ease((t - this.at) / .3), j = clamp(Math.round(this.at * this.fps), 0, this.n - 1), h = mix(this.path[j], this.goal[j], .5);
        const a = [mix(l.at[0], h[0], .5), mix(l.at[1], h[1], .5), l.at[2]], z = add(q, [0, 0, .04]); return { pos: l.pos, at: mix(a, z, k), fov: mix(l.fov, this.tight(l.pos, z, .4, .55), k) };
      }
      case 'crash': { const l = L(), k = ease((t - this.at - .7) / .35), z = add(q, [0, 0, .03]); return { pos: l.pos, at: mix(l.at, z, k), fov: mix(l.fov, this.tight(l.pos, z, .34, .85), k) }; }
      case 'shoulder': { const o = this.front(this.back[i][0] + 14, .85, .42), f = norm([-o[0], -o[1], 0]); return { pos: add(p, o), at: add(p, [f[0] * .22, f[1] * .22, .1]), fov: 40 }; }   // from behind him, onto whatever he's working on
      case 'counter': return { pos: [clamp(p[0] + .35, -1.6, 2.6), .67, .62], at: add(p, [0, 0, .02]), fov: 44 };   // from the worktop, down at him
      case 'plate': { const PLATE = this.plate, d = norm([PLATE[0] - p[0], Math.max(.25, PLATE[1] - p[1]), 0]), e = [PLATE[0] + d[0] * .52, Math.min(1.6, PLATE[1] + d[1] * .52), .66], a = add(p, [0, 0, .05]); return { pos: e, at: a, fov: clamp(this.tight(e, a, .9, 1), 14, 44) }; }
      case 'board': return { pos: [-.5, 1.28, .74], at: [-.99, .66, .4], fov: 40 };                  // bolted down behind the cutting board: the food, the blade, and his face behind them
      case 'tip': {                                                                                 // right beside the tip of his tongue, side on, so you see what it touches
        const T = this.tips ??= smooth(this.run.tongue?.tip ?? this.path, .2), at = i => T[Math.min(i, T.length - 1)], a = at(i), j = clamp(Math.round((this.at) * this.fps), 0, this.n - 1), d = sub(at(j), this.path[j]); let o = norm([d[1], -d[0], 0]); if (o[1] > 0) o = mul(o, -1); return { pos: add(a, [o[0] * .5, o[1] * .5, .13]), at: add(a, [0, 0, .01]), fov: 34 };
      }
      case 'pan': return { pos: [.86, 1.28, .74], at: [.37, .66, .4], fov: 40 };                      // the same, behind the stove
      case 'fridge': return { pos: [-2.18, 1.12, .36], at: [clamp(p[0], -2.3, -2.05), .2, .17], fov: 58, set: 'fridge' };   // only works while he's right in front of it
      default: {                                                                                   // follow: keeps the target in the picture too
        const d = sub(g, p), r = Math.min(1, Math.hypot(d[0], d[1])); return { pos: [p[0] * .95 + .1 + d[0] * .12, p[1] - 1.75 - .45 * r, .56], at: [p[0] + clamp(d[0] * .3, -.45, .45) * (this.aspect < 1 ? .3 : 1), p[1] + .1 + clamp(d[1] * .15, -.2, .2), .14], fov: 34 };
      }
    }
  }
  // nudge a camera out of anything solid, the shortest way that doesn't go through the floor
  clear(e, set) {
    e = e.slice(); if (!set) for (const S of [COUNTER, FRIDGE]) { const m = .06, i = e[0] > S.x[0] - m && e[0] < S.x[1] + m && e[1] > S.y[0] - m && e[1] < S.y[1] + m && e[2] < S.z[1] + m; if (!i) continue; if (S.z[1] + m - e[2] < e[1] - S.y[0] + m) e[2] = S.z[1] + m; else e[1] = S.y[0] - m; }
    e[2] = Math.max(.05, e[2]); return e;
  }
  track(shot) {
    if (this.tracks[shot]) return this.tracks[shot];
    if (shot.startsWith('near')) return this.tracks[shot] = this.best(shot) ?? this.track('lock');
    let a = Array.from({ length: this.n }, (_, i) => { const c = this.raw(shot, i); return { ...c, pos: this.clear(c.pos, c.set) }; });
    if (shot === 'wide' && this.aspect >= 1) a = a.map(() => this.kitchen());
    const fixed = ['board', 'pan', 'lock', 'spot', 'whip', 'crash', 'push', 'wide'].includes(shot) || shot.startsWith('pose_');
    if (!fixed) { const s = smooth(a.map(c => c.pos), .15); a = a.map((c, i) => ({ ...c, pos: this.clear(s[i], c.set) })); }
    return this.tracks[shot] = a;
  }
  // tall videos see less left and right, so open up the lens
  lens(fov, shot) { return this.aspect >= 1 || ['lock', 'whip', 'crash'].includes(shot) ? fov : 2 * Math.atan(Math.tan(fov * D / 2) * Math.max(1, .85 / this.aspect)) / D; }
  at_(shot, i, k) { const T = this.track(shot), a = T[i], b = T[Math.min(this.n - 1, i + 1)]; return { ...a, pos: mix(a.pos, b.pos, k), at: mix(a.at, b.at, k), fov: this.lens(mix(a.fov, b.fov, k), shot) }; }

  // honest report on a shot: does it ever lose him, go through something, or jerk?
  check(shot) {
    const inside = (e, S) => ['x', 'y', 'z'].every((k, j) => e[j] > S[k][0] && e[j] < S[k][1]), F = this.fps, a = Math.round(this.cut.from * F), b = Math.min(this.fall, Math.round(this.cut.to * F));
    let lost = 0, edge = 0, solid = 0, hid = 0, jerk = 0, n = 0, small = 9;
    for (let i = a; i < b; i++) {
      const c = this.at_(shot, i, 0), p = this.run.pos[i][0], [x, y, z] = project(c, p, this.aspect), r = .16 / z / Math.tan(c.fov * D / 2); n++;
      if (!c.hide) { lost += Math.abs(x) > 1 || Math.abs(y) > 1; edge += Math.abs(x) + r / this.aspect > 1.03 || Math.abs(y) + r * .7 > 1.05; small = Math.min(small, r); }
      if (c.set) { const k = (c.pos[1] - .68) / (c.pos[1] - p[1]), x = mix(c.pos[0], p[0], k); hid += x < -2.42 || x > -1.94; continue; } solid += [COUNTER, FRIDGE].some(S => inside(c.pos, S));
      if (!c.hide) for (let k = .04; k < .97; k += .04) if ([COUNTER, FRIDGE].some(S => inside(mix(c.pos, p, k), S))) { hid++; break; }
      if (i > a + 1) { const u = this.at_(shot, i - 1, 0), v = this.at_(shot, i - 2, 0); jerk = Math.max(jerk, len(add(sub(c.pos, mul(u.pos, 2)), v.pos)) * F * F); }
    }
    return { shot, lost: lost / n, cropped: edge / n, solid, hidden: hid / n, jerk: +jerk.toFixed(1), size: +small.toFixed(2) };
  }
}
