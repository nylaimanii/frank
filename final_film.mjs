// films the few new pieces of final_v1 (final_cut.py makes the list): face zooms rendered sharp from the 3D, time lapse tries with him back in the picture, and the very last shot
//   node final_film.mjs list.json [lanes]
// {out, id, shot, cam, from, to, at, ring, still, posed, frames: [seconds], zoom: [0..1 per frame], fill}      zoom 0 = the picture as it was, 1 = his face fills `fill` of the height
import fs from 'node:fs'; import os from 'os'; import { spawn } from 'node:child_process'; import { chromium } from 'playwright-core';
try { os.setPriority(10); } catch {}
const [, , listF, lanes = 5] = process.argv, jobs = JSON.parse(fs.readFileSync(listF, 'utf8')); let next = 0, bad = 0;
const open = async () => { const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--ignore-gpu-blocklist', '--force-color-profile=srgb'] }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto('http://localhost:4600/film.html?n=16'); await p.waitForFunction('window.ready', null, { timeout: 90000 }); await p.addStyleTag({ content: '.tries{display:none}' }); return { b, p }; };
const load = (p, j) => p.evaluate(async j => { const s = window.film.stage; delete s.cam.setViewOffset; s.cam.clearViewOffset(); s.size(innerWidth, innerHeight);
  if (j.still) { const { poseRun } = await import('./camera.js'); s.load(poseRun(await (await fetch('/runs/' + j.id + '.json')).json()), { from: 0, to: 6, at: 2, cam: j.cam }); s.shot = 'fixed'; }
  else if (j.posed) { const r = await (await fetch('/runs/' + j.id + '.json')).json(), L = Math.min(r.pos.length - 1, Math.round(j.posed * r.fps)), n = Math.round(26 * r.fps), all = v => Array(n).fill(v), hold = o => { for (const k in o) { const v = o[k]; if (Array.isArray(v) && v.length >= r.pos.length - 1) o[k] = all(v[Math.min(L, v.length - 1)]); else if (v && typeof v === 'object' && !Array.isArray(v)) hold(v); else if (Array.isArray(v) && v.length && typeof v[0] === 'object' && !Array.isArray(v[0])) v.forEach(hold); } };
    hold(r); r.feel = all('calm'); r.calm = all(100); r.posed = true; r.meta = { ...r.meta, events: [], posed: true }; delete r.tongue; s.load(r, { from: 0, to: 25, at: 2, cam: j.cam }); s.shot = 'fixed'; }
  else { const c = { from: j.from, to: j.to, at: j.at ?? (j.from + j.to) / 2, cam: j.cam }; for (const k in c) if (c[k] == null) delete c[k]; await window.film.load(j.id, j.shot, 1, c); }
  s.marker.visible = !!j.ring; s.zoom = 1; }, j);
// where his face is in the picture and how tall it is, for every frame. nothing is drawn
const faces = (p, j) => p.evaluate(j => { const s = window.film.stage, T = s.cam.position.constructor, o = []; for (const t of j.frames) { s.seek(t); s.cam.updateMatrixWorld(); const g = s.frank.parts[s.run.bodies[0]]; g.updateWorldMatrix(true, false);
  const c = new T(.12, 0, .075).applyMatrix4(g.matrixWorld), d = c.distanceTo(s.cam.position), q = c.clone().project(s.cam); o.push([q.x, q.y, .21 / (2 * d * Math.tan(s.cam.fov * Math.PI / 360))]); } return o; }, j);
async function one(p, j) {
  const tmp = j.out.replace(/\.mp4$/, '.part.mp4'), ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', 30, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '15', '-pix_fmt', 'yuv420p', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const end = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {}); await load(p, j);
  let F = null; if (j.zoom?.some(z => z)) { const a = await faces(p, j), G = [...Array(25)].map((_, i) => Math.exp(-((i - 12) ** 2) / 50)); F = a.map((_, i) => [0, 1, 2].map(k => { let s = 0, w = 0; G.forEach((g, q) => { const v = a[Math.max(0, Math.min(a.length - 1, i + q - 12))][k]; s += g * v; w += g; }); return s / w; })); }
  let was, pic; for (let i = 0; i < j.frames.length; i++) { const z = j.zoom?.[i] ?? 0, key = j.frames[i] + '_' + (z ? i + '_' + z : 0);
    if (key !== was) { let v = null; if (z) { const [x, y, h] = F[i], k = Math.exp(Math.log(Math.max(1.15, Math.min(4, (j.fill ?? .6) / h))) * z), m = k > 1 ? Math.min(1, (1 - 1 / k) / (1 - 1 / Math.max(1.15, Math.min(4, (j.fill ?? .6) / h)))) : 0; v = [960 + x * 960 * m, 540 - y * 540 * m, 1920 / k, 1080 / k]; }
      await p.evaluate(([t, v, slow]) => { const s = window.film.stage, c = s.cam; delete c.setViewOffset; c.clearViewOffset(); s.zoom = slow ?? 1; s.seek(t); if (v) { const set = Object.getPrototypeOf(c).setViewOffset; c.setViewOffset = (w, h, x, y) => set.call(c, w, h, v[0] - v[2] / 2 + x * v[2] / w, v[1] - v[3] / 2 + y * v[3] / h, v[2], v[3]); } s.draw(); }, [j.frames[i], v, j.slow?.[i]]); pic = await p.screenshot({ type: 'jpeg', quality: 95 }); was = key; }
    if (!ff.stdin.write(pic)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await end; fs.renameSync(tmp, j.out);
}
await Promise.all([...Array(Math.min(+lanes, jobs.length))].map(async () => { let c = await open();
  while (next < jobs.length) { const j = jobs[next++]; for (let go = 0; go < 2; go++) try { await one(c.p, j); break; } catch (e) { console.log('problem', j.id, j.out, e.message.split('\n')[0]); bad += go; await c.b.close().catch(() => {}); c = await open(); } }
  await c.b.close(); }));
console.log(jobs.length - bad, 'filmed', bad, 'problems'); process.exit(bad ? 1 : 0);
