import { Stage, SHOTS } from './stage.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
const $ = s => document.querySelector(s), el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const num = n => Math.max(1, n).toLocaleString('en-US'), phone = matchMedia('(max-width:640px)').matches;
const box = $('.stage'), s = new Stage($('.stage canvas'), phone ? { shadows: 1024 } : {});
let data = { runs: [], lessons: [], footage: [], progress: [] }, t = 0, speed = 1, playing = true, hold = 0, last = performance.now(), dirty = true, seen = true;
let cur = null, live = true, liveAt = 0, next = null, want = 0, tab = 'fails', shown = 24, key = '';
s.shot = 'wide'; const frame = () => box.classList.toggle('wide', s.shot === 'wide'); frame();
const fit = () => { s.size(box.clientWidth, box.clientHeight); dirty = true; }; new ResizeObserver(fit).observe(box); fit();
new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; }).observe(box);      // don't draw what nobody sees, he needs the computer to train

// ---- her own view. only on this page: it borrows the stage's camera and never touches the filming angles
const cam = s.cam, grab = new OrbitControls(cam, $('.stage canvas')), preset = s.camera.bind(s);
Object.assign(grab, { enableDamping: true, dampingFactor: .09, rotateSpeed: .8, minDistance: .45, maxDistance: 11, maxPolarAngle: 1.53 });
let free = false, back = null, pull = 0, down = null, tapped = null, outside = 0;
s.camera = (t, i, k) => {
  if (free) { s.frank.root.visible = true; s.set(); return; }      // she's holding it, leave it alone
  preset(t, i, k); if (!back) return;
  const u = Math.min(1, (performance.now() - back.at) / 600), e = 1 - (1 - u) ** 3, to = [cam.position.clone(), cam.quaternion.clone(), cam.fov];      // gliding back
  cam.position.lerpVectors(back.pos, to[0], e); cam.quaternion.slerpQuaternions(back.turn, to[1], e); cam.fov = back.fov + (to[2] - back.fov) * e; cam.updateProjectionMatrix(); if (u === 1) back = null;
};
const marks = () => { [...$('#shots').children].forEach(b => b.classList.toggle('on', !free && b.textContent === s.shot)); $('#film').disabled = free; };
function still() { grab.enableDamping = false; grab.update(); grab.enableDamping = true; pull = 0; }      // drop any leftover glide
function take() {              // start from exactly what's on screen, turning around whatever is at his distance
  if (free || !s.run) return; const f = cam.getWorldDirection(cam.position.clone()), him = s.frank.parts.frank.getWorldPosition(cam.position.clone());
  const p = cam.position.clone(), q = cam.quaternion.clone(); still(); cam.position.copy(p); cam.quaternion.copy(q);
  grab.target.copy(p).addScaledVector(f, Math.max(.6, Math.min(9, him.sub(p).dot(f)))); free = true; back = null; marks();
}
function letGo(shot, glide = true) { if (free) { back = glide ? { at: performance.now(), pos: cam.position.clone(), turn: cam.quaternion.clone(), fov: cam.fov } : null; still(); } free = false; s.shot = shot; frame(); marks(); dirty = true; }
function steer(dt) {           // every frame while she has it
  if (Math.abs(pull) > 1e-4) {
    const step = pull * (1 - Math.exp(-dt * 11)), o = cam.position.clone().sub(grab.target), d = o.length(); pull -= step;
    cam.position.copy(grab.target).addScaledVector(o, Math.max(grab.minDistance, Math.min(grab.maxDistance, d * Math.exp(step))) / d); dirty = true;
  }
  grab.rotateSpeed = Math.min(.8, box.clientHeight / 550);      // a small screen would turn too fast
  if (grab.update()) dirty = true;
  const g = grab.target, was = g.clone(); g.set(Math.max(-2.4, Math.min(2.8, g.x)), Math.max(.05, Math.min(1, g.y)), Math.max(-1.3, Math.min(1.5, g.z)));      // what she looks at stays in the kitchen
  if (!was.equals(g)) { cam.position.add(g.clone().sub(was)); dirty = true; }
}
box.addEventListener('pointerdown', e => { down = { x: e.clientX, y: e.clientY, moved: false }; if (!e.isPrimary) take(); }, true);
box.addEventListener('pointermove', e => { if (down && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 2) { down.moved = true; take(); } }, true);
addEventListener('pointercancel', () => { down = null; });
addEventListener('pointerup', e => {      // two quick taps or clicks in one place: back to wide. works with a finger too
  if (!down) return; const quick = !down.moved && e.isPrimary && e.button === 0, n = performance.now(); down = null; if (!quick) { tapped = null; return; }
  if (tapped && n - tapped.at < 400 && Math.hypot(e.clientX - tapped.x, e.clientY - tapped.y) < 30) { tapped = null; letGo('wide'); } else tapped = { at: n, x: e.clientX, y: e.clientY };
});
addEventListener('wheel', e => { if (!box.contains(e.target)) outside = performance.now(); }, { passive: true });
box.addEventListener('wheel', e => {
  if (performance.now() - outside < 180) { outside = performance.now(); return; }      // she's scrolling the page and the view just slid under the mouse
  e.preventDefault(); e.stopPropagation(); take(); const d = e.deltaY * (e.deltaMode ? 16 : 1);
  pull = Math.max(-1.5, Math.min(1.5, pull + Math.max(-120, Math.min(120, d)) * (e.ctrlKey ? .01 : .0018)));      // ctrlKey is how chrome says pinch
}, { capture: true, passive: false });
if (!navigator.maxTouchPoints) {      // safari on a mac has its own pinch
  let was = 1; box.addEventListener('gesturestart', e => { e.preventDefault(); was = 1; take(); });
  box.addEventListener('gesturechange', e => { e.preventDefault(); pull -= Math.log(e.scale / was); was = e.scale; }); box.addEventListener('gestureend', e => e.preventDefault());
}

// ---- what's playing
const kept = new Map();       // clips already loaded, so dragging through time is instant
async function get(id) {
  if (!kept.has(id)) {
    const p = fetch(`/runs/${id}.json`).then(r => { if (!r.ok) throw Error(id); return r.json(); }); p.catch(() => kept.delete(id)); kept.set(id, p);
    if (kept.size > (phone ? 16 : 40)) kept.delete(kept.keys().next().value);
  }
  return kept.get(id);
}
function put(run, at = 0) { if (run.meta.lesson === 10) for (const f of run.food ?? []) f.season = [[0, 0], [0, 0]];      // the sauce is counted in the seasoning's place, and the kitchen drew pepper out of the bottles
  s.load(run); cur = run.meta; $('.tries').textContent = num(cur.attempt); t = Math.min(at, s.dur); hold = 0; dirty = true; mark(); }
async function open(id, at) {
  const w = ++want; next = null;
  try { const r = await get(id); if (w === want) put(r, at === 'same' ? t % Math.max(.1, (r.pos.length - 1) / r.fps) : at); } catch (e) { console.warn('no clip', e.message); }
}
async function newest() {      // his movement right now if there is any, otherwise the last recording
  if (!live) return;
  const now = data.now ?? Date.now() / 1000, lastRun = data.runs.at(-1);
  if (!playing && s.run) return;      // she paused it to look at something
  if (data.live && (now - data.live < 120 || data.live > (lastRun?.made ?? 0))) {
    if (data.live === liveAt) return; const w = ++want;
    try { const r = await (await fetch('/api/live')).json(); if (w !== want || !live) return; liveAt = data.live; r.meta.live = r.meta.made; if (s.run && playing && cur?.live) next = r; else put(r); } catch { }
  } else if (lastRun && cur?.id !== lastRun.id) open(lastRun.id);
}
function goLive(on) { if (on && !live) { liveAt = 0; cur = null; } live = on; next = null; $('#live').classList.toggle('on', on); if (on) { $('#when').value = $('#when').max; newest(); } }
function play(on) { playing = on; $('#play').textContent = on ? 'pause' : 'play'; }

// ---- first try to now
let stops = [];
function timeline() {
  const r = data.runs, step = Math.max(1, r.length / 80); let n = 0;
  stops = r.filter((m, i) => { const yes = m.tag || i >= n; if (i >= n) n += step; return yes; });
  const w = $('#when'), at = w.value; w.max = stops.length; w.value = live ? stops.length : at;      // the last spot is "now"
}
$('#when').oninput = e => { const m = stops[+e.target.value]; if (!m) return goLive(true); goLive(false); play(true); open(m.id, 'same'); };
$('#when').onpointerenter = $('#when').onpointerdown = () => { const k = Math.max(1, stops.length / 12); for (let i = 0; i < stops.length; i += k) get(stops[Math.floor(i)].id).catch(() => { }); };
$('#first').onclick = () => { if (!stops.length) return; goLive(false); $('#when').value = 0; play(true); open(stops[0].id); };
$('#live').onclick = () => { play(true); goLive(true); };

// ---- buttons
for (const n of [...SHOTS].sort((a, b) => (b === 'wide') - (a === 'wide'))) { const b = el('button', n === s.shot ? 'on' : '', n); b.onclick = () => letGo(n); $('#shots').append(b); }
$('#play').onclick = () => play(!playing);
$('#slow').onclick = () => { speed = speed === 1 ? .25 : 1; $('#slow').classList.toggle('on', speed !== 1); };
$('#clip').oninput = e => { t = e.target.value * (s.dur || 0); dirty = true; play(false); };
addEventListener('keydown', e => { if (e.key === ' ' && !e.target.closest('button,input,video')) { e.preventDefault(); play(!playing); } });
const post = async (url, body = {}) => { try { const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); return r.ok && (await r.json()).ok; } catch { return false; } };
async function press(b, job, yes, no, rest = 1800) { const was = b.textContent; b.disabled = true; b.textContent = await job() ? yes : no; setTimeout(() => { b.textContent = was; b.disabled = false; marks(); }, rest); }
$('#film').onclick = e => { const m = cur; if (m) press(e.target, () => post('/api/film', { id: m.id, live: m.live, shot: s.shot, slow: speed !== 1 }), 'on the list', "didn't work"); };
$('#test').onclick = e => press(e.target, () => post('/api/test'), 'sent', "didn't send", 5200);
$('#ok').onclick = async () => { if (await post('/api/ok')) $('#need').hidden = true; };

// ---- the tabs
const WHY = { flipped: 'flipped', out: 'fell out', stuck: 'stuck' };
let drawn = new Map(), using = new Map();      // what's on the list stays put. only what changed is drawn again
const keep = (k, make) => { k = tab + k; const x = using.get(k) ?? drawn.get(k) ?? make(); using.set(k, x); return x; };
function lay(L, now) { now.forEach((x, i) => { if (L.children[i] !== x) L.insertBefore(x, L.children[i] ?? null); }); while (L.children.length > now.length) L.lastChild.remove(); drawn = using; using = new Map(); }
const failOf = m => m.fail ?? m.events?.find(e => WHY[e.type]);
document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { tab = b.dataset.tab; shown = 24; if (tab === 'log' || tab === 'script') loadLog(); document.querySelectorAll('[data-tab]').forEach(x => x.classList.toggle('on', x === b)); list(); });
$('#more').onclick = () => { shown += 24; list(); };
const mark = () => { for (const b of $('#list').children) if (b.dataset.id) b.classList.toggle('on', !cur?.live && b.dataset.id === cur?.id); };
function card(m) {
  const f = failOf(m), b = el('button', '', tab === 'fails' ? WHY[f.type] : m.title); b.dataset.id = m.id; b.append(el('small', '', num(m.attempt)));
  b.onclick = () => { goLive(false); const i = stops.findIndex(x => x.made >= m.made); $('#when').value = i < 0 ? stops.length - 1 : i; play(true); open(m.id, tab === 'fails' ? Math.max(0, f.t - 1.5) : 0); box.scrollIntoView({ behavior: 'smooth', block: 'center' }); };
  return b;
}
const near = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { e.target.src = e.target.dataset.src; near.unobserve(e.target); } }, { rootMargin: '200px' });
const vid = f => `/footage/${f.split('/').map(encodeURIComponent).join('/')}${data.made?.[f] ? `?t=${data.made[f]}` : ''}`, clock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
const label = c => [c.type?.replace(/[_-]/g, ' '), c.posed && 'posed', c.copy && 'practice copy', c.slow > 1 && 'slow mo', c.lesson > 3 && { true: 'old tongue', partly: 'partly old tongue' }[c.before_tongue_fix], c.before_real_cutting && 'old cutting', c.speed, c.step && 'step ' + c.step, c.tries != null && (c.tries > 1 ? num(c.tries) + ' tries' : c.type !== 'intro' && 'first try')].filter(Boolean).join(', ');
function notes(c, v) {         // the words beside a video. with v, the moments can be clicked
  const d = el('div', 'notes'); d.append(el('small', 'type ' + (/fail/.test(c.type) ? 'fail' : /win/.test(c.type) ? 'win' : ''), label(c)), el('h3', '', c.title));
  for (const [k, x] of [['', c.what], ['why', c.why], ['fact', c.fact], ['why', v && c.angle_why]]) if (x) d.append(el('p', k, x));
  const laps = (c.timecodes ?? []).map(x => ({ t: x.from, see: (x.first_try === x.last_try ? `try ${num(x.first_try)}` : `tries ${num(x.first_try)} to ${num(x.last_try)}`) + (x.text ? ', ' + x.text : '') }));
  const box = (laps.length || c.watch?.length > 8) && !v ? fold(c.file, 'what happens when') : d; if (box !== d) d.append(box);      // the long lists stay shut until she wants them
  for (const w of laps.length ? laps : [c.watch ?? []].flat()) {
    const at = w.t, x = w.see; if (!x) continue;
    const b = el(v && at != null ? 'button' : 'p', 'watch', (at != null ? clock(at) + ' ' : '') + x.replace(/ Why it matters: /, '\nwhy it matters: ')); if (v && at != null) b.dataset.at = at, b.onclick = () => { v.currentTime = Math.max(0, at - .5); v.play().catch(() => { }); }; box.append(b);
  }
  return d;
}
const lapse = c => /lapse/.test(c.type ?? ''), angle = c => lapse(c) ? (c.short ? 'short' : 'full') : c.slow > 1 ? 'slow mo' : c.angle ?? 'wide';
function angles(m, on, pick) { const d = el('div', 'angles'); if (m.alts.length) for (const c of [m, ...m.alts]) { const b = el('button', c === on ? 'on' : '', angle(c)); b.onclick = () => pick(c); d.append(b); } return d; }
function big(m, first = m) {   // one moment. switching angle stays at the same second
  const v = el('video'), side = el('div'), left = el('div'); let now = null;
  v.controls = v.playsInline = v.autoplay = v.loop = true;
  const pick = c => {
    const at = now && !lapse(c) ? v.currentTime / (now.slow || 1) * (c.slow || 1) : 0, x = el('button', 'shut', 'close'); now = c;
    v.src = vid(c.file); v.ontimeupdate = () => { const bs = [...side.querySelectorAll('[data-at]')], on = bs.findLast(b => +b.dataset.at <= v.currentTime + .05); for (const b of bs) b.classList.toggle('on', b === on); };      // marks the moment that's playing
    v.onloadedmetadata = () => { v.currentTime = Math.min(at, v.duration - .05); }; x.onclick = () => $('#big').close();
    side.replaceChildren(notes(c, v)); left.replaceChildren(v, angles(m, c, pick), x); $('#big').scrollTop = 0; v.play().catch(() => { });
  };
  pick(first); $('#big').replaceChildren(left, side); $('#big').showModal(); play(false);
}
$('#big').onclose = () => { if ($('#big').open) return; $('#big').replaceChildren(); play(true); };
$('#big').onclick = e => { if (e.target === $('#big')) $('#big').close(); };
function clipCard(c) {
  const d = el('article', 'clip'), b = el('button', 'thumb'), v = el('video'); b.setAttribute('aria-label', 'play ' + c.title);
  v.dataset.src = vid(c.file) + '#t=0.1'; v.muted = v.playsInline = true; v.preload = 'metadata'; v.tabIndex = -1; near.observe(v); b.append(v); b.onclick = () => big(c);
  const left = el('div'); left.append(b, angles(c, null, a => big(c, a))); d.append(left, notes(c)); return d;
}
const opened = new Set();
const filmed = () => { const have = new Set(data.footage); return (data.clips ?? []).filter(c => have.has(c.file)).map(c => ({ ...c, made: data.made?.[c.file] })); };      // only what the camera crew put on the list
function story() {             // one card per moment: the wide, with its other angles under it. the groups come in the camera crew's order, an unfinished time lapse last
  const all = filmed().map(c => ({ ...c, alts: [] })), full = c => c.short && c.file.replace('_short', '_tries'), main = c => lapse(c) || c.posed || (!c.wide && c.angle === 'wide' && !(c.slow > 1));
  const wides = all.filter(main), by = new Map(wides.map(c => [c.file, c])), groups = new Map(), lost = [], last = 'not finished yet';
  const real = c => typeof c.secs === 'number' ? c.secs / (c.slow || 1) : c.secs, same = (a, b) => a === b || Math.abs(a - b) < .15;
  for (const c of all) if (!main(c)) { const w = by.get(c.wide) ?? (c.wide ? null : wides.find(w => w.run && w.run === c.run && !lapse(w) && same(real(w), real(c)))); w ? wides.filter(x => x.file === w.file).forEach(x => x.alts.push(c)) : lost.push(c); }
  for (const c of wides) { if (by.has(full(c))) { by.get(full(c)).alts.push(c); continue; } if (c.posed && c.wide && by.has(c.wide)) { by.get(c.wide).alts.push(c); continue; } const g = lapse(c) ? c.unfinished ? last : c.group ?? 'time lapses' : c.group; groups.set(g, [...(groups.get(g) ?? []), c]); }
  if (groups.has(last)) { const x = groups.get(last); groups.delete(last); groups.set(last, x); }
  if (lost.length) groups.set('no wide yet', lost);
  if (!groups.size) return [keep('none', () => el('p', '', 'the best clips are being picked'))];
  return [...groups].filter(([, cs]) => cs.length).flatMap(([name, cs]) => {
    const spare = cs.some(c => !c.extra) && name !== 'no wide yet' ? cs.filter(c => c.extra) : [], shut = !opened.has(name), out = [keep('h' + name, () => el('h2', '', name))];
    const more = t => keep('m' + name + t, () => { const b = el('button', 'spare', t); b.onclick = () => { opened.add(name); list(); }; return b; });
    if (name === 'no wide yet' && shut) return [...out, more(`show ${cs.length}`)];
    out.push(...cs.filter(c => !shut || !spare.includes(c)).map(c => keep(JSON.stringify(c), () => clipCard(c)))); if (spare.length && shut) out.push(more('more')); return out;
  });
}

// ---- frank's log. the words come from runs/frank_log.json, the lines straight from his progress
let log = null, logClips = {}, logText = '';
async function loadLog() {
  const get = async f => { try { const r = await fetch(`/runs/${f}.json`); return r.ok ? await r.text() : ''; } catch { return ''; } }, [a, b] = await Promise.all([get('frank_log'), get('log_clips')]);
  if (a + b === logText) return; try { log = a ? JSON.parse(a) : log; logClips = b ? JSON.parse(b) : logClips; logText = a + b; } catch { return; } if (data.lessons.length && (tab === 'log' || tab === 'script')) list();
}
const pct = v => v == null ? '' : typeof v === 'number' ? Math.round(v * 100) + '%' : v, hrs = h => (+h).toFixed(1), unfolded = new Set();
const HOUR = 3600 / .04;      // steps in one frank hour
function openClip(file, info) {      // the log can also link to clips that aren't on the videos tab
  const all = filmed(), c = all.find(x => x.file === file) ?? (data.footage.includes(file) && { file, title: info?.what ? 'closest recording' : 'frank', what: info?.what, tries: info?.tries }); if (!c) return null;
  const root = { ...(all.find(x => x.file === c.wide) ?? c) }; root.alts = all.filter(x => x.wide && x.wide === root.file);
  return () => big(root, root.alts.find(x => x.file === file) ?? root);
}
function clipButton(p) {        // the camera crew's clips for this moment, and how far off they are
  const d = el('div', 'watchers'), mine = logClips[p.id], all = mine?.clips?.length ? mine.clips : p.clip ? [{ file: p.clip }] : [], cs = all.filter(c => !all.some(o => o !== c && o.file === c.file));      // the same clip as before and after shows nothing
  for (const c of cs) for (const [f, t] of [[c.file, c.when && c.when !== 'then' ? 'watch ' + c.when : 'watch'], [c.fail?.file ?? c.fail, 'the fail']]) { const go = typeof f === 'string' && openClip(f, f === c.file ? c : { what: 'The fail in that try.', tries: c.tries }); if (!go) continue; const b = el('button', '', t); b.onclick = go; d.append(b); if (f === c.file && c.off) d.append(el('small', '', c.off)); }
  const note = mine?.note || (all.length > cs.length ? 'not filmed' : ''); if (note) d.append(el('small', '', note)); return d;
}
const S = (t, a, x) => { const e = document.createElementNS('http://www.w3.org/2000/svg', t); for (const k in a) e.setAttribute(k, a[k]); if (x != null) e.textContent = x; return e; };
function line(rows, start, points) {       // how often he passes, over frank hours, with numbered marks
  const box = el('div', 'plot'), W = Math.min(900, $('#list').clientWidth), H = 190, L = 42, R = 12, T = points.length ? 34 : 10, B = 24;
  const at = rows.map(q => [(q.steps - start) / HOUR, q.rate, q]), end = Math.max(at.at(-1)[0], ...points.map(p => p.hour), .1), X = h => L + h / end * (W - L - R), Y = v => H - B - v * (H - B - T);
  const g = S('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'how often he passes, by frank hour' });
  for (const v of [0, .5, 1]) g.append(S('line', { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: '#e6dac6' }), S('text', { x: 0, y: Y(v) + 4 }, v * 100 + '%'));
  const step = [.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].find(k => end / k <= (W < 500 ? 4 : 8)) ?? end;
  for (let h = 0; h <= end; h += step) g.append(S('text', { x: X(h), y: H - 6, 'text-anchor': h ? 'middle' : 'start' }, h + (h ? '' : ' hours')));
  g.append(S('path', { d: at.map((a, i) => (i ? 'L' : 'M') + X(a[0]).toFixed(1) + ' ' + Y(a[1]).toFixed(1)).join(''), fill: 'none', stroke: '#d8472b', 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
  if (at.length < 2) g.append(S('circle', { cx: X(at[0][0]), cy: Y(at[0][1]), r: 4, fill: '#d8472b' }));
  const rate = h => { const i = at.findIndex(a => a[0] >= h); if (i < 0) return at.at(-1)[1]; if (!i) return at[0][1]; const [a, b] = [at[i - 1], at[i]]; return a[1] + (b[1] - a[1]) * (h - a[0]) / Math.max(1e-6, b[0] - a[0]); };
  const spots = points.map(p => Math.max(L, X(p.hour))); for (let i = 1; i < spots.length; i++) spots[i] = Math.max(spots[i], spots[i - 1] + 21);
  let lim = W - 10; for (let i = spots.length - 1; i >= 0; i--) { spots[i] = Math.min(spots[i], lim); lim = spots[i] - 21; }       // marks never sit on each other
  points.forEach((p, i) => { const m = S('g', { class: 'mark' }), y = Y(rate(p.hour)); m.append(S('path', { d: `M${spots[i]} 20L${X(p.hour)} ${T - 6}V${y}`, fill: 'none', stroke: '#231c16', 'stroke-width': 1, opacity: .35 }), S('circle', { cx: X(p.hour), cy: y, r: 3 }), S('circle', { cx: spots[i], cy: 11, r: 9 }), S('text', { x: spots[i], y: 15 }, i + 1)); g.append(m); });
  const tip = el('div', 'tip'), hair = S('line', { y1: T, y2: H - B, stroke: '#6e6153', opacity: 0 }); tip.hidden = true; g.append(hair);
  g.onpointermove = e => {
    const b = g.getBoundingClientRect(), h = ((e.clientX - b.left) * W / b.width - L) / (W - L - R) * end, a = at.reduce((m, a) => Math.abs(a[0] - h) < Math.abs(m[0] - h) ? a : m), x = X(a[0]);
    hair.setAttribute('x1', x); hair.setAttribute('x2', x); hair.setAttribute('opacity', .5); tip.hidden = false; tip.textContent = `hour ${hrs(a[0])}, ${pct(a[1])}, ${num(a[2].attempts)} tries`;
    tip.style.left = Math.min(b.width - tip.offsetWidth, Math.max(0, x * b.width / W - tip.offsetWidth / 2)) + 'px'; tip.style.top = T * b.height / H + 'px';
  };
  g.onpointerleave = () => { tip.hidden = true; hair.setAttribute('opacity', 0); };
  box.append(g, tip); return box;
}
function fold(key, title, ...kids) { const d = el('details'); d.open = unfolded.has(key); d.ontoggle = () => unfolded[d.open ? 'add' : 'delete'](key); d.append(el('summary', '', title), ...kids); return d; }
function change(c) {
  const d = el('div', 'change');
  d.append(el('small', '', [c.kind, c.frog, c.at].filter(Boolean).join(', ')), el('b', '', c.title));
  for (const [k, x] of [['wrong', c.wrong], ['how we knew', c.tell], ['what we did', c.did], ['before', c.before], ['after', c.after], ['did it work', c.worked]]) if (x) d.append(el('p', '', `${k}: ${x}`));
  d.append(clipButton(c)); return d;
}
function table(rows) {
  const t = el('table'), tr = (tag, xs) => { const r = el('tr'); r.append(...xs.map(x => el(tag, '', x))); t.append(r); }; tr('th', ['hour', 'passes', 'calm', '']);
  for (const h of rows) tr('td', [h.hours, h.rate, h.calm, h.doing]); return t;
}
const drop = p => { const m = p.text.match(/from (\d+)% to (\d+)%/); return m ? m[1] - m[2] : 0; }, long = p => +(p.text.match(/for (\d+) frank/)?.[1] ?? 0);
function biggest(points, n) {     // the turning points that matter most, in order. the small dips are the first to go
  const w = p => /worse/.test(p.kind) ? drop(p) - 1000 : /stuck/.test(p.kind) ? long(p) : 1000; return [...points].sort((a, b) => w(b) - w(a)).slice(0, n).sort((a, b) => a.hour - b.hour);
}
function logPage() {
  const by = new Map(); for (const q of data.progress) by.set(q.lesson, [...(by.get(q.lesson) ?? []), q]);
  const out = [], n = log?.next, words = [...(log?.lessons ?? [])]; let start = 0, tried = 0;
  if (n?.changes?.length && !words.some(l => l.id === n.id)) words.push(n);
  for (const id of [...new Set([...by.keys(), ...words.map(l => l.id)])].sort((a, b) => a - b)) {
    const rows = by.get(id) ?? [], w = words.find(l => l.id === id) ?? {}, sum = w.totals ?? {}, z = rows.at(-1), k = 'l' + id, from = [start, tried];
    out.push(keep(JSON.stringify([w, rows.length, from, $('#list').clientWidth, [...(w.points ?? []), ...(w.changes ?? [])].map(p => logClips[p.id])]), () => {
    const sec = el('section');
    const every = (w.points ?? []).filter(p => p.hour != null), pts = biggest(every, 12), rest = every.filter(p => !pts.includes(p)), hours = sum.hours ?? (z && (z.steps - from[0]) / HOUR), tries = sum.tries ?? (z && z.attempts - from[1]);
    sec.append(el('h2', '', data.lessons.find(l => l.id === id)?.title ?? 'lesson ' + id), el('div', 'sum', [hours != null && hrs(hours) + ' frank hours', sum.minutes != null && +(+sum.minutes).toFixed(sum.minutes < 10 ? 1 : 0) + ' real minutes', tries != null && num(tries) + ' tries'].filter(Boolean).join(', ')));
    if (z) { sec.append(line(rows, from[0], pts)); }
    if (pts.length) { const ol = el('ol'); const row = (p, i) => { const li = el('li'), d = el('div'); d.append(el('small', '', [p.kind, 'hour ' + hrs(p.hour), p.tries != null && 'try ' + num(p.tries)].filter(Boolean).join(', ')), el('div', '', p.text)); li.append(i < 0 ? el('span') : el('i', '', i + 1), d, clipButton(p)); return li; }; ol.append(...pts.map(row)); sec.append(ol);
      if (rest.length) { const more = el('ol'); more.append(...rest.map(p => row(p, -1))); sec.append(fold(k + 'r', `${rest.length} smaller ones`, more)); } }
    if (w.facts?.length) { const f = el('div', 'facts'); f.append(...w.facts.map(x => el('p', '', x))); f.style.margin = '18px 0'; sec.append(f); }
    if (w.by_hour?.length) sec.append(fold(k + 'h', 'hour by hour', table(w.by_hour)));
    if (w.changes?.length) sec.append(fold(k + 'c', 'what we changed', ...w.changes.map(change)));
    if (w.tech?.length) sec.append(fold(k + 't', 'how it works', ...w.tech.map(x => el('p', '', x))));
    return sec; }));
    if (z) { start = z.steps; tried = z.attempts; }
  }
  if (log?.before_mac?.length) out.unshift(keep(JSON.stringify(log.before_mac), () => { const sec = el('section'); sec.append(el('h2', '', 'test franks, not this one'), el('div', 'sum', 'before this mac'), ...log.before_mac.map(change)); return sec; }));
  return out;
}

// ---- what nyla reads while she records. every word and number comes from frank's log and clips.json
const sections = new Map(), top = el('p', 'sum', "frank time adds up all the copies practicing at once. real time is only the training, not the waiting.");
const whole = x => !/a whole patty|start to finish/.test(x.group ?? '') ? 0 : /old recipe/.test(x.group) ? 1 : 2;      // all his jobs in a row, so it comes after them
const cooking = ['season', 'first', 'putdown', 'stove', 'wait', 'flip', 'season2', 'cheese', 'side', 'buns', 'bun_in', 'bun_out', 'ketchup', 'mustard', 'sauce', 'stack', 'plate'];
function reading(c) {             // the clips of one lesson, oldest try first, then the jobs he passed, then practice copies, the time lapse last
  const once = new Set(); return filmed().filter(x => x.lesson === c && !x.short && !/journey/.test(x.file) && (lapse(x) || (!x.wide && !x.extra && !x.posed)) && !once.has(x.file) && once.add(x.file)).sort((a, b) => lapse(a) - lapse(b) || whole(a) - whole(b) || !!a.copy - !!b.copy || cooking.indexOf(a.job_passed) - cooking.indexOf(b.job_passed) || (a.tries ?? 0) - (b.tries ?? 0));
}
const FACTS = {            // checked in the log and the recordings on dec 29. A's own facts in frank_log win over these
  8: ["For his first 1.1 million patty tries, not one whole patty worked in his quizzes. That was about 49 days of frank time.",
    "It took 3,291,244 tries in all, more than twice as many as the knife. 175 days for him, 19.5 hours for us.",
    "On camera he made 10 clean ones out of 20. The quickest took about 56 seconds."],
  9: ["On camera he toasted both buns cleanly in 6 of 20 tries. The quickest took about 30 seconds.",
    "When he fails, it's most often with a bun on the floor: 41 of 107 fails in one check. His tongue was often still right next to the bun he had just taken out.",
    "One small rule helped: the top half has to wait until his tongue is 10 cm away from the bottom half. Whole tries went from 243 to 311 out of 600."],
  10: ["His very first sauce try worked. The brains that learned to shake salt did it, a bottle works the same way for him.",
    "On camera 8 of 20 were clean. The quickest took about 7 seconds.",
    "He never stands a bottle up again when he's done: 0 of 300 times."],
  12: ["3 clean burgers out of 89 filmed tries. That's about 1 in 30.",
    "The last one was the quickest: 94 seconds, from a cold stove to the top bun.",
    "His first whole burgers ever, without mustard, were 6 out of 440 tries."],
};
function script(l) {              // one lesson. the words are redrawn when they change, the video is left alone
  let k = sections.get(l.id);
  if (!k) {
    k = { el: el('section'), v: el('video'), what: el('p', 'what'), picks: el('ol'), words: el('div', 'words'), at: null }; sections.set(l.id, k);
    k.v.controls = k.v.playsInline = k.v.muted = true; k.v.preload = 'metadata';
    const left = el('div', 'left'), h = el('h2', '', l.title); left.append(k.v, k.what, k.picks); k.el.append(h, left, k.words);
  }
  const cs = reading(l.id), say = c => lapse(c) ? 'time lapse' : c.title;
  const pick = (c, go) => {
    k.at = c.file; k.v.src = vid(c.file) + (go ? '' : '#t=0.1'); if (go) k.v.play().catch(() => { }); show();
  };
  const show = () => {
    const c = cs.find(x => x.file === k.at); k.what.textContent = c ? `${/^try /i.test(c.what) || lapse(c) || c.tries == null ? '' : `Try ${num(c.tries)}. `}${c.what}${c.lesson > 3 && c.before_tongue_fix === true ? ' (old tongue)' : ''}${c.job_passed ? `${/has to pass it again/.test(c.why ?? '') ? ' The rule got harder after this, so he has to pass this job again.' : ''}${/too far back for the new rule/.test(c.why ?? '') ? ' This try would not count anymore.' : ''} Only this job, not the whole lesson.${/probably passed/.test(c.why ?? '') ? ' He probably passed it, it gets checked again.' : ''}${/started out in a practice copy/.test(c.why ?? '') ? ' He started learning it in a practice copy and finished it himself.' : /finished learning in a practice copy/.test(c.why ?? '') ? ' He practiced it himself first, then finished learning it in a practice copy.' : /practice copy/.test(c.why ?? '') ? ' He learned it in a practice copy.' : ''}` : ''}${/A different brain does each job/.test(c.why ?? '') ? ' A different brain does each job, same frog.' : ''}${/mistake in our (physics|kitchen)/.test(c.why ?? '') ? ' It was a mistake in our physics, not a trick of his. It is fixed now.' : ''}` : 'no clip yet'; k.v.hidden = !c;
    k.picks.replaceChildren(...cs.map(x => { const li = el('li'), b = el('button', x === c ? 'on' : '', say(x)); b.onclick = () => pick(x, true); li.append(b); return li; }));
  };
  const ck = JSON.stringify(cs.map(c => [c.file, c.title, c.what, c.made]));
  if (ck !== k.ck) { k.ck = ck; const again = cs.find(c => c.file === k.at); if (again && k.v.paused && !k.v.src.includes(vid(k.at))) pick(again); else if (again) show(); else if (cs.length) pick(cs[0]); else { k.at = null; show(); } }
  const jb = data.job, slow = l.id >= 12 && jb?.lesson === l.id && jb.final && jb.flat >= 2400 ? `${jb.name}: not 5 points better in ${Math.floor(jb.flat / 600) * 10} minutes of training. His best is ${pct(jb.best)}.` : '';      // the burger has no score of its own yet, so the log can't see a bad stretch
  const wk = JSON.stringify([slow, l, l.id === 1 && log.before_mac, data.job?.recipes?.[l.id], l.id === 13 && data.job?.two, l.id === 12 && filmed().length]); if (wk === k.wk) return k.el; k.wk = wk;
  const t = l.totals ?? {}, pts = l.points ?? [], end = pts.find(p => p.kind === 'passed'), W = [], last = l.line?.at(-1)?.[1], part = (title, ...kids) => W.push(el('h3', '', title), ...kids), P = (x, c = '') => el('p', c, x);
  const known = (x, tail) => x == null ? 'not known' : x + tail;
  const h = v => v == null ? 'not known' : v < 72 ? v + ' hours' : `${num(Math.round(v))} hours, about ${num(Math.round(v / 24))} days`, m = v => v == null || v < 120 ? known(v, ' minutes') : `${(v / 60).toFixed(1)} hours`;
  const nums = el('dl'); for (const [a, b] of [['tries', known(t.tries == null ? null : num(t.tries), '')], ['frank time', h(t.hours)], ['real time', m(t.minutes)]]) { const d = el('div'); d.append(el('dt', '', a), el('dd', '', b)); nums.append(d); }
  const eight = data.job?.recipes?.[l.id];
  const first = l.id === 12 && filmed().some(x => /6 of 440 tries/.test(x.group ?? ''));      // the ones from B's practice kitchen, never without the rate
  if (first) W.push(P('His first whole burgers: 6 of 440 tries, 1.4%. They come from a practice copy, with a different brain for every job, and there is no mustard on them yet. They are not counted in his 3 clean ones.'));
  const two = l.id === 13 && eight?.pickle !== false && data.job?.two;      // the ones without the pickle, counted before
  if (two) W.push(P(`First with lettuce and tomato only, no pickle: ${two.clean} clean ones out of ${two.tries} tries on camera, start to finish.`));
  W.push(...(l.early ? [] : l.id >= 12 && [t.tries, t.hours, t.minutes].every(x => x == null) ? [P('He practiced this one only on copies, so there is no count of his practice tries and hours.')] : [nums]), P(eight?.t ? `${eight.pickle === false ? 'Not finished yet, the pickle is still missing. With lettuce and tomato only' : 'He passed'}: ${eight.clean} clean ones out of ${num(eight.tries)} tries on camera, start to finish. He needed 3.${l.id === 8 ? " It's a simpler recipe than before: one shaker, one side, lower heat, and he may try a job again." : l.id === 9 ? ' The buns start next to the stove, already cut side down, not by the plate.' : l.id === 10 ? ' The bun halves already lie next to their bottles, cut side up, and they are not toasted. The bottles end up lying on their side. Most of the tries up here came after he had passed: he repeated the finished sauce for about six hours, because one of the agents was waiting for an answer.' : l.id === 12 ? ' All in one take: toasted bottom bun, ketchup, salted patty, melted cheese, mustard, toasted top bun, on the plate. They took him 117, 108 and 94 seconds. No lettuce, tomato or pickle. A different brain does each job. In the first two the stove is still on at the end.' : l.id === 13 ? ` The slices start already cut on the counter, behind the bottles. He cut them in his own lesson, the knife. One slice of each. A different brain does each job.${eight.pickle === false ? '' : ' The pickle lies next to the tomato. In tries 486 and 1,191 about half of it sticks out from under the top bun, in try 772 it is all the way under.'}` : ''}` : l.passed ? end?.text ?? 'He passed.' : `Not passed yet. ${last == null ? '' : `Last quiz: ${pct(last)}. `}He needs ${l.id >= 8 ? '3 clean ones, start to finish' : pct(l.pass_at)}.${eight ? ` So far ${eight.clean} out of ${eight.tries}${eight.pickle === false ? ', with lettuce and tomato only, no pickle yet' : ''}.` : ''}`));
  const least = pts.filter(p => /worse/.test(p.kind) && !/luck/.test(p.text)).sort((a, b) => drop(b) - drop(a)).slice(0, 1), same = p => { const x = (l.line ?? []).filter(q => q[0] >= p.hour - .1); return l.id >= 9 && x.length > 1 && x.every(q => q[1] === x[0][1] && q[2] === x[0][2]); }, stuck = pts.filter(p => /stuck/.test(p.kind) && !same(p)).sort((a, b) => long(b) - long(a)).slice(0, 2);      // the worst drop and the two longest stuck stretches. `same`: the whole lesson wasn't tested again while he practiced one job, the old score was only copied
  const rough = [...least, ...stuck].sort((a, b) => a.hour - b.hour).map(p => P(`Frank hour ${p.hour}: ${p.text.replace(/^Slid/, 'his score slid').replace(/^No better/, 'he got no better')}`));
  const why = l.id < 12 ? [] : (l.changes ?? []).filter(c => c.short?.wrong && c.wrong).map(c => P(c.wrong));      // the burgers have no curve, so A's own words
  if (!l.early && (rough.length || slow || why.length || l.id < 12)) part('what went wrong', ...(rough.length ? rough : slow ? [P(slow)] : why.length ? why : [P('No bad stretch in the log.')]));
  const idea = c => /^(no\b|not (by itself|clear)|a (little|bit)\b|only a small)/.test(c.worked ?? '') || c.kind === 'finding out why';      // tried and not kept, or only counting
  const every = [...(l.id === 1 ? (log.before_mac ?? []).map(c => ({ ...c, frog: 'an earlier test frank, not this one' })) : []), ...(l.changes ?? [])], tell = c => {
    const d = el('div', 'fix'), s = c.short ?? c, rest = []; d.append(el('b', '', c.title), el('small', '', c.frog ?? ''));      // `short` is A's plain version. without it, long parts fold away under more
    for (const [a, b] of [['wrong', s.wrong], ['fix', s.did], ['before', s.before], ['after', s.after], ['did it work', s.worked]]) {
      const all = String(b ?? '').split(/(?<=[.!?])\s+(?=[A-Z0-9])/).filter(x => !/\w\/\w/.test(x)), cut = all.length > 3 ? 2 : 3, line = xs => { const p = P(xs.join(' ')); p.prepend(el('i', '', a)); return p; };
      if (!b || !all.length || /^(not (known|measured|a change)|see the table)/.test(b)) continue;
      d.append(line(all.slice(0, cut))); if (all.length > cut) rest.push(line(all.slice(cut)));
    }
    if (rest.length) d.append(fold('s' + c.id, 'more', ...rest)); return d;
  };
  const fixes = every.filter(c => !idea(c)).map(tell), extra = every.filter(idea).map(tell); if (extra.length) fixes.push(fold('ideas' + l.id, `${extra.length} more, counting or things that didn't help much`, ...extra));
  if (!l.early) part('what we changed', ...(!fixes.length && l.no_changes ? [P('Nothing. He got it by practicing.')] : fixes));      // blank until A says
  if (!l.early) part('3 facts', ...(l.facts?.length ? l.facts : FACTS[l.id] ?? []).slice(0, 3).map(x => P(x, 'fact')));
  k.words.replaceChildren(...W); return k.el;
}
function scriptPage() {           // a lesson with clips that isn't in the log yet gets a section too, with what's known so far
  const early = (data.lessons ?? []).filter(l => log?.lessons && !log.lessons.some(x => x.id === l.id) && reading(l.id).length).map(l => ({ id: l.id, title: l.title, early: true }));
  return log?.lessons ? [top, ...[...log.lessons, ...early].sort((a, b) => a.id - b.id).map(script)] : [top];
}
function list() {
  const L = $('#list'), st = data.status; let all = []; L.className = { videos: 'vids', log: 'log', script: 'script' }[tab] ?? '';
  if (tab === 'fails') all = data.runs.filter(failOf).sort((a, b) => b.silly - a.silly);
  if (tab === 'best') all = [...data.runs].sort((a, b) => b.lesson - a.lesson || b.total - a.total);
  if (tab === 'school') {
    L.replaceChildren(Object.assign(el('div'), { id: 'chart' }), ...data.lessons.map(l => { const done = st?.passed.includes(l.id); return el('div', 'lesson' + (done ? ' done' : st?.lesson === l.id ? ' now' : ''), l.title); }));
    chart(data.progress); const more = stepChart(st); if (more) L.append(more);
  } else if (tab === 'videos') lay(L, story());
  else if (tab === 'log') lay(L, logPage());
  else if (tab === 'script') lay(L, scriptPage());
  else lay(L, all.slice(0, shown).map(m => keep(m.id + m.attempt, () => card(m))));
  $('#more').hidden = all.length <= shown; mark();
}
function chart(p) {
  const C = $('#chart'); if (p.length < 2) return;
  const W = Math.max(320, C.clientWidth), mx = p.at(-1).steps, X = v => 44 + v / mx * (W - 56), Y = v => 160 - v * 145; let d = '', L = 0, marks = '', free = 0;
  for (const q of p) {
    if (q.lesson !== L) { L = q.lesson; const x = X(q.steps); marks += `<line x1="${x}" x2="${x}" y1="12" y2="160" stroke="#dccfba"/>`; if (x >= free) { marks += `<text x="${x + 5}" y="180">${L}</text>`; free = x + 24; } d += 'M'; } else d += 'L';
    d += X(q.steps).toFixed(1) + ' ' + Y(q.rate).toFixed(1);
  }
  C.innerHTML = `<svg viewBox="0 0 ${W} 190" role="img" aria-label="how often he passes">${[0, .5, 1].map(v => `<line x1="44" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e6dac6"/><text x="0" y="${Y(v) + 4}">${v * 100}%</text>`).join('')}${marks}<path d="${d}" fill="none" stroke="#d8472b" stroke-width="2.5" stroke-linejoin="round"/></svg>`;
}

function stepChart(st) {          // his score on each smaller step, one stretch per step, with the 80% he needs
  const all = (data.step_line ?? []).filter(q => q.lesson === st?.lesson), quiz = all.filter(q => q.what === 'step quiz' && q.rate != null), info = data.step_info?.[st?.lesson]?.[st?.step]; if (!st?.step && !quiz.length) return null;
  const box = el('div', 'steps'); box.append(el('h3', '', 'smaller steps')); if (info) box.append(el('p', '', `now: ${st.step_name ?? info.name}. ${info.does}`)); if (!quiz.length) return box;
  const W = Math.max(320, $('#list').clientWidth), a = quiz[0].steps, z = Math.max(quiz.at(-1).steps, a + 1), X = v => 52 + (v - a) / (z - a) * (W - 72), Y = v => 160 - v * 130, g = S('svg', { viewBox: `0 0 ${W} 170`, role: 'img', 'aria-label': 'his score on each step' });
  for (const v of [0, .5, 1]) g.append(S('line', { x1: 44, x2: W, y1: Y(v), y2: Y(v), stroke: '#e6dac6' }), S('text', { x: 0, y: Y(v) + 4 }, v * 100 + '%'));
  g.append(S('line', { x1: 44, x2: W, y1: Y(.8), y2: Y(.8), stroke: '#6e6153', 'stroke-dasharray': '3 5', opacity: .6 }), S('text', { x: 0, y: Y(.8) + 4 }, '80%'));
  const runs = []; for (const q of quiz) { if (runs.at(-1)?.[0].step !== q.step) runs.push([]); runs.at(-1).push(q); }
  const short = q => (q.name ?? 'step ' + q.step).replace(/^\w+ step /, '').split(',')[0];
  let free = W + 14; for (const r of [...runs].reverse()) {      // newest first, so where he is now always has its name
    const x = X(r[0].steps), name = short(r[0]), i = runs.indexOf(r); if (r !== runs[0]) g.append(S('line', { x1: x, x2: x, y1: 18, y2: 160, stroke: '#dccfba' }));
    const at = Math.min(x, W - name.length * 7.4); if (!(i && short(runs[i - 1][0]) === name) && at + name.length * 7.4 + 10 <= free) { g.append(S('text', { x: at, y: 12 }, name)); free = at; }
    g.append(S('path', { d: r.map((q, i) => (i ? 'L' : 'M') + X(q.steps).toFixed(1) + ' ' + Y(q.rate).toFixed(1)).join(''), fill: 'none', stroke: '#d8472b', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
    for (const q of r) { const c = S('circle', { cx: X(q.steps), cy: Y(q.rate), r: quiz.length > 80 ? 2 : 4, fill: '#d8472b' }); c.append(S('title', {}, `${q.name}, ${pct(q.rate)}, ${num(q.attempts)} tries`)); g.append(c); }
  }
  box.append(g); return box;
}

// ---- keep up with him
async function poll() {
  try { const r = await fetch('/api/state?v=' + (data.v ?? '')); if (!r.ok) throw 0; const d = await r.json(); if (d.runs) d.runs = d.runs.filter(m => !m.id.includes('timelapse')); data = { ...data, ...d }; } catch { $('#now').textContent = "can't reach frank"; return; }
  const st = data.status, on = st && (data.now ?? Date.now() / 1000) - Math.max(st.updated, data.live ?? 0) < 120, ready = data.lessons.find(l => l.id === st?.lesson)?.ready;
  const e = (data.step_line ?? []).at(-1), done = e?.what === 'passed the step' && e.lesson === st?.lesson && e.step === st?.step;
  const score = r => r == null ? 'no quiz yet' : Math.round(r * 100) + '%';
  $('#now').textContent = !st ? 'warming up' : on && ready ? st.step_name ? `${st.step_name}: ${score(st.step_rate)}${done ? ', passed' : ''}` : `${st.title}, ${score(st.rate || (data.progress.some(q => q.lesson === st.lesson) ? 0 : null))}` : ready ? 'resting' : `next up: ${st.title}`;
  $('#whole').textContent = on && ready && st.step_name ? `${st.lesson === 7 ? 'whole real cut' : 'whole lesson'}: ${score(st.rate)}` : '';      // a step is not the lesson, so both are always there
  const j = data.job, a = j?.ago, was = !a ? '' : a.job ? `, an hour ago ${pct(a.rate)} on ${a.job}` : `, ${pct(a.rate)} an hour ago${a.same ? '' : ' on another step'}`;
  const burger = j?.burger, full = j?.full, all = j?.lesson === 13;      // the 3 burgers stay, the goal below it is the burger with lettuce, tomato and pickle on it
  const two = j?.two ? `with lettuce and tomato only, no pickle: ${j.two.clean} clean out of ${j.two.tries} tries on camera\n` : '';
  const goal = full?.t ? `with everything, lettuce, tomato and pickle: ${full.clean} clean out of ${num(full.tries)} tries on camera. he's done` : `next: 3 clean ones with everything on them, lettuce, tomato and pickle too. ${all && !j.over ? `${j.name}: ${j.done ? 'passed, ' : ''}${j.now == null ? 'no quiz yet' : pct(j.now) + ' now'}${j.done ? '' : was}. ` : ''}${full ? `${full.clean} clean out of ${full.tries} on camera` : 'none on camera yet'}`;
  $('#job').textContent = !j ? '' : burger?.t ? `done: ${burger.clean} clean whole burgers out of ${burger.tries} tries on camera\n${two}${goal}` : `${j.final ? 'the whole burger. ' : ''}${j.name}: ${j.done ? 'passed, ' : ''}${j.now == null ? 'no quiz yet' : pct(j.now) + ' now'}${j.done ? j.next ? `, ${data.need?.key === 'ask' ? "keeps practicing until you answer A's question" : `keeps practicing until ${j.next} is ready`}` : '' : was}. ${j.whole && j.part ? `whole patty: ${j.whole.t ? 'passed, ' : ''}${j.whole.clean} clean out of ${j.whole.tries}. ` : ''}${j.left ? `${j.left} job${j.left === 1 ? '' : 's'} left till the burger` : j.final ? '' : 'all jobs done, now the whole burger'}${burger ? `${j.final ? '' : '. whole burger: '}${burger.clean} clean out of ${burger.tries} on camera, he needs 3` : j.left ? ', then 3 clean ones on camera' : j.final ? 'he needs 3 clean ones on camera' : ', 3 clean ones on camera'}`;
  $('#now').hidden = $('#whole').hidden = !!j && (!!burger?.t || !!on && !!ready);      // one line is enough while he's training
  $('#need').hidden = !data.need; if (data.need) $('#need span').textContent = data.need.text;
  $('footer').hidden = data.telegram === undefined; $('#test').hidden = !data.telegram;
  $('#tg').textContent = data.telegram ? 'telegram' : 'telegram is off. add the 2 keys to .env';
  const k = [data.v ?? data.runs.length, st?.lesson, st?.step].join();
  if (k !== key) { key = k; timeline(); list(); }
  if (tab === 'log' || tab === 'script') loadLog();
  newest();
}
(function tick(n) {
  const dt = Math.min(.1, (n - last) / 1000); last = n;
  if (playing && s.run) { t += dt * speed; dirty = true; if (t >= s.dur) { t = s.dur; hold += dt; if (next) { const r = next; next = null; put(r); } else if (hold > 1) { t = 0; hold = 0; } } }
  if (free) steer(dt);
  if (back) dirty = true;
  if (s.run && dirty && seen) { dirty = false; s.seek(t); s.draw(); const c = $('#clip'); c.value = t / s.dur; c.style.setProperty('--at', 100 * t / s.dur + '%'); }
  requestAnimationFrame(tick);
})(last);
poll(); setInterval(poll, 4000);
