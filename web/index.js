import { Stage, SHOTS } from './stage.js';
const $ = s => document.querySelector(s), el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const box = $('.stage'), s = new Stage($('.stage canvas'));
const fit = () => s.size(box.clientWidth, box.clientHeight); new ResizeObserver(fit).observe(box); fit();
let t = 0, speed = 1, playing = true, cur = null, auto = true, sort = 'new', data = { runs: [] }, last = performance.now(), hold = 0, vidKey = '', runKey = '';

async function openRun(id) { try { const r = await (await fetch(`/runs/${id}.json`)).json(); cur = id; s.load(r); $('.tries').textContent = Math.max(1, r.meta.attempt).toLocaleString('en-US'); t = 0; hold = 0; list(true); } catch (e) { console.error(e); } }
for (const n of SHOTS) { const b = el('button', n === s.shot ? 'on' : '', n); b.onclick = () => { s.shot = n; for (const x of $('#shots').children) x.classList.toggle('on', x === b); }; $('#shots').append(b); }
$('#play').onclick = () => { playing = !playing; $('#play').textContent = playing ? 'pause' : 'play'; };
$('#slow').onclick = () => { speed = speed === 1 ? .25 : 1; $('#slow').classList.toggle('on', speed !== 1); };
$('#latest').onclick = () => { auto = !auto; $('#latest').classList.toggle('on', auto); poll(); };
$('#scrub').oninput = e => { t = e.target.value * s.dur; if (playing) $('#play').click(); };
$('#film').onclick = async () => {
  const b = $('#film'); b.disabled = true; let ok = false;
  try { ok = (await fetch('/api/film', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: cur, shot: s.shot, slow: speed !== 1 }) })).ok; } catch {}
  b.textContent = ok ? 'on the list' : "didn't work"; setTimeout(() => { b.textContent = 'film this angle'; b.disabled = false; }, 1500);
};
const sorts = document.querySelectorAll('[data-sort]');
sorts.forEach(b => b.onclick = () => { sort = b.dataset.sort; sorts.forEach(x => x.classList.toggle('on', x === b)); list(true); });

function list(force) {
  const key = data.runs.length + sort + cur; if (key === runKey && !force) return; runKey = key;
  const k = { new: r => r.made, silly: r => r.silly, best: r => r.lesson * 1000 + r.total }[sort];
  $('#runs').replaceChildren(...[...data.runs].sort((a, b) => k(b) - k(a)).slice(0, 24).map(r => {
    const b = el('button', r.id === cur ? 'on' : ''); b.append(el('b', '', r.total), el('span', '', r.title), el('small', '', (r.attempt ? r.attempt.toLocaleString() + ' tries' : 'first try ever') + (r.silly >= 40 ? ', funny one' : '')));
    b.onclick = () => { auto = false; $('#latest').classList.remove('on'); openRun(r.id); scrollTo({ top: 0, behavior: 'smooth' }); }; return b;
  }));
}
function chart(p) {
  if (p.length < 2) { $('#chart').textContent = 'shows up after a minute of training'; return; }
  const W = Math.max(320, $('#chart').clientWidth), mx = p[p.length - 1].steps, X = v => 44 + v / mx * (W - 56), Y = v => 160 - v * 145; let d = '', L = 0, marks = '';
  for (const q of p) { if (q.lesson !== L) { L = q.lesson; marks += `<line x1="${X(q.steps)}" x2="${X(q.steps)}" y1="12" y2="160" stroke="#dccfba"/><text x="${X(q.steps) + 5}" y="180">lesson ${L}</text>`; d += 'M'; } else d += 'L'; d += X(q.steps).toFixed(1) + ' ' + Y(q.rate).toFixed(1); }
  $('#chart').innerHTML = `<svg viewBox="0 0 ${W} 190" role="img" aria-label="pass rate over time">${[0, .5, 1].map(v => `<line x1="44" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e6dac6"/><text x="0" y="${Y(v) + 4}">${v * 100}%</text>`).join('')}${marks}<path d="${d}" fill="none" stroke="#d8472b" stroke-width="3" stroke-linejoin="round"/></svg>`;
}
async function poll() {
  try { data = await (await fetch('/api/state')).json(); } catch { $('#now').textContent = "can't reach the page server, is it still running?"; return; }
  const st = data.status, live = st && Date.now() / 1000 - st.updated < 120;
  $('#now').textContent = !st ? 'waiting for his first lesson' : live ? `practicing: ${st.title}, ${st.attempts.toLocaleString()} tries, passing ${Math.round((st.rate || 0) * 100)}%` : `taking a break. ${st.attempts.toLocaleString()} tries so far`;
  const a = data.alerts[data.alerts.length - 1]; $('#need').textContent = a && a.needs_you ? 'needs you: ' + a.text : '';
  $('#school').replaceChildren(...data.lessons.map(l => { const done = st && st.passed.includes(l.id), li = el('li', done ? 'done' : st && st.lesson === l.id ? 'now' : '', l.title); li.append(el('small', '', done ? 'passed' : l.ready ? 'ready' : 'not built yet')); return li; }));
  chart(data.progress); list();
  if (auto && data.runs.length) { const n = data.runs[data.runs.length - 1].id; if (n !== cur) openRun(n); }
  const key = data.footage.join(); if (key !== vidKey || !vidKey) {
    vidKey = key; $('#vids').replaceChildren(...data.footage.slice(-18).reverse().map(f => { const d = el('div'), v = el('video'); v.src = '/footage/' + f; v.controls = true; v.preload = 'metadata'; d.append(v, el('small', '', f)); return d; }));
    if (!data.footage.length) $('#vids').textContent = 'the camera crew puts videos here';
  }
}
(function tick(n) {
  const dt = Math.min(.1, (n - last) / 1000); last = n;
  if (playing && s.run) { t += dt * speed; if (t >= s.dur) { t = s.dur; hold += dt; if (hold > 1) { t = 0; hold = 0; } } }
  if (s.run) { s.seek(t); s.draw(); $('#scrub').value = t / s.dur; }
  requestAnimationFrame(tick);
})(last);
poll(); setInterval(poll, 4000);
