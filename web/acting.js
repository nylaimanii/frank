// How Frank acts. Reads what really happened in a run (feel, calm, events, movement) and turns it into
// tiny face and head moves, one value per frame. Everything is worked out up front, so any frame looks
// the same no matter which angle or speed it's filmed at. Nothing in here touches the physics.
const D = Math.PI / 180, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), step = (a, b, v) => { v = clamp((v - a) / (b - a), 0, 1); return v * v * (3 - 2 * v); };

// up / lo: where the lid edges sit on the eye, in degrees above the middle. both at -22 is shut.
// tilt + is sad, - is determined. m*: mouth half width (deg), middle and corner height, lopsided, wobble, open.
const REST = { upL: 46, upR: 46, lo: -52, tilt: -5, brL: 0, brR: 0, brT: -.12, pup: 1, mw: 21, mm: -.021, me: -.0195, ms: 0, mv: 0, mo: 0, cam: 0, gy: 0, gp: 0, hy: 0, hp: 0, hr: 0, sq: 0, diz: 0,
  // whole body, so it reads from across the kitchen: head height, chest tilt (+ is proud), puffed up, eyes popped, trembling, bouncing
  up: 0, lean: 0, puff: 0, eye: 0, jit: 0, bob: 0,
  // holding perfectly still, hat crooked, tie crooked
  fr: 0, hk: 0, tk: 0,
  // only his eyes go to the camera, the head stays where it is
  ec: 0 };
const MOOD = {
  focus: {},
  // still trying, but it's a lot
  frazzled: { upL: 66, upR: 62, lo: -60, tilt: 7, brL: .006, brR: .005, brT: .22, pup: .8, mw: 19, mm: -.020, me: -.0225, mv: .0016, up: .005, puff: .03, eye: .05, jit: .4 },
  happy: { upL: 56, upR: 56, lo: -21, tilt: 0, brL: .005, brR: .005, brT: .05, pup: 1.1, mw: 38, mm: -.031, me: -.008, hp: -5, sq: .07, up: .02, lean: 6, eye: .05, bob: 1 },
  smug: { upL: 17, upR: 23, lo: -40, tilt: 0, brL: .001, brR: .009, brT: 0, mw: 25, mm: -.022, me: -.016, ms: .005, hp: -11, up: .014, lean: 11, puff: .05 },
  // world class chef, about to do this perfectly
  sure: { upL: 25, upR: 25, lo: -43, tilt: 0, brL: .004, brR: .004, brT: -.05, mw: 24, mm: -.0225, me: -.0165, hp: -9, up: .014, lean: 9, puff: .03 },
  freeze: { upL: 60, upR: 60, lo: -58, tilt: 0, brL: .006, brR: .006, brT: 0, pup: .8, mw: 14, mm: -.0215, me: -.0215, up: .006, fr: 1 },
  // is it still on. is it straight
  hat: { upL: 74, upR: 74, lo: -30, tilt: 0, brL: .012, brR: .012, brT: .1, mw: 14, mm: -.0215, me: -.0215, gp: 26, hp: -13, hr: 9, up: .016 },
  tie: { upL: 27, upR: 27, lo: -62, tilt: 0, brL: .003, brR: .003, brT: 0, mw: 15, mm: -.021, me: -.0225, gp: -26, hp: 17, lean: -3 },
  // the patty. nobody talk to him
  watch: { upL: 42, upR: 42, lo: -28, tilt: -8, brL: -.001, brR: -.001, brT: -.22, pup: 1.05, mw: 15, mm: -.0215, me: -.0222, lean: -7, up: .012, fr: .7 },
  // the stove. he knows what it did
  wary: { upL: 19, upR: 23, lo: -33, tilt: 0, brL: -.001, brR: .006, brT: -.1, pup: .9, mw: 13, mm: -.0215, me: -.0232, lean: 13, up: .004, fr: .6 },
  notice: { upL: 62, upR: 62, lo: -52, tilt: 0, brL: .006, brR: .006, brT: 0, pup: .95, mw: 14, mm: -.0215, me: -.0215, up: .014, lean: 2, fr: 1 },
  // pickles
  love: { upL: 64, upR: 64, lo: -36, tilt: 0, brL: .008, brR: .008, brT: .16, pup: 1.35, mw: 27, mm: -.0245, me: -.0145, lean: -8, up: .026, hr: 16, bob: .8 },
  // it was a good tomato
  loss: { upL: 36, upR: 36, lo: -52, tilt: 13, brL: .004, brR: .004, brT: .36, pup: 1.1, mw: 14, mm: -.0205, me: -.0245, up: -.012, lean: -5, fr: .5 },
  // he knows
  expert: { upL: 19, upR: 19, lo: -42, tilt: 0, brL: .001, brR: .001, brT: 0, pup: 1.06, mw: 22, mm: -.0235, me: -.0165, hp: -2, up: .005, lean: 4 },
  // standing there, being looked at. only for posed intro shots
  calm: { upL: 33, upR: 33, lo: -47, tilt: 0, brL: .002, brR: .002, brT: 0, pup: 1.1, mw: 25, mm: -.0245, me: -.0145 },
  sad: { upL: 30, upR: 30, lo: -58, tilt: 15, brL: .001, brR: .001, brT: .42, pup: 1.1, mw: 17, mm: -.019, me: -.0265, gp: -20, hp: 15, sq: -.13, up: -.028, lean: -10, puff: -.05, eye: -.06 },
  panic: { upL: 85, upR: 85, lo: -80, tilt: 0, brL: .013, brR: .013, brT: .26, pup: .55, mw: 9, mm: -.022, me: -.024, mo: .8, hp: -8, sq: .05, up: .022, lean: 4, puff: .15, eye: .24, jit: 1 },
  dizzy: { upL: 58, upR: 30, lo: -55, tilt: 4, brL: .008, brR: .001, brT: .2, pup: .8, mw: 24, mm: -.021, me: -.021, mv: .0045, diz: 1, eye: .04, up: .004 },
  // the look at the camera. nothing moves. that's the joke
  stare: { upL: 27, upR: 27, lo: -48, tilt: 0, brL: 0, brR: 0, brT: 0, pup: .95, mw: 15, mm: -.0215, me: -.0225, cam: 1, up: .01, eye: .05 },
  // hanging off something by his tongue, for a while now. yes, he knows
  stuck: { upL: 26, upR: 26, lo: -50, tilt: 0, pup: .95, mw: 15, mm: -.0215, me: -.0225, ec: 1, fr: .9 },
  // nothing happened. nobody saw that
  away: { upL: 40, upR: 40, lo: -50, tilt: 0, brL: .005, brR: .005, brT: .05, mw: 12, mm: -.0205, me: -.0205, cam: -1, hp: -4, up: .014, lean: 5 },
};
// seconds each part takes to get there
const LAG = { upL: .035, upR: .035, lo: .04, tilt: .05, brL: .05, brR: .05, brT: .05, pup: .07, mw: .05, mm: .05, me: .05, ms: .07, mv: .06, mo: .04, cam: .05, gy: .018, gp: .018, hy: .1, hp: .1, hr: .1, sq: .12, diz: .1, up: .08, lean: .1, puff: .09, eye: .045, jit: .05, bob: .06, fr: .03, hk: .035, tk: .035, ec: .06 };

const unrot = ([w, x, y, z], [a, b, c]) => {      // world direction into Frank's own frame
  x = -x; y = -y; z = -z; const p = 2 * (y * c - z * b), q = 2 * (z * a - x * c), r = 2 * (x * b - y * a);
  return [a + w * p + y * r - z * q, b + w * q + z * p - x * r, c + w * r + x * q - y * p];
};

// his record right before this try, from the list of saved recordings. the second frank and time lapse tries aren't his memories
export function past(run, log) {
  const m = run.meta ?? {}; if (m.tag === 'timelapse' || m.who && m.who !== 'frank') return {};
  const all = log.filter(q => q.tag !== 'timelapse'), k = all.findIndex(q => q.id === m.id), before = k >= 0 ? all.slice(0, k) : all.filter(q => q.attempt < (m.attempt ?? 0)), same = before.filter(q => q.lesson === m.lesson), good = q => q.total >= 75;      // his real score for that try. 75 and up are the ones that worked
  let fails = 0; while (fails < same.length && !good(same[same.length - 1 - fails])) fails++;
  const few = same.slice(-8); return { turn: k >= 0 ? k : m.attempt ?? before.length, fails, wins: few.length ? few.filter(good).length / few.length : 0 };
}

// past: how it's been going, from his real record. {turn: which recording this is, fails: how many of the same lesson he just failed in a row, wins: share of his last few that worked}
export function act(run, past = {}) {
  const n = run.pos.length, posed = !!run.meta?.posed || run.feel[0] === 'calm', fps = run.fps, dt = 1 / fps, ev = run.meta?.events ?? [], T = {};
  let h = 7; for (const c of run.meta?.id ?? '') h = (h * 31 + c.charCodeAt(0)) >>> 0;
  const rnd = () => (h = (Math.imul(h, 1664525) + 1013904223) >>> 0) / 4294967296;
  for (const k in REST) T[k] = new Float32Array(n);

  // ---- what happened
  const calm = new Float32Array(n), easy = new Float32Array(n), first = Math.min(n - 1, Math.round(1.5 * fps));
  for (let i = 0; i < n; i++) calm[i] = (run.calm?.[Math.max(i, first)] ?? 50) / 100;      // the score starts at 100 before he's done anything
  for (let i = 0, lo = 0; i < n; i++) { lo = calm[i]; for (let j = Math.max(0, i - 2 * fps); j < i; j += 5) lo = Math.min(lo, calm[j]); easy[i] = i < first ? 0 : step(.7, .86, lo); }
  // the more he has really learned, the less any of it bothers him
  const L = run.meta?.lesson ?? 0, whole = L >= 12 && !run.meta?.step && run.meta?.tag !== 'day_one';      // one take of the whole burger. one part of it in the burger kitchen has a step, and there he's still learning
  const chill = (past.fails ?? 0) >= 4 && !whole ? 0 : .55 * step(5, 12, whole ? L : Math.min(L, 11)) + .25 * (past.wins ?? 0) * step(4, 10, L);
  for (let i = 0; i < n; i++) easy[i] = Math.max(easy[i], chill * step(.3, .5, calm[i]));
  const hits = ev.filter(e => e.type === 'reached').map(e => e.t), flips = ev.filter(e => e.type === 'flipped').map(e => e.t), end = ev.find(e => ['out', 'stuck', 'time'].includes(e.type));
  const at = t => clamp(Math.round(t * fps), 0, n - 1), won = end?.type === 'time' && run.meta?.good !== false && run.feel[at(end.t)] === 'happy' && (run.meta?.good === true || run.feel[n - 1] === 'happy');      // right when it ends. fixing it afterwards doesn't count, and bumping it afterwards doesn't undo it

  // with his tongue out he can't turn away: it's stuck to the thing in front of him. busy = out now or within the next moment
  const busy = new Uint8Array(n); if (run.tongue) for (let i = 0; i < n; i++) if (run.tongue.stuck[i] || run.tongue.out[i] > .07) for (let j = Math.max(0, i - 8); j <= Math.min(n - 1, i + 4); j++) busy[j] = 1;
  const idle = (a, b) => { for (let i = at(a); i < at(b); i++) if (busy[i]) return false; return true; }, letGo = (t, to) => { let i = at(t); while (i < at(to) && busy[i]) i++; return i * dt; };

  // ---- pick a mood for every frame
  const mood = new Array(n), much = new Float32Array(n).fill(1), beats = [];
  for (let i = 0; i < n; i++) {
    const t = i * dt, f = run.feel[i]; mood[i] = f in MOOD && f !== 'sad' ? f : 'focus';
    if (f === 'happy') {      // glad for a moment, then straight back to work. each one in a row excites him less
      let k = -1; while (k + 1 < hits.length && hits[k + 1] <= t) k++;
      let row = 0; while (k - row > 0 && hits[k - row] - hits[k - row - 1] < 2.6) row++;
      if (k < 0 || t - hits[k] > .85) mood[i] = 'focus'; else much[i] = Math.max(.4, 1 - .2 * row);
    }
  }
  // several scares in a row are one scare. the first one gets the face, the next ones only a bit of it, and a flicker gets nothing
  for (let i = 0, was = -1e9; i < n;) { if (mood[i] !== 'panic') { i++; continue; } let j = i; while (j < n && mood[j] === 'panic') j++; const soon = (i - was) * dt < 4; for (let k = i; k < j; k++) { if ((j - i) * dt < .16) mood[k] = 'focus'; else if (soon) much[k] = .3; } if (soon && (i - was) * dt < .5) for (let k = was; k < i; k++) { mood[k] = 'panic'; much[k] = .3; } was = j; i = j; }
  // nobody can be shocked for five seconds. it wears off
  for (let i = 0; i < n;) { if (mood[i] !== 'panic') { i++; continue; } let j = i; while (j < n && mood[j] === 'panic') j++; for (let k = i; k < j; k++) much[k] = Math.min(much[k], 1 - .75 * step(.8, 1.8, (k - i) * dt)); i = j; }
  // tipping over for a blink isn't falling, and nobody stays pleased with himself for half a minute of nothing
  for (let i = 0; i < n;) { const m = mood[i]; let j = i; while (j < n && mood[j] === m) j++; if (m === 'dizzy' && i && j < n && (j - i) * dt < .24) for (let k = i; k < j; k++) { mood[k] = mood[i - 1]; much[k] = much[i - 1]; } i = j; }
  for (let i = 0, had = 0, gap = 0; i < n; i++) { if (mood[i] === 'smug') { gap = 0; had += dt; if (had > 2.6) mood[i] = 'focus'; } else if ((gap += dt) > 5) had = 0; }
  for (let i = 0; i < n;) { const m = mood[i]; let j = i; while (j < n && mood[j] === m) j++; if (m === 'smug' && i && j < n && (j - i) * dt < .3) for (let k = i; k < j; k++) mood[k] = 'focus'; i = j; }      // a smile that short is a twitch
  // from the front of the kitchen, is he showing us his back?
  const behind = t => { const [w, x, y, z] = run.quat[at(t)][0], p = run.pos[at(t)][0], a = Math.atan2(-4.5 - p[1], -p[0]) - Math.atan2(2 * (x * y + w * z), 1 - 2 * (y * y + z * z)); return Math.cos(a) < -.35; };
  const looks = new Float32Array(n);      // how far he turns to the camera on top of a mood. 1 is all the way, half shows us his profile
  const put = (a, b, m, how = 1) => { b = b * fps >= n - 1 ? n : at(b); a = at(a); for (let i = a; i < b; i++) { mood[i] = m; much[i] = how; } };
  if (posed) mood.fill('calm');
  const last = end ? end.t : n * dt, stop = n * dt; let sigh = -9;
  // which reaction he gets goes around in a circle from try to try, so two in a row are never the same, and some get none
  const turn = past.turn ?? h % 97, deal = (k, ...list) => list[(turn + k) % list.length], slowly = [], hatOff = [], tieOff = [];
  const over = (a, b, m, how) => { for (let i = at(a); i < at(b); i++) if (mood[i] === 'focus') { mood[i] = m; much[i] = how ?? 1; } };
  // something went wrong. he holds still, slowly finds the camera, and then none of that happened
  const fail = (t, to, how) => {
    if (how === 'away' && to - t > 1.5 && behind(t)) how = 'caught'; if (how === 'none' || to - t < .5) return; const t0 = t; t = Math.min(letGo(t, to), t + .6); put(t0, t + .35, 'freeze');
    if (how === 'sad') { put(t + .35, to, 'sad'); sigh = t + .5; }
    else if (how === 'away') put(t + .35, to, 'away');
    else { const gone = how === 'caught' && to - t > 1.5 ? Math.min(to - .36, t + 2.4) : to; put(t + .35, gone, 'stare'); slowly.push([t + .35, t + (to - t < 2 ? .75 : 1)]); if (gone < to) { put(gone, Math.min(to, gone + 1.3), 'away'); slowly.push([gone, gone - .35]); } else beats.push(t + 1.3); }
  };
  const pro = whole;      // the whole burger. he knows he's good now: the stove doesn't scare him, and most of what works is just another day at work
  const again = !pro && (past.fails ?? 0) >= 4 && [0, 2].includes(turn % 5);      // he keeps failing this one, and today it gets to him

  // every try starts with total confidence
  if (!posed) { let how = deal(0, 'plain', 'blink', 'cam', 'plain', 'blink'); if (how === 'cam' && (behind(0) || behind(.6) || behind(1.3) || !idle(0, 1.2))) how = 'blink'; over(0, how === 'cam' ? 1.15 : 1, 'sure', how === 'cam' ? 1.001 : 1); if (how === 'blink') beats.push(.45); }

  hits.forEach((t, k) => { if (t >= last - .05 || (pro ? deal(k, 0, 0, 1, 0, 0) : deal(k, 0, 1, 0, 1, 1)) === 0) return; const b = Math.min(t + 1.35, (hits[k + 1] ?? 1e9) - .05, last - .05); if (b - t > .9) { for (let i = at(t + .3); i < at(b); i++) if (mood[i] === 'focus' || mood[i] === 'happy') { mood[i] = 'smug'; much[i] = 1; } const a = letGo(t + .3, b); if (b - a > .6 && idle(a, b) && deal(k, 0, 1, 1)) looks.fill(1, at(a), at(b)); beats.push(t + .55); } });

  // the first quiet moment after a fall: right side up and not in the middle of a jump
  const quiet = (from, to, len) => { let ok = 0; for (let i = at(from); i < at(to); i++) { const [, x, y] = run.quat[i][0], j = Math.min(n - 1, i + 5), p = run.pos[i][0], q = run.pos[j][0]; ok = 1 - 2 * (x * x + y * y) > .7 && Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]) < .085 && !busy[i] && ['focus', 'smug', 'happy'].includes(mood[i]) ? ok + 1 : 0; if (ok >= len * fps) return (i + 1) * dt - len; } return null; };
  const outfit = (t, a, to, how) => { const q = quiet(a, Math.min(to, a + 8), .4); if (q == null) return false; const b = Math.min(to, q + 1.7); put(q, Math.min(b, q + 1.05), how); if (b > q + 1.05) put(q + 1.05, b, 'smug', .8); (how === 'hat' ? hatOff : tieOff).push([t + .1, q + .75]); return true; };

  flips.forEach((t, k) => {
    let up = at(t); for (let ok = 0; up < n && ok < 8; up++) ok = run.feel[up] === 'dizzy' ? 0 : ok + 1;
    const back = up >= n ? n * dt : (up - 8) * dt, next = Math.min(flips[k + 1] ?? 1e9, last);
    if (back - t > 1.5) {      // still on his back. he'd like you to stop filming. if he gets up again, his hat comes first
      const how = again && up >= n ? 'sad' : deal(k, 'hat', 'caught', 'none', 'tie', 'look', 'away', 'caught');
      if (how === 'hat' || how === 'tie') { put(t + 1, t + 2.3, how); put(t + 2.3, Math.min(back, t + 3.3), 'smug', .8); if (back > t + 3.3) put(t + 3.3, back, 'away'); (how === 'hat' ? hatOff : tieOff).push([t + .1, t + 1.9]); } else fail(t + 1, back, how);
      if (up < n && how !== 'hat' && how !== 'tie' && deal(k, 1, 0, 1)) outfit(t, back, next, deal(k, 'hat', 'tie'));
    }
    else if (next - back > .9) {      // back up. first things first: the outfit
      const how = deal(k, 'hat', 'caught', 'tie', 'none', 'hat', 'away', 'tie'), a = back + .1;
      if (how === 'hat' || how === 'tie') outfit(t, a, next, how); else fail(a, Math.min(next, a + 2.6), how);
    }
  });
  // he's been hanging there by his tongue, not moving, for seconds. his eyes come over to us, and go back. his head can't, it's attached
  if (run.tongue && !posed) for (let i = 0, from = 0, next = 4; i < at(last); i++) {
    const p = run.pos[i][0], q = run.pos[from][0]; const f = run.food?.[Math.min(i, run.food.length - 1)], waits = f?.stove && (f.hot > .05 || ['bottom', 'top'].some(k => { const g = run.props?.[k]?.pos[i]; return g && g[2] > .3 && Math.hypot(g[0] - .35, g[1] - .78) < .1; })) && !run.tongue.stuck[i];      // the patty is cooking and he holds nothing: that's waiting, not stuck
    if (waits || run.tongue.out[i] < .04 || Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) > .05) { from = i; next = 4; continue; }
    if ((i - from) * dt >= next) { const t = i * dt; if (t + 2.4 < last) { put(t, t + 2, 'stuck'); beats.push(t + 1.2); } next += 9 + (turn % 3) * 2; }
  }
  let admire = null; const nods = [];
  if (end && !won) {
    const lying = flips.length && mood[at(end.t - .1)] !== 'focus' && end.type === 'stuck';
    if (end.type === 'out') { put(end.t, end.t + .3, 'panic'); put(end.t + .3, stop, deal(0, 'stare', 'away', 'stare', 'panic')); beats.push(end.t + 1.05); }   // cartoon rules: look at the camera, then drop
    else if (!lying) fail(end.t, stop, again ? 'sad' : deal(0, 'caught', 'away', 'none', 'look', 'caught', 'none', 'look'));
  } else if (won) {      // a win. he's not surprised, and he doesn't take it the same way twice in a row
    const t = Math.min(letGo(end.t + .55, stop), end.t + .9), how = pro ? deal(0, 'nothing', 'admire', 'nothing') : deal(0, 'show', 'admire', 'glance', 'nothing', 'admire', 'show', 'glance'); put(end.t, end.t + .45, 'happy', how === 'nothing' ? .35 : 1); put(end.t + .45, stop, 'smug');
    if (how === 'admire') { admire = t; nods.push(t + .4); }                                                    // looks over his own work. one nod. yes. good
    else if (how === 'glance') { looks.fill(1, at(t), at(t + .75)); put(t + .8, stop, 'expert'); }              // did you see that. anyway
    else if (how === 'nothing') { put(end.t + .45, stop, 'expert'); beats.push(t + .6); }                         // of course it worked
    else { looks.fill(1, at(t), n); beats.push(t + .45); }
  }

  // ---- cooking. only from what the food really did, each thing gets one small reaction, and only if he's up and free to notice
  const food = run.food ?? [], props = run.props ?? {}, chops = [];
  const aims = new Array(n), free = m => m === 'focus' || m === 'happy';
  const beat = (t, ...parts) => {      // parts: [seconds, mood, how much]. waits up to a second for a good moment, otherwise lets it go
    const len = parts.reduce((a, p) => a + p[0], 0), ok = i => free(mood[i]) && !busy[i];
    for (let i = at(t); i <= at(t + 1); i++) {
      const j = i + Math.ceil(len * fps); if (j >= at(last)) return false; let k = i; while (k < j && ok(k)) k++; if (k < j) { i = k; continue; }
      let u = i * dt; for (const [s, m, a, aim] of parts) { put(u, u + s, m, a); if (aim) for (let z = at(u); z < at(u + s); z++) aims[z] = aim; if (m === 'stare') beats.push(u + s * .6); u += s; } return true;
    }
    return false;
  };
  // the flame comes on. he did that. a try can end right there, so then the jump comes first and the gloating waits
  const kq = props.knob?.quat, lit = i => food.length ? !!food[Math.min(i, food.length - 1)].stove : !!kq && 2 * Math.asin(Math.min(1, Math.abs(kq[Math.min(i, kq.length - 1)][2]))) > .8;
  if (!pro && (food.length || kq)) for (let i = 1, was = -1e9; i < n; i++) if (lit(i) && !lit(i - 1) && i * dt - was > 6) {
    was = i * dt; if (won && Math.abs(was - end.t) < .3) { put(was, was + .4, 'panic', .9); put(was + .4, was + 1.1, 'happy'); put(was + 1.1, stop, 'smug'); admire = null; nods.length = 0; looks.fill(0); looks.fill(1, at(was + 1.25), n); } else beat(was, [.4, 'panic', .9]);
  }
  if (food.length) {
    const seen = {}, once = (k, t, ...parts) => { if (t - (seen[k] ?? -1e9) > 6) { seen[k] = t; beat(t, ...parts); } }, big = a => Math.max(0, ...(a ?? []).flat()), sum = o => Object.values(o ?? {}).reduce((a, b) => a + b, 0);
    let side = 0;
    for (let i = 1; i < Math.min(n, food.length); i++) {
      const a = food[i - 1], b = food[i], t = i * dt, q = props.patty?.quat[i], p = props.patty?.pos[i], over = (k, v) => big(a[k]) < v && big(b[k]) >= v;
      if (over('patty_sides', 1.4) || over('toast_each', 1.4)) once('burnt', t, [.35, 'panic', .35], [1.5, 'stare']);
      if (over('season', 1.4)) once('salty', t, [1.2, 'stare']);
      if (b.drip?.some(d => !d[1])) once('missed', t + .3, [1.3, 'away']);                                   // that sauce was already there
      if (sum(b.cut) > sum(a.cut) + .001) chops.push(t);
      if (q && b.hot > .05) {      // a real flip: other side up, and it landed back in the pan
        const up = 1 - 2 * (q[1] ** 2 + q[2] ** 2), now = Math.abs(up) > .8 && Math.hypot(p[0] - .35, p[1] - .78) < .1 && p[2] > .3 ? Math.sign(up) : 0;
        if (now && side && now !== side && !seen.flip) once('flip', t + .1, [1, 'smug', 1.001]); if (now) side = now;
      }
    }
  }
  // it didn't work and he's having another go at the same thing (meta.retry, in seconds). a short stop, and then that was the plan all along. some get nothing
  // the cheese slid off the patty in one of the stacking jobs. it really has to have been on there, and stay off for .4 s. twice a try at most
  const slips = []; if (L >= 11 && !whole && props.cheese && props.patty) {
    const off = i => { const c = props.cheese.pos[i], p = props.patty.pos[i], d = Math.hypot(c[0] - p[0], c[1] - p[1]), h = c[2] - p[2]; return d > .055 || h < .005 ? 1 : d < .045 && h > .01 ? 0 : .5; };
    for (let i = 0, on = 0, gone = 0, m = Math.min(n, props.cheese.pos.length, props.patty.pos.length); i < m && slips.length < 2; i++) { const o = off(i); if (o === 0) { on++; gone = 0; } else if (o === 1) gone++; if (gone >= .4 * fps) { if (on >= .2 * fps && !(slips.at(-1) > i * dt - 8)) slips.push(i * dt); on = gone = 0; } }
  }
  [...(run.meta?.retry ?? []), ...slips].forEach((t, k) => { const how = deal(k, 'away', 'none', 'cam', 'none', 'away'); if (how !== 'none' && t < last - 1 && !beat(t, [.35, 'freeze'], how === 'cam' && !behind(t + .8) ? [.9, 'stare'] : [.9, 'away']) && mood[at(t + .1)] === 'focus' && mood[at(t + 1.2)] === 'focus') { put(t + .1, t + 1.2, 'stuck'); beats.push(t + .8); } });      // his tongue is busy, so only his eyes come over
  // ---- the kitchen, as he sees it. things only count when he's really near them
  const see = (i, g) => { const p = run.pos[i][0], v = unrot(run.quat[i][0], [g[0] - p[0], g[1] - p[1], g[2] - p[2]]); return [Math.hypot(g[0] - p[0], g[1] - p[1]), Math.atan2(v[1], v[0]), Math.atan2(v[2], Math.hypot(v[0], v[1]))]; };
  const spot = d => i => d.pos[Math.min(i, d.pos.length - 1)], near = (g, r, from = 1.05, side = 0) => { let any = null; for (let i = at(from); i < at(last) - fps; i++) { const [d, y] = see(i, g(i)); if (d < r && Math.abs(y) < 1.9 && Math.abs(y) > side && mood[i] === 'focus') { const j = Math.min(n - 1, i + 15), q = run.pos[j][0], p = run.pos[i][0]; if (Math.hypot(q[0] - p[0], q[1] - p[1]) < .13) return i * dt; any ??= i * dt; } } return any; };      // rather when he's not mid jump
  const catchHim = (g, r, a, side, ...ways) => { for (let t = near(g, r, a, side), k = 0; t != null && k < 12; k++, t = near(g, r, t + 1.1, side)) for (const w of ways) if (beat(t, ...w)) return t; return null; };
  const meals = Object.entries(props).filter(([k]) => /^(patty|cheese|tomato|lettuce|pickle|top|bottom)/.test(k)), last1 = at(last), pickle = meals.filter(([k]) => k.startsWith('pickle')).sort(([, a], [, b]) => see(last1, spot(a)(last1))[0] - see(last1, spot(b)(last1))[0])[0];      // the slice that ends up closest to him
  if (!posed) {
    // the food he just did, if it's still up there. the nearest piece
    if (admire != null) { const i = at(admire), g = meals.map(([, d]) => spot(d)).filter(d => d(i)[2] > .3).sort((a, b) => see(i, a(i))[0] - see(i, b(i))[0])[0]; if (g && see(i, g(i))[0] < .9) aims.fill(g, i, n); else { nods.length = 0; looks.fill(1, i, n); beats.push(admire + .45); } }
    // food on the floor. a chef sees that and it hurts
    for (const [k, d] of meals) { if (k !== 'patty' && !deal(0, 1, 1, 0, 1)) continue; let i = 1; while (i < n && !(d.pos[Math.min(i, d.pos.length - 1)][2] < .12 && d.pos[Math.max(0, Math.min(i, d.pos.length) - 25)][2] > .3)) i++; if (i < n && see(i, spot(d)(i))[0] < 1 && beat(i * dt + .1, [.3, 'freeze', 1, spot(d)], [k === 'patty' ? 1.8 : k.startsWith('pickle') ? 1.5 : 1, 'loss', 1, spot(d)])) break; }
    const jar = pickle ? spot(pickle[1]) : props.jar ? spot(props.jar) : () => [-.35, .92, .42], stove = () => [.35, .74, .4];
    if (deal(0, 1, 0, 0, 1, 0)) { const w = [[[.35, 'notice', 1, jar], [1.4, 'love', 1, jar]], [[1.2, 'love', 1, jar]], [[.85, 'love', 1, jar]]]; catchHim(jar, 1.05, 1.05, .8, ...w) ?? catchHim(jar, .95, 1.05, .45, ...w) ?? (pickle ? catchHim(jar, .7, 1.05, 0, ...w) : null); }
    if (!pro && deal(1, 1, 1, 0, 1)) for (let t = 1.05 - 6, k = 0; t != null && k < 2; k++) t = catchHim(stove, .95, t + 6, 0, [[.4, 'notice', 1, stove], [1.3, 'wary', 1, stove]], [[1.1, 'wary', 1, stove]], [[.8, 'wary', 1, stove]]);
    // while he works his tongue is busy, so the looks he can't help mostly happen on the way there: pickles, or that stove
    const glance = (g, r, ways) => { const [d, y] = see(at(.5), g(at(.5))); if (d > r || Math.abs(y) > 1.9 || Math.abs(y) < .3 || !idle(.1, 1.05) || (run.meta?.lesson ?? 0) < 4) return; for (let i = at(.1); i < at(1); i++) if (mood[i] !== 'sure') return; let u = .1; for (const [s, m] of ways) { for (let i = at(u); i < at(u + s); i++) if (mood[i] === 'sure' || mood[i] === 'focus') { mood[i] = m; much[i] = 1; aims[i] = g; } u += s; } };
    if (!mood.includes('love') && !mood.includes('wary')) { const w = deal(0, 0, 1, 0, 2, 0, 1); if (w === 1) glance(jar, 1.7, [[.25, 'notice'], [1.05, 'love']]); if (w === 2 && !pro) glance(stove, 1.5, [[.25, 'notice'], [1.05, 'wary']]); }
    // it didn't work, he has no comment, and the only time he sits still is right after. so: the pickles are right there. or it was the stove's fault
    if (end && !won && end.type !== 'out') { const a = letGo(end.t + .4, stop), g = i => mood[i] === 'focus'; let ok = stop - a > 1.1; for (let i = at(a); i < n && ok; i++) ok = g(i);
      const by = (q, r) => { const [d, y] = see(at(a), q(at(a))); return d < r && Math.abs(y) < 2.1; }, pan = props.patty && food[Math.min(at(a), food.length - 1)]?.hot > .05 && Math.hypot(spot(props.patty)(at(a))[0] - .35, spot(props.patty)(at(a))[1] - .78) < .1 ? spot(props.patty) : null, thing = !ok ? null : pan && by(pan, 1.1) ? [pan, 'watch'] : !pro && by(stove, .8) ? [stove, 'wary'] : by(jar, 1.15) ? [jar, 'love'] : null;
      if (thing && deal(0, 1, 1, 0)) { put(a, a + .3, 'notice'); put(a + .3, stop, thing[1]); aims.fill(thing[0], at(a), n); } }
    // food in the pan, the patty or his bun: he doesn't look away, he hardly blinks
    for (const k of ['patty', 'bottom', 'top']) if (props[k] && food.length) { const p = spot(props[k]); for (let i = 0; i < Math.min(at(last), food.length); i++) { const g = p(i), [d, y] = see(i, g); if (mood[i] === 'focus' && (k !== 'patty' || food[i].hot > .05) /* hot is only the patty's */ && food[i].stove && g[2] > .3 && Math.hypot(g[0] - .35, g[1] - .78) < .1 && d < 1.1 && Math.abs(y) < 1.9 && (!busy[i] || Math.hypot(...run.tongue.tip[i].map((v, k) => v - g[k])) < (run.tongue.stuck[i] ? .16 : .2))) { mood[i] = 'watch'; aims[i] = p; } }
      if (k !== 'patty') for (let i = 0, w = -1; i < n; i++) if (mood[i] === 'watch') { if (w >= 0 && i - w > 1 && (i - w) * dt < .4 && aims[w] === aims[i]) { let ok = true; for (let q = w + 1; q < i; q++) ok &&= mood[q] === 'focus'; if (ok) for (let q = w + 1; q < i; q++) { mood[q] = 'watch'; aims[q] = aims[i]; } } w = i; } else if (mood[i] !== 'focus') w = -1;      // he doesn't look up from his bun for a blink
      for (let i = 0; i < n;) { if (mood[i] !== 'watch') { i++; continue; } let j = i; while (j < n && mood[j] === 'watch') j++; if ((j - i) * dt < .5) for (let k = i; k < j; k++) { mood[k] = 'focus'; aims[k] = undefined; } i = j; } }
    // a try stops the moment the food is lost or ruined, so he only finds out after that. he watches it go, and then he slowly finds the camera
    if (end && end.type !== 'out') {
      const z = (d, i) => spot(d)(i)[2], up = i => { const [, x, y] = run.quat[i][0]; return 1 - 2 * (x * x + y * y); }, t = Math.min(letGo(end.t, stop), end.t + .6), j = at(t + .5), k0 = at(end.t);
      const sees = g => { const [d, y] = see(j, g(j)); return d < 1.3 && Math.abs(y) < 2.3; }, f = food[Math.min(k0 + 2, food.length - 1)], most = v => Math.max(0, ...(v ?? []).flat());
      const lost = Object.entries(props).filter(([k, d]) => /^(patty|cheese|salt|pepper|shaker|ketchup|mustard|tomato|lettuce|pickle|top|bottom)/.test(k) && z(d, n - 1) < .12 && z(d, at(end.t - 1.2)) > .3).filter(([k]) => !won || !/^(salt|pepper|shaker|ketchup|mustard)/.test(k)).sort(([a]) => a === 'patty' ? -1 : 0)[0];      // it's seasoned. where the shaker went isn't his problem
      const bun = f && most(f.toast_each) >= 1.38 && (f.toast_each[0] >= f.toast_each[1] ? props.bottom : props.top), ruined = !lost && !won && f && (bun || props.patty && (most(f.patty_sides) >= 1.38 || most(f.season) >= 1.38)), g = lost ? spot(lost[1]) : ruined ? spot(bun || props.patty) : null;
      const clear = () => { for (const l of [beats, nods]) for (let i = l.length; i--;) if (l[i] >= end.t) l.splice(i, 1); for (let i = slowly.length; i--;) if (Math.max(...slowly[i]) >= end.t) slowly.splice(i, 1); looks.fill(0, k0); aims.fill(undefined, k0); };
      if (up(j) > .3 && up(n - 1) > .3) {
        if (g && stop - t > 1.2 && mood[at(t + .6)] !== 'sad' && sees(g) && (won || ruined || lost[0] === 'patty' || mood[at(t + .6)] !== 'focus' && deal(0, 1, 0, 1, 0, 0, 1))) {
          const m = t + (behind(t + .9) ? .8 : ruined ? .95 : 1.15), long = stop - m < .55 || !behind(m) && deal(1, 0, 1, 0);      // sometimes he can't take his eyes off it at all
          clear(); put(end.t, t + .4, 'freeze'); put(t + .4, long ? stop : m, ruined ? 'watch' : 'loss'); aims.fill(g, at(t), long ? n : at(m)); if (!long) { put(m, stop, 'stare'); slowly.push([m, m + .4]); }
        } else if (won && lost) { clear(); put(end.t, stop, 'focus'); }                // it counted, but now it's on the floor. nothing to be smug about
      } else if (won) { clear(); let i = k0; while (i < n && up(i) > .3) i++; let q = n; while (q > i && up(q - 1) > .3) q--; put(end.t, i * dt, 'panic', .6); put(i * dt, stop, 'dizzy'); if (q < n - 8) put((q + 5) * dt, stop, 'expert'); }      // it worked, and then he fell over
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

  for (let i = 1; i < n; i++) looks[i] = Math.min(looks[i], looks[i - 1] + .06);      // he takes his time turning round

  // ---- eyes jump from thing to thing and rest there, like real ones
  let gy = 0, gp = 0, held = 9, rest = 1.4, watched = 0;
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
    if (looks[i] && mood[i] === 'smug') T.cam[i] = looks[i]; if (much[i] > 1 || (posed && gy === 0)) T.cam[i] = 1;
    if (mood[i] === 'freeze' && !aims[i]) { T.gy[i] = i ? T.gy[i - 1] : 0; T.gp[i] = i ? T.gp[i - 1] : 0; T.hy[i] = i ? T.hy[i - 1] : 0; T.hp[i] = i ? T.hp[i - 1] : 0; continue; }
    // the longer it cooks the closer he gets, and now and then he checks it from another angle. that part you can see from behind
    watched = mood[i] === 'watch' ? watched + dt : Math.max(0, watched - dt * 4); if (mood[i] === 'watch') { const c = step(.5, 7, watched), w = Math.floor((watched + 1) / 3.2); T.lean[i] -= 13 * c; T.up[i] += .022 * c; T.hr[i] = w ? (w + turn) % 2 ? 13 : -13 : 0; }
    if (aims[i]) {      // looking at one thing, head and all. the stove only gets the corner of his eye
      const [, a, b] = see(i, aims[i](i)), side = mood[i] === 'wary' ? (a < 0 ? -1 : 1) : 0;
      T.hy[i] = side ? clamp(a / D * .5 - side * 42, -36, 36) : ['loss', 'love', 'notice', 'smug'].includes(mood[i]) || mood[i] === 'freeze' ? clamp(a / D * .85, -62, 62) : clamp(a / D * .62, -44, 44); T.gy[i] = Math.max(-1.35, Math.min(1.35, a)); T.gp[i] = Math.max(-.85, Math.min(.5, b < -.2 ? b * 1.3 : b)); T.hp[i] += Math.max(-14, Math.min(22, -b / D * .45)); if (side) T.hr[i] = -side * 11; continue;
    }
    const own = ['sad', 'dizzy', 'hat', 'tie'].includes(mood[i]) ? 0 : 1;
    T.gy[i] = gy * own; T.gp[i] = (m.gp ?? 0) * D + gp * own; T.hy[i] = gy / D * .3 * own; T.hp[i] += -gp / D * .2 * own;
    if (mood[i] === 'dizzy') { const a = i * dt * 5.2; T.hr[i] = 7 * Math.sin(a); T.hp[i] = 6 * Math.cos(a); }
  }
  // if he's off again and spinning round, the look is over
  const yaw = i => { const [w, x, y, z] = run.quat[clamp(i, 0, n - 1)][0]; return Math.atan2(2 * (x * y + w * z), 1 - 2 * (y * y + z * z)); };
  if (!posed) for (let i = 0, off = false; i < n; i++) { if (T.cam[i] <= 0) { off = false; continue; } off ||= Math.abs(Math.sin((yaw(i + 14) - yaw(i)) / 2)) > .42; if (off) T.cam[i] = 0; }
  for (const [a, b] of slowly) for (let i = at(Math.min(a, b)); i < at(Math.max(a, b)); i++) T.cam[i] *= a < b ? step(a, b, i * dt) : 1 - step(b, a, i * dt);      // backwards is easing out of it
  for (const t of nods) for (let i = at(t); i < at(t + .7); i++) T.hp[i] += 30 * Math.sin((i * dt - t) / .7 * Math.PI) ** 2;
  if (nods.length) for (let i = at(admire); i < at(nods[0]); i++) T.hr[i] += turn % 2 ? 15 : -15;      // tilts his head at it first
  for (const [a, b] of hatOff) for (let i = at(a); i < at(b); i++) T.hk[i] = turn % 2 ? 24 : -24;
  for (const [a, b] of tieOff) for (let i = at(a); i < at(b); i++) T.tk[i] = turn % 2 ? 26 : -26;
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
    if (m !== 'panic' && m !== 'dizzy' && m !== 'stare' && m !== 'stuck' && m !== 'freeze' && (m !== 'watch' || rnd() < .3)) blink(t, .17 + .4 * Math.max(posed ? 1 : e, m === 'smug' || m === 'sad' ? .6 : 0));
    t += rnd() < .15 && !e && !posed ? .3 : 2.2 + rnd() * 2.4 + e;
  }
  for (const t of beats) blink(t, .46);
  for (const t of chops) blink(t - .03, .2);
  for (let i = 4, wait = 0; i < n - 1; i++) {
    const v0 = (run.pos[i - 2][0][2] - run.pos[i - 4][0][2]) * fps / 2, v1 = (run.pos[i + 1][0][2] - run.pos[i][0][2]) * fps; wait -= dt;
    if (v0 < -1.15 && v1 - v0 > 1.1 && wait < 0) { blink(i * dt - .04, .24); wait = 1.2; }
  }

  // frogs shut their eyes when the tongue goes out
  if (run.tongue) for (let i = 1; i < n; i++) if (run.tongue.out[i] > .02 && run.tongue.out[i - 1] <= .02 && !['notice', 'love', 'wary', 'hat', 'tie', 'watch', 'stare', 'stuck'].includes(mood[i])) blink(i * dt - .03, .26);

  // ---- breathing: quicker when he's losing it. one big sigh after a fail
  const br = T.br = new Float32Array(n), th = T.th = new Float32Array(n); let a = 0, b = 0;
  for (let i = 0; i < n; i++) {
    const c = calm[i], u = (i * dt - sigh) / 1.0; a += dt * (2.6 - 1.7 * c) * 2 * Math.PI * .55; b += dt * (3.4 - 1.8 * c) * 2 * Math.PI * .8;
    br[i] = .012 * Math.sin(a) * (posed ? 1 : 1 - .95 * Math.max(0, T.cam[i], T.fr[i])) + (u > 0 && u < 1 ? (u < .35 ? .055 * step(0, .35, u) : .055 - .085 * step(.35, .75, u) + .03 * step(.75, 1, u)) : 0); th[i] = .5 + .5 * Math.sin(b);
  }

  // ---- the hat is a loose fit
  const hx = T.hx = new Float32Array(n), ht = T.ht = new Float32Array(n);
  for (let i = 1, x = 0, y = 0, vx = 0, vy = 0; i < n; i++) {
    const j = clamp(i, 3, n - 4), A = [0, 1, 2].map(k => n < 7 ? 0 : (run.pos[j + 3][0][k] - 2 * run.pos[j][0][k] + run.pos[j - 3][0][k]) * fps * fps / 9), l = unrot(run.quat[i][0], A);
    vx += (-190 * x - 13 * vx - clamp(l[0], -14, 14) * 3.2) * dt; vy += (-190 * y - 13 * vy - clamp(l[1], -14, 14) * 3.2) * dt; x += vx * dt; y += vy * dt;
    hx[i] = clamp(x, -.3, .3); ht[i] = clamp(y, -.3, .3);
  }

  const keys = Object.keys(T), out = {};
  return { mood, posed, at(x) { const i = clamp(Math.floor(x), 0, Math.max(0, n - 2)), j = Math.min(n - 1, i + 1), k = clamp(x - i, 0, 1); for (const c of keys) out[c] = T[c][i] + (T[c][j] - T[c][i]) * k; out.t = x / fps; return out; } };
}
