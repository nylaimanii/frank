// How Frank acts. Reads what really happened in a run (feel, calm, events, movement) and turns it into
// tiny face and head moves, one value per frame. Everything is worked out up front, so any frame looks
// the same no matter which angle or speed it's filmed at. Nothing in here touches the physics.
const D = Math.PI / 180, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), step = (a, b, v) => { v = clamp((v - a) / (b - a), 0, 1); return v * v * (3 - 2 * v); };

// up / lo: where the lid edges sit on the eye, in degrees above the middle. both at -22 is shut.
// tilt + is sad, - is determined. m*: mouth half width (deg), middle and corner height, lopsided, wobble, open.
const REST = { upL: 46, upR: 46, lo: -52, tilt: -5, brL: 0, brR: 0, brT: -.12, pup: 1, mw: 21, mm: -.021, me: -.0195, ms: 0, mv: 0, mo: 0, cam: 0, gy: 0, gp: 0, hy: 0, hp: 0, hr: 0, sq: 0, diz: 0,
  // whole body, so it reads from across the kitchen: head height, chest tilt (+ is proud), puffed up, eyes popped, trembling, bouncing
  up: 0, lean: 0, puff: 0, eye: 0, jit: 0, bob: 0 };
const MOOD = {
  focus: {},
  // still trying, but it's a lot
  frazzled: { upL: 66, upR: 62, lo: -60, tilt: 7, brL: .006, brR: .005, brT: .22, pup: .8, mw: 19, mm: -.020, me: -.0225, mv: .0016, up: .005, puff: .03, eye: .05, jit: .4 },
  happy: { upL: 56, upR: 56, lo: -21, tilt: 0, brL: .005, brR: .005, brT: .05, pup: 1.1, mw: 38, mm: -.031, me: -.008, hp: -5, sq: .07, up: .02, lean: 6, eye: .05, bob: 1 },
  smug: { upL: 13, upR: 21, lo: -40, tilt: 0, brL: .001, brR: .011, brT: 0, mw: 25, mm: -.022, me: -.016, ms: .006, hp: -7, up: .012, lean: 11, puff: .05 },
  // he knows
  expert: { upL: 19, upR: 19, lo: -42, tilt: 0, brL: .001, brR: .001, brT: 0, pup: 1.06, mw: 22, mm: -.0235, me: -.0165, hp: -2, up: .005, lean: 4 },
  // standing there, being looked at. only for posed intro shots
  calm: { upL: 33, upR: 33, lo: -47, tilt: 0, brL: .002, brR: .002, brT: 0, pup: 1.1, mw: 25, mm: -.0245, me: -.0145 },
  sad: { upL: 30, upR: 30, lo: -58, tilt: 15, brL: .001, brR: .001, brT: .42, pup: 1.1, mw: 17, mm: -.019, me: -.0265, gp: -12, hp: 8, sq: -.12, up: -.022, lean: -7, puff: -.05, eye: -.06 },
  panic: { upL: 85, upR: 85, lo: -80, tilt: 0, brL: .013, brR: .013, brT: .26, pup: .55, mw: 9, mm: -.022, me: -.024, mo: .8, hp: -8, sq: .05, up: .022, lean: 4, puff: .15, eye: .24, jit: 1 },
  dizzy: { upL: 58, upR: 30, lo: -55, tilt: 4, brL: .008, brR: .001, brT: .2, pup: .8, mw: 24, mm: -.021, me: -.021, mv: .0045, diz: 1, eye: .04, up: .004 },
  // the look at the camera. nothing moves. that's the joke
  stare: { upL: 27, upR: 27, lo: -48, tilt: 0, brL: 0, brR: 0, brT: 0, pup: .95, mw: 15, mm: -.0215, me: -.0225, cam: 1, up: .01, eye: .05 },
  // nothing happened. nobody saw that
  away: { upL: 40, upR: 40, lo: -50, tilt: 0, brL: .005, brR: .005, brT: .05, mw: 12, mm: -.0205, me: -.0205, cam: -1, hp: -4, up: .014, lean: 5 },
};
// seconds each part takes to get there
const LAG = { upL: .035, upR: .035, lo: .04, tilt: .05, brL: .05, brR: .05, brT: .05, pup: .07, mw: .05, mm: .05, me: .05, ms: .07, mv: .06, mo: .04, cam: .05, gy: .018, gp: .018, hy: .1, hp: .1, hr: .1, sq: .12, diz: .1, up: .08, lean: .1, puff: .09, eye: .045, jit: .05, bob: .06 };

const unrot = ([w, x, y, z], [a, b, c]) => {      // world direction into Frank's own frame
  x = -x; y = -y; z = -z; const p = 2 * (y * c - z * b), q = 2 * (z * a - x * c), r = 2 * (x * b - y * a);
  return [a + w * p + y * r - z * q, b + w * q + z * p - x * r, c + w * r + x * q - y * p];
};

export function act(run) {
  const n = run.pos.length, posed = !!run.meta?.posed || run.feel[0] === 'calm', fps = run.fps, dt = 1 / fps, ev = run.meta?.events ?? [], T = {};
  let h = 7; for (const c of run.meta?.id ?? '') h = (h * 31 + c.charCodeAt(0)) >>> 0;
  const rnd = () => (h = (Math.imul(h, 1664525) + 1013904223) >>> 0) / 4294967296;
  for (const k in REST) T[k] = new Float32Array(n);

  // ---- what happened
  const calm = new Float32Array(n), easy = new Float32Array(n), first = Math.min(n - 1, Math.round(1.5 * fps));
  for (let i = 0; i < n; i++) calm[i] = (run.calm?.[Math.max(i, first)] ?? 50) / 100;      // the score starts at 100 before he's done anything
  for (let i = 0, lo = 0; i < n; i++) { lo = calm[i]; for (let j = Math.max(0, i - 2 * fps); j < i; j += 5) lo = Math.min(lo, calm[j]); easy[i] = i < first ? 0 : step(.7, .86, lo); }
  const hits = ev.filter(e => e.type === 'reached').map(e => e.t), flips = ev.filter(e => e.type === 'flipped').map(e => e.t), end = ev.find(e => ['out', 'stuck', 'time'].includes(e.type));
  const at = t => clamp(Math.round(t * fps), 0, n - 1), won = end?.type === 'time' && run.feel[n - 1] === 'happy';

  // ---- pick a mood for every frame
  const mood = new Array(n), much = new Float32Array(n).fill(1), beats = [];
  for (let i = 0; i < n; i++) {
    const t = i * dt, f = run.feel[i]; mood[i] = f in MOOD ? f : 'focus';
    if (f === 'happy') {      // glad for a moment, then straight back to work. each one in a row excites him less
      let k = -1; while (k + 1 < hits.length && hits[k + 1] <= t) k++;
      let row = 0; while (k - row > 0 && hits[k - row] - hits[k - row - 1] < 2.6) row++;
      if (k < 0 || t - hits[k] > .85) mood[i] = 'focus'; else much[i] = Math.max(.4, 1 - .2 * row);
    }
  }
  const put = (a, b, m, how = 1) => { b = b * fps >= n - 1 ? n : at(b); a = at(a); for (let i = a; i < b; i++) { mood[i] = m; much[i] = how; } };
  if (posed) mood.fill('calm');
  const last = end ? end.t : n * dt;
  flips.forEach((t, k) => {
    let up = at(t); for (let ok = 0; up < n && ok < 8; up++) ok = run.feel[up] === 'dizzy' ? 0 : ok + 1;
    const back = up >= n ? n * dt : (up - 8) * dt, next = Math.min(flips[k + 1] ?? 1e9, last);
    if (back - t > 1.5) { put(t + 1.4, back, 'stare'); beats.push(t + 2.3); }                     // still on his back. he'd like you to stop filming
    else if (next - back > .9) { put(back + .1, Math.min(next, back + 1.25), k % 2 ? 'away' : 'stare'); if (k % 2 === 0) beats.push(back + .75); }
  });
  const stop = n * dt; let sigh = -9;
  if (end && !won) {
    if (end.type === 'out') { put(end.t, end.t + .3, 'panic'); put(end.t + .3, stop, 'stare'); beats.push(end.t + 1.05); }   // cartoon rules: look at the camera, then drop
    else if (end.type === 'stuck') { put(end.t, end.t + .9, 'stare'); put(end.t + .9, stop, 'sad'); beats.push(end.t + .55); sigh = end.t + .9; }
    else { put(end.t, end.t + .95, 'stare'); put(end.t + .95, stop, 'sad'); beats.push(end.t + .6); sigh = end.t + .85; }
  } else if (won) { put(end.t, end.t + .6, 'happy'); put(end.t + .6, stop, 'smug'); for (let i = at(end.t + .75); i < n; i++) much[i] = 1.001; }     // 1.001 marks: glance at the camera

  // ---- cooking. only from what the food really did, each thing gets one small reaction, and only if he's up and free to notice
  const food = run.food ?? [], props = run.props ?? {}, chops = [];
  const beat = (t, ...parts) => {      // parts: [seconds, mood, how much]. waits up to a second for a good moment, otherwise lets it go
    const len = parts.reduce((a, p) => a + p[0], 0), ok = i => mood[i] === 'focus' || mood[i] === 'happy';
    for (let i = at(t); i <= at(t + 1); i++) {
      const j = i + Math.ceil(len * fps); if (j >= at(last)) return; let k = i; while (k < j && ok(k)) k++; if (k < j) { i = k; continue; }
      let u = i * dt; for (const [s, m, a] of parts) { put(u, u + s, m, a); if (m === 'stare') beats.push(u + s * .6); u += s; } return;
    }
  };
  // the flame comes on. he did that. a try can end right there, so then the jump comes first and the gloating waits
  const kq = props.knob?.quat, lit = i => food.length ? !!food[Math.min(i, food.length - 1)].stove : !!kq && 2 * Math.asin(Math.min(1, Math.abs(kq[Math.min(i, kq.length - 1)][2]))) > .8;
  if (food.length || kq) for (let i = 1, was = -1e9; i < n; i++) if (lit(i) && !lit(i - 1) && i * dt - was > 6) {
    was = i * dt; if (won && Math.abs(was - end.t) < .3) { put(was, was + .4, 'panic', .9); put(was + .4, was + 1.1, 'happy'); put(was + 1.1, stop, 'smug'); for (let j = at(was + 1.25); j < n; j++) much[j] = 1.001; } else beat(was, [.4, 'panic', .9]);
  }
  if (food.length) {
    const seen = {}, once = (k, t, ...parts) => { if (t - (seen[k] ?? -1e9) > 6) { seen[k] = t; beat(t, ...parts); } }, big = a => Math.max(0, ...(a ?? []).flat()), sum = o => Object.values(o ?? {}).reduce((a, b) => a + b, 0);
    let side = 0;
    for (let i = 1; i < Math.min(n, food.length); i++) {
      const a = food[i - 1], b = food[i], t = i * dt, q = props.patty?.quat[i], p = props.patty?.pos[i], over = (k, v) => big(a[k]) < v && big(b[k]) >= v;
      if (over('patty_sides', 1.5) || over('toast_each', 1.5)) once('burnt', t, [.35, 'panic', .35], [1.5, 'stare']);
      if (over('season', 1.6)) once('salty', t, [1.2, 'stare']);
      if (b.drip?.some(d => !d[1])) once('missed', t + .3, [1.3, 'away']);                                   // that sauce was already there
      if (sum(b.cut) > sum(a.cut) + .001) chops.push(t);
      if (q && b.hot > .05) {      // a real flip: other side up, and it landed back in the pan
        const up = 1 - 2 * (q[1] ** 2 + q[2] ** 2), now = Math.abs(up) > .8 && Math.hypot(p[0] - .35, p[1] - .78) < .1 && p[2] > .3 ? Math.sign(up) : 0;
        if (now && side && now !== side && !seen.flip) once('flip', t + .1, [1, 'smug', 1.001]); if (now) side = now;
      }
    }
  }
  // the thing he's after is often up on the counter, so look at it and not at the floor under it
  const loose = Object.entries(props).filter(([k]) => !['fridge_door', 'knob', 'knife', 'knife_slide'].includes(k)).map(([, v]) => v.pos);
  const height = (i, [x, y]) => {
    for (const p of loose) { const q = p[Math.min(i, p.length - 1)]; if (q && Math.hypot(q[0] - x, q[1] - y) < .03) return q[2]; }
    if (props.knife && y < .71 && Math.abs(x + 1) < .12) return .42 + Math.sqrt(Math.max(0, .39 ** 2 - (1 - y) ** 2));      // the handle, lower as he pulls it
    if (props.fridge_door && Math.abs(Math.hypot(x + 2.49, y - .71) - .54) < .12) return .36;
    if (props.knob && Math.hypot(x - .35, y - .63) < .15) return .26;
    return .05;
  };

  // ---- eyes jump from thing to thing and rest there, like real ones
  let gy = 0, gp = 0, held = 9, rest = 1.4;
  for (let i = 0; i < n; i++) {
    const p = run.pos[i][0], e = end ? Math.min(i, at(end.t) - 1) : i, g = run.target[Math.max(0, e)], v = unrot(run.quat[i][0], [g[0] - p[0], g[1] - p[1], height(Math.max(0, e), g) - p[2]]);
    const y = clamp(Math.atan2(v[1], v[0]), -.75, .75), z = clamp(Math.atan2(v[2], Math.hypot(v[0], v[1])), -.45, .42), off = Math.hypot(y - gy, z - gp); held += dt;
    if (!posed && off > .5 || !posed && off > .1 && held > .28) { gy = y; gp = z; held = 0; }
    if (posed) { if (i === 0) gy = gp = held = 0; else if (held > rest) { const home = gy !== 0; gy = home ? 0 : (rnd() < .5 ? -1 : 1) * (.12 + rnd() * .1); gp = home ? 0 : (rnd() - .4) * .1; held = 0; rest = home ? 2.6 + rnd() * 2 : .7 + rnd() * .5; } }
    const m = MOOD[mood[i]], fz = mood[i] === 'focus' ? step(.42, .22, calm[i]) : 0, ex = mood[i] === 'focus' || mood[i] === 'happy' ? easy[i] : 0;
    for (const k in REST) {
      const base = REST[k] + ((MOOD.frazzled[k] ?? REST[k]) - REST[k]) * (mood[i] === 'focus' || mood[i] === 'happy' ? Math.max(fz, mood[i] === 'happy' ? .3 * step(.42, .22, calm[i]) : 0) : 0);
      let x = base + ((m[k] ?? REST[k]) - base) * Math.min(1, much[i]) * (mood[i] === 'focus' ? 0 : 1 - ex * .8);
      if (ex) x += ((MOOD.expert[k] ?? REST[k]) - x) * ex;
      T[k][i] = x;
    }
    if (much[i] > 1 || (posed && gy === 0)) T.cam[i] = 1;
    const own = mood[i] === 'sad' || mood[i] === 'dizzy' ? 0 : 1;
    T.gy[i] = gy * own; T.gp[i] = (m.gp ?? 0) * D + gp * own; T.hy[i] = gy / D * .3 * own; T.hp[i] += -gp / D * .2 * own;
    if (mood[i] === 'dizzy') { const a = i * dt * 5.2; T.hr[i] = 7 * Math.sin(a); T.hp[i] = 6 * Math.cos(a); }
  }
  for (const k in REST) {      // two soft steps so nothing snaps
    const c = 1 - Math.exp(-dt / LAG[k]), a = T[k]; let p = a[0], q = a[0];
    for (let i = 0; i < n; i++) { p += (a[i] - p) * c; q += (p - q) * c; a[i] = q; }
  }

  // which shoulder he looks back over when the camera is behind him. picked when the look starts, kept till it's over, so his head never flicks across
  T.sh = new Float32Array(n);
  for (let i = 0, s = 1, on = false; i < n; i++) { const c = Math.abs(T.cam[i]) > .03; if (c && !on) { const [w, x, y, z] = run.quat[i][0], az = -Math.PI / 2 - Math.atan2(2 * (x * y + w * z), 1 - 2 * (y * y + z * z)); s = Math.sin(az) < 0 ? -1 : 1; } on = c; T.sh[i] = s; }

  // ---- blinks: normal ones, slow ones when calm, a squeeze when he lands hard
  const bk = T.bk = new Float32Array(n);
  const blink = (t, len) => { for (let i = Math.max(0, Math.floor(t * fps)); i < Math.min(n, (t + len) * fps + 1); i++) { const u = (i * dt - t) / len; if (u > 0 && u < 1) bk[i] = Math.max(bk[i], u < .35 ? step(0, .3, u) : 1 - step(.5, 1, u)); } };
  for (let t = .6 + rnd() * 1.5; t < stop;) {
    const i = at(t), m = mood[i], e = easy[i];
    if (m !== 'panic' && m !== 'dizzy' && m !== 'stare') blink(t, .17 + .4 * Math.max(posed ? 1 : e, m === 'smug' || m === 'sad' ? .6 : 0));
    t += rnd() < .15 && !e && !posed ? .3 : 2.2 + rnd() * 2.4 + e;
  }
  for (const t of beats) blink(t, .42);
  for (const t of chops) blink(t - .03, .2);
  for (let i = 4, wait = 0; i < n - 1; i++) {
    const v0 = (run.pos[i - 2][0][2] - run.pos[i - 4][0][2]) * fps / 2, v1 = (run.pos[i + 1][0][2] - run.pos[i][0][2]) * fps; wait -= dt;
    if (v0 < -1.15 && v1 - v0 > 1.1 && wait < 0) { blink(i * dt - .04, .24); wait = 1.2; }
  }

  // frogs shut their eyes when the tongue goes out
  if (run.tongue) for (let i = 1; i < n; i++) if (run.tongue.out[i] > .02 && run.tongue.out[i - 1] <= .02) blink(i * dt - .03, .26);

  // ---- breathing: quicker when he's losing it. one big sigh after a fail
  const br = T.br = new Float32Array(n), th = T.th = new Float32Array(n); let a = 0, b = 0;
  for (let i = 0; i < n; i++) {
    const c = calm[i], u = (i * dt - sigh) / 1.0; a += dt * (2.6 - 1.7 * c) * 2 * Math.PI * .55; b += dt * (3.4 - 1.8 * c) * 2 * Math.PI * .8;
    br[i] = .012 * Math.sin(a) * (posed ? 1 : 1 - .95 * Math.max(0, T.cam[i])) + (u > 0 && u < 1 ? (u < .35 ? .055 * step(0, .35, u) : .055 - .085 * step(.35, .75, u) + .03 * step(.75, 1, u)) : 0); th[i] = .5 + .5 * Math.sin(b);
  }

  // ---- the hat is a loose fit
  const hx = T.hx = new Float32Array(n), ht = T.ht = new Float32Array(n);
  for (let i = 1, x = 0, y = 0, vx = 0, vy = 0; i < n; i++) {
    const j = clamp(i, 3, n - 4), A = [0, 1, 2].map(k => (run.pos[j + 3][0][k] - 2 * run.pos[j][0][k] + run.pos[j - 3][0][k]) * fps * fps / 9), l = unrot(run.quat[i][0], A);
    vx += (-190 * x - 13 * vx - clamp(l[0], -14, 14) * 3.2) * dt; vy += (-190 * y - 13 * vy - clamp(l[1], -14, 14) * 3.2) * dt; x += vx * dt; y += vy * dt;
    hx[i] = clamp(x, -.3, .3); ht[i] = clamp(y, -.3, .3);
  }

  const keys = Object.keys(T), out = {};
  return { mood, posed, at(x) { const i = clamp(Math.floor(x), 0, Math.max(0, n - 2)), j = Math.min(n - 1, i + 1), k = clamp(x - i, 0, 1); for (const c of keys) out[c] = T[c][i] + (T[c][j] - T[c][i]) * k; out.t = x / fps; return out; } };
}
