// films frank in 1080x1920 for tiktok, from the same runs and the same side as the wide video, but the picture follows him so he's big. rendered new, not cropped
//   node tall_film.mjs list.json [lanes] [samples]
// z: per frame, 0 = all of him, 1 = his face, `face` is how much of the width it fills
// {out, w, h, src: {id, shot, cam, from, to, at, ring, still, tongue, posed}, ids, picks: [[which id, second]], frames: [second], k: how much wider than just him, up: where he sits (0 top, 1 bottom), fix: [cx, cy, height] in the wide picture}
import fs from 'node:fs'; import os from 'os'; import { spawn } from 'node:child_process'; import { chromium } from 'playwright-core';
try { os.setPriority(10); } catch {}
const [, , listF, lanes = 5, samples = 16] = process.argv, jobs = JSON.parse(fs.readFileSync(listF, 'utf8')); let next = 0, bad = 0;
const open = async () => { const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--ignore-gpu-blocklist', '--force-color-profile=srgb'] }), p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto(`http://localhost:4600/film.html?n=${samples}`); await p.waitForFunction('window.ready', null, { timeout: 90000 }); await p.addStyleTag({ content: '.tries{display:none}' }); return { b, p }; };
const load = (p, j, id) => p.evaluate(async ([j, id]) => { const s = window.film.stage, c = s.cam; delete c.setViewOffset; c.clearViewOffset(); const get = async i => (await fetch('/runs/' + i + '.json')).json();
  if (j.still || j.tongue) { const { poseRun } = await import('./camera.js'), r = poseRun(await get(id)), P = r.pos[0][0], [w, x, y, z] = r.quat[0][0];
    if (j.tongue) { const X = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], q = [x, y, z], turn = v => { const t = X(q, v).map((e, i) => e + w * v[i]), u = X(q, t); return v.map((e, i) => P[i] + e + 2 * u[i]); };
      const out = r.pos.map((_, i) => { const a = i / r.fps, k = Math.max(0, Math.min(1, (a - .8) / .5)) * (1 - Math.max(0, Math.min(1, (a - 3.6) / .35))); return .13 * k * k * (3 - 2 * k); }); r.tongue = { out, tip: out.map(o => turn([.205 + o * .97, 0, .035 - o * .25])), stuck: out.map(() => 0) }; }
    s.load(r, { from: 0, to: 6, at: 2, cam: j.cam }); s.shot = 'fixed'; }
  else if (j.posed) { const r = await get(id), L = Math.min(r.pos.length - 1, Math.round(j.posed * r.fps)), n = Math.round(26 * r.fps), all = v => Array(n).fill(v), hold = o => { for (const k in o) { const v = o[k]; if (Array.isArray(v) && v.length >= r.pos.length - 1) o[k] = all(v[Math.min(L, v.length - 1)]); else if (v && typeof v === 'object' && !Array.isArray(v)) hold(v); else if (Array.isArray(v) && v.length && typeof v[0] === 'object' && !Array.isArray(v[0])) v.forEach(hold); } };
    hold(r); r.feel = all('calm'); r.calm = all(100); r.posed = true; r.meta = { ...r.meta, events: [], posed: true }; delete r.tongue; s.load(r, { from: 0, to: 25, at: 2, cam: j.cam }); s.shot = 'fixed'; }
  else { const q = { from: j.from, to: j.to, at: j.at ?? (j.to == null ? null : (j.from + j.to) / 2), cam: j.cam }; for (const k in q) if (q[k] == null) delete q[k]; await window.film.load(id, j.shot, 1, q); }
  s.marker.visible = !!j.ring; s.zoom = 1; }, [j, id]);
// where he is in the wide picture (1920x1080), every frame. once he's under the floor the picture stays where it was
const where = (p, ts) => p.evaluate(ts => { const s = window.film.stage, c = s.cam, T = c.position.constructor, o = []; let last = null; for (const t of ts) { c.aspect = 16 / 9; s.seek(t); c.updateMatrixWorld(); let a = [1e9, 1e9, -1e9, -1e9]; const body = s.frank.parts[s.run.bodies[0]].position;
  for (const n of s.run.bodies) { const g = s.frank.parts[n]; g.updateWorldMatrix(true, false); const q = new T(0, 0, 0).applyMatrix4(g.matrixWorld).project(c), x = 960 + q.x * 960, y = 540 - q.y * 540; a = [Math.min(a[0], x), Math.min(a[1], y), Math.max(a[2], x), Math.max(a[3], y)]; }
  const g = s.frank.parts[s.run.bodies[0]], d = g.getWorldPosition(new T()).distanceTo(c.position), m = .12 / (d * Math.tan(c.fov * Math.PI / 360)) * 540; const fc = new T(.12, 0, .075).applyMatrix4(g.matrixWorld).project(c); if (body.z > -.12 || !last) last = [(a[0] + a[2]) / 2, (a[1] + a[3]) / 2, a[2] - a[0] + 1.6 * m, a[3] - a[1] + 1.8 * m, m, 960 + fc.x * 960, 540 - fc.y * 540]; o.push(last); } return o; }, ts);
const smooth = (a, w) => a.map((_, i) => a[0].map((_, k) => { let s = 0, n = 0; for (let q = -2 * w; q <= 2 * w; q++) { const g = Math.exp(-q * q / (w * w)), v = a[Math.max(0, Math.min(a.length - 1, i + q))]; if (v) { s += g * v[k]; n += g; } } return s / n; }));
async function one(p, j) {
  const W = j.w ?? 1080, H = j.h ?? 1920, tmp = j.out.replace(/\.mp4$/, '.part.mp4'); await p.setViewportSize({ width: W, height: H }); await p.evaluate(([w, h]) => window.film.stage.size(w, h), [W, H]);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', 30, '-i', '-', '-vf', 'scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', tmp], { stdio: ['pipe', 'inherit', 'inherit'] }), end = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {});
  const F = j.picks ?? j.frames.map(t => [0, t]), ids = j.ids ?? [j.src.id]; let i = 0;
  while (i < F.length) { let e = i; while (e < F.length && F[e][0] === F[i][0]) e++; const ts = F.slice(i, e).map(f => f[1]); await load(p, j.src, ids[F[i][0]]); let was, pic, B = j.fix ? null : smooth(await where(p, ts), j.picks ? 6 : 10);
    if (B && j.hold) B = B.map(() => B[Math.min(B.length - 1, j.hold)]);
    for (let q = 0; q < ts.length; q++) { let v; const key = ts[q] + (B && !(j.freeze && q > j.freeze) ? '_' + q : '');
      if (key !== was) { if (j.fix) { const h = j.fix[2], w = h * W / H; v = [j.fix[0] - w / 2, j.fix[1] - h * (j.up ?? .4), w, h]; } else { const [x, y, bw, bh, m, fx, fy] = B[q], w = Math.max(bw / .74, bh / .4 * W / H * (1920 / H) * (H < 1500 ? .7 : 1)) * (j.k ?? 1), h = w * H / W; v = [x + (j.dx ?? 0) * w - w / 2, y - h * (j.up ?? .4), w, h];
          const z = j.z?.[i + q] ?? 0; if (z) { const fw = m * 2.25 / (j.face ?? .72), fh = fw * H / W, k = fw / w, ww = w * k ** z, r = k < .97 ? (1 - ww / w) / (1 - k) : z, cx = (v[0] + w / 2) * (1 - r) + fx * r, cy = (v[1] + h / 2) * (1 - r) + (fy + fh * .06) * r; v = [cx - ww / 2, cy - ww * H / W / 2, ww, ww * H / W]; } }      // z: 0 = all of him, 1 = his face
        await p.evaluate(([t, v, W, H]) => { const s = window.film.stage, c = s.cam; delete c.setViewOffset; c.clearViewOffset(); c.aspect = 16 / 9; s.zoom = 1; s.seek(t); const set = Object.getPrototypeOf(c).setViewOffset; c.setViewOffset = (w, h, x, y) => { set.call(c, 1920, 1080, v[0] + x * v[2] / w, v[1] + y * v[3] / h, v[2], v[3]); }; s.draw(); }, [ts[q], v, W, H]); pic = await p.screenshot({ type: 'jpeg', quality: 95 }); was = key; }
      if (!ff.stdin.write(pic)) await new Promise(r => ff.stdin.once('drain', r)); }
    i = e; }
  ff.stdin.end(); await end; fs.renameSync(tmp, j.out);
}
await Promise.all([...Array(Math.min(+lanes, jobs.length))].map(async () => { let c = await open();
  while (next < jobs.length) { const j = jobs[next++]; for (let go = 0; go < 2; go++) try { await one(c.p, j); break; } catch (e) { console.log('problem', j.src.id, j.out, e.message.split('\n')[0]); bad += go; await c.b.close().catch(() => {}); c = await open(); } }
  await c.b.close(); }));
console.log(jobs.length - bad, 'filmed', bad, 'problems'); process.exit(bad ? 1 : 0);
