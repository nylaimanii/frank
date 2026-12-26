import { Stage, SHOTS } from './stage.js';
const $ = s => document.querySelector(s), el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const num = n => Math.max(1, n).toLocaleString('en-US'), phone = matchMedia('(max-width:640px)').matches;
const box = $('.stage'), s = new Stage($('.stage canvas'), phone ? { shadows: 1024 } : {});
let data = { runs: [], lessons: [], footage: [], progress: [] }, t = 0, speed = 1, playing = true, hold = 0, last = performance.now(), dirty = true, seen = true;
let cur = null, live = true, liveAt = 0, next = null, want = 0, tab = 'fails', shown = 24, key = '';
s.shot = 'wide'; const frame = () => box.classList.toggle('wide', s.shot === 'wide'); frame();
const fit = () => { s.size(box.clientWidth, box.clientHeight); dirty = true; }; new ResizeObserver(fit).observe(box); fit();
new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; }).observe(box);      // don't draw what nobody sees, he needs the computer to train

// ---- what's playing
const kept = new Map();       // clips already loaded, so dragging through time is instant
async function get(id) {
  if (!kept.has(id)) {
    const p = fetch(`/runs/${id}.json`).then(r => { if (!r.ok) throw Error(id); return r.json(); }); p.catch(() => kept.delete(id)); kept.set(id, p);
    if (kept.size > (phone ? 16 : 40)) kept.delete(kept.keys().next().value);
  }
  return kept.get(id);
}
function put(run, at = 0) { s.load(run); cur = run.meta; $('.tries').textContent = num(cur.attempt); t = Math.min(at, s.dur); hold = 0; dirty = true; mark(); }
async function open(id, at) {
  const w = ++want; next = null;
  try { const r = await get(id); if (w === want) put(r, at === 'same' ? t % Math.max(.1, (r.pos.length - 1) / r.fps) : at); } catch (e) { console.warn('no clip', e.message); }
}
async function newest() {      // his movement right now if there is any, otherwise the last recording
  if (!live) return;
  const now = data.now ?? Date.now() / 1000, lastRun = data.runs.at(-1);
  if (data.live && now - data.live < 120) {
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
for (const n of [...SHOTS].sort((a, b) => (b === 'wide') - (a === 'wide'))) { const b = el('button', n === s.shot ? 'on' : '', n); b.onclick = () => { s.shot = n; frame(); dirty = true; for (const x of $('#shots').children) x.classList.toggle('on', x === b); }; $('#shots').append(b); }
$('#play').onclick = () => play(!playing);
$('#slow').onclick = () => { speed = speed === 1 ? .25 : 1; $('#slow').classList.toggle('on', speed !== 1); };
$('#clip').oninput = e => { t = e.target.value * (s.dur || 0); dirty = true; play(false); };
addEventListener('keydown', e => { if (e.key === ' ' && !e.target.closest('button,input,video')) { e.preventDefault(); play(!playing); } });
const post = async (url, body = {}) => { try { const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); return r.ok && (await r.json()).ok; } catch { return false; } };
async function press(b, job, yes, no) { const was = b.textContent; b.disabled = true; b.textContent = await job() ? yes : no; setTimeout(() => { b.textContent = was; b.disabled = false; }, 1800); }
$('#film').onclick = e => { const m = cur; if (m) press(e.target, () => post('/api/film', { id: m.id, live: m.live, shot: s.shot, slow: speed !== 1 }), 'on the list', "didn't work"); };
$('#test').onclick = e => press(e.target, () => post('/api/test'), 'sent', "didn't send");
$('#ok').onclick = async () => { if (await post('/api/ok')) $('#need').hidden = true; };

// ---- the tabs
const WHY = { flipped: 'flipped', out: 'fell out', stuck: 'stuck' };
const failOf = m => m.fail ?? m.events?.find(e => WHY[e.type]);
document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { tab = b.dataset.tab; shown = 24; document.querySelectorAll('[data-tab]').forEach(x => x.classList.toggle('on', x === b)); list(); });
$('#more').onclick = () => { shown += 24; list(); };
const mark = () => { for (const b of $('#list').children) if (b.dataset.id) b.classList.toggle('on', !cur?.live && b.dataset.id === cur?.id); };
function card(m) {
  const f = failOf(m), b = el('button', '', tab === 'fails' ? WHY[f.type] : m.title); b.dataset.id = m.id; b.append(el('small', '', num(m.attempt)));
  b.onclick = () => { goLive(false); const i = stops.findIndex(x => x.made >= m.made); $('#when').value = i < 0 ? stops.length - 1 : i; play(true); open(m.id, tab === 'fails' ? Math.max(0, f.t - 1.5) : 0); box.scrollIntoView({ behavior: 'smooth', block: 'center' }); };
  return b;
}
const near = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { e.target.src = e.target.dataset.src; near.unobserve(e.target); } }, { rootMargin: '200px' });
const vid = f => `/footage/${f.split('/').map(encodeURIComponent).join('/')}`, clock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
const label = c => [c.type?.replace(/[_-]/g, ' '), c.posed && 'posed', c.slow > 1 && 'slow mo', c.speed, c.step && 'step ' + c.step, c.tries != null && (c.tries > 1 ? num(c.tries) + ' tries' : c.type !== 'intro' && 'first try')].filter(Boolean).join(', ');
function notes(c, v) {         // the words beside a video. with v, the moments can be clicked
  const d = el('div', 'notes'); d.append(el('small', 'type ' + (c.type ?? '').replace(/\W/g, ''), label(c)), el('h3', '', c.title));
  for (const [k, x] of [['', c.what], ['why', c.why], ['fact', c.fact], ['why', v && c.angle_why]]) if (x) d.append(el('p', k, x));
  for (const w of [c.watch ?? []].flat()) {
    const at = w.t, x = w.see; if (!x) continue;
    const b = el(v && at != null ? 'button' : 'p', 'watch', (at != null ? clock(at) + ' ' : '') + x); if (v && at != null) b.onclick = () => { v.currentTime = Math.max(0, at - .5); v.play(); }; d.append(b);
  }
  return d;
}
const angle = c => c.slow > 1 ? 'slow mo' : c.angle ?? 'wide';
function angles(m, on, pick) { const d = el('div', 'angles'); if (m.alts.length) for (const c of [m, ...m.alts]) { const b = el('button', c === on ? 'on' : '', angle(c)); b.onclick = () => pick(c); d.append(b); } return d; }
function big(m, first = m) {   // one moment. switching angle stays at the same second
  const v = el('video'), side = el('div'), left = el('div'); let now = null;
  v.controls = v.playsInline = v.autoplay = v.loop = true;
  const pick = c => {
    const at = now ? v.currentTime / (now.slow || 1) * (c.slow || 1) : 0, x = el('button', 'shut', 'close'); now = c;
    v.src = vid(c.file); v.onloadedmetadata = () => { v.currentTime = Math.min(at, v.duration - .05); }; x.onclick = () => $('#big').close();
    const n = notes(c, v); n.append(x); side.replaceChildren(n); left.replaceChildren(v, angles(m, c, pick)); v.play().catch(() => { });
  };
  pick(first); $('#big').replaceChildren(left, side); $('#big').showModal(); play(false);
}
$('#big').onclose = () => { $('#big').replaceChildren(); play(true); };
$('#big').onclick = e => { if (e.target === $('#big')) $('#big').close(); };
function clipCard(c) {
  const d = el('article', 'clip'), b = el('button', 'thumb'), v = el('video'); b.setAttribute('aria-label', 'play ' + c.title);
  v.dataset.src = vid(c.file) + '#t=0.1'; v.muted = v.playsInline = true; v.preload = 'metadata'; v.tabIndex = -1; near.observe(v); b.append(v); b.onclick = () => big(c);
  const left = el('div'); left.append(b, angles(c, null, a => big(c, a))); d.append(left, notes(c)); return d;
}
const opened = new Set();
function filmed() {            // until clips.json exists, just show what's been filmed
  const have = new Set(data.footage), cs = (data.clips ?? []).filter(c => have.has(c.file)); if (cs.length) return cs;
  return data.footage.filter(f => !f.includes('.part')).map(f => {
    const id = f.split('/').pop().replace('.mp4', ''), m = data.runs.find(r => id === r.id || id.startsWith(r.id + '_')), fail = /FAIL/.test(id);
    return { file: f, group: m?.title ?? 'no notes yet', title: m?.title ?? 'frank', tries: m?.attempt, run: m?.id, secs: fail ? 'fail' : 'all', type: fail ? 'fail' : undefined, slow: /slow$/.test(id) ? 4 : 1, angle: id.split('_').pop() };
  });
}
function story() {             // one card per moment: the wide, with its other angles under it. time lapses first, then story order
  const all = filmed().map(c => ({ ...c, alts: [] })), lapse = c => /lapse/.test(c.type ?? ''), main = c => lapse(c) || c.posed || (!c.wide && c.angle === 'wide' && !(c.slow > 1));
  const wides = all.filter(main), by = new Map(wides.map(c => [c.file, c])), groups = new Map([['time lapses', []]]), lost = [];
  const real = c => typeof c.secs === 'number' ? c.secs / (c.slow || 1) : c.secs, same = (a, b) => a === b || Math.abs(a - b) < .15;
  for (const c of all) if (!main(c)) { const w = by.get(c.wide) ?? (c.wide ? null : wides.find(w => w.run && w.run === c.run && !lapse(w) && same(real(w), real(c)))); w ? w.alts.push(c) : lost.push(c); }
  for (const c of wides) { if (c.posed && c.wide && by.has(c.wide)) { by.get(c.wide).alts.push(c); continue; } const g = lapse(c) ? 'time lapses' : c.group; groups.set(g, [...(groups.get(g) ?? []), c]); }
  if (lost.length) groups.set('no wide yet', lost);
  return [...groups].filter(([, cs]) => cs.length).flatMap(([name, cs]) => {
    const spare = cs.some(c => !c.extra) && name !== 'no wide yet' ? cs.filter(c => c.extra) : [], shut = !opened.has(name), out = [el('h2', '', name)];
    const more = t => { const b = el('button', 'spare', t); b.onclick = () => { opened.add(name); list(); }; return b; };
    if (name === 'no wide yet' && shut) return [...out, more(`show ${cs.length}`)];
    out.push(...cs.filter(c => !shut || !spare.includes(c)).map(clipCard)); if (spare.length && shut) out.push(more('more')); return out;
  });
}
function list() {
  const L = $('#list'), st = data.status; let all = []; L.className = tab === 'videos' ? 'vids' : '';
  if (tab === 'fails') all = data.runs.filter(failOf).sort((a, b) => b.silly - a.silly);
  if (tab === 'best') all = [...data.runs].sort((a, b) => b.lesson - a.lesson || b.total - a.total);
  if (tab === 'school') {
    L.replaceChildren(Object.assign(el('div'), { id: 'chart' }), ...data.lessons.map(l => { const done = st?.passed.includes(l.id); return el('div', 'lesson' + (done ? ' done' : st?.lesson === l.id ? ' now' : ''), l.title); }));
    chart(data.progress);
  } else if (tab === 'videos') L.replaceChildren(...story());
  else L.replaceChildren(...all.slice(0, shown).map(card));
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

// ---- keep up with him
async function poll() {
  try { const r = await fetch('/api/state'); if (!r.ok) throw 0; data = await r.json(); data.runs = data.runs.filter(m => !m.id.includes('timelapse')); } catch { $('#now').textContent = "can't reach frank"; return; }
  const st = data.status, on = st && (data.now ?? Date.now() / 1000) - st.updated < 120, ready = data.lessons.find(l => l.id === st?.lesson)?.ready;
  $('#now').textContent = !st ? 'warming up' : on && ready ? `${st.title}, ${Math.round((st.rate || 0) * 100)}%` : ready ? 'resting' : `next up: ${st.title}`;
  $('#need').hidden = !data.need; if (data.need) $('#need span').textContent = data.need.text;
  $('footer').hidden = data.telegram === undefined; $('#test').hidden = !data.telegram;
  $('#tg').textContent = data.telegram ? 'telegram' : 'telegram is off. add the 2 keys to .env';
  const k = [data.runs.length, data.footage.length, data.progress.length, st?.lesson, JSON.stringify(data.clips ?? '')].join();
  if (k !== key) { key = k; timeline(); list(); }
  newest();
}
(function tick(n) {
  const dt = Math.min(.1, (n - last) / 1000); last = n;
  if (playing && s.run) { t += dt * speed; dirty = true; if (t >= s.dur) { t = s.dur; hold += dt; if (next) { const r = next; next = null; put(r); } else if (hold > 1) { t = 0; hold = 0; } } }
  if (s.run && dirty && seen) { dirty = false; s.seek(t); s.draw(); const c = $('#clip'); c.value = t / s.dur; c.style.setProperty('--at', 100 * t / s.dur + '%'); }
  requestAnimationFrame(tick);
})(last);
poll(); setInterval(poll, 4000);
