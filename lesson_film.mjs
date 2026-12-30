// films the pieces for the lesson video (lesson_cut.py makes the list). no words, no number: that comes on top later
//   node lesson_film.mjs list.json [lanes] [samples]
// a clip:       {out, id, shot, cam, from, to, at, ring, tongue, frames: [[second, zoom], ...]}
// a time lapse: {out, ids: [run ids], cam, ring, picks: [[which id, second in it], ...]}
import fs from 'node:fs'; import os from 'os'; import { spawn } from 'node:child_process'; import { chromium } from 'playwright-core';
try { os.setPriority(10); } catch {}
const [, , listF, lanes = 5, samples = 16] = process.argv, jobs = JSON.parse(fs.readFileSync(listF, 'utf8')); let next = 0, bad = 0, done = 0;
const open = async () => { const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--ignore-gpu-blocklist', '--force-color-profile=srgb'] }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto(`http://localhost:4600/film.html?n=${samples}`); await p.waitForFunction('window.ready', null, { timeout: 90000 }); await p.addStyleTag({ content: '.tries{display:none}' }); return { b, p }; };
// the intro: he sits still and sticks his tongue out. posed like the other intro shots
const pose = (p, j) => p.evaluate(async j => { const { poseRun } = await import('./camera.js'), r = poseRun(await (await fetch('/runs/' + j.id + '.json')).json()), n = r.pos.length, P = r.pos[0][0], [w, x, y, z] = r.quat[0][0];
  const turn = v => { const c = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], q = [x, y, z], t = c(q, v).map((e, i) => e + w * v[i]), u = c(q, t); return v.map((e, i) => P[i] + e + 2 * u[i]); };
  const out = [...Array(n)].map((_, i) => { const s = i / r.fps, k = Math.max(0, Math.min(1, (s - .8) / .5)) * (1 - Math.max(0, Math.min(1, (s - 3.6) / .35))); return .13 * k * k * (3 - 2 * k); });
  if (!j.still) r.tongue = { out, tip: out.map(o => turn([.205 + o * .97, 0, .035 - o * .25])), stuck: out.map(() => 0) }; const s = window.film.stage; s.size(innerWidth, innerHeight); s.load(r, { from: 0, to: 6, at: 2, cam: j.cam }); s.shot = 'fixed'; s.zoom = 1; }, j);
async function one(p, j) {
  const tmp = j.out.replace(/\.mp4$/, '.part.mp4'), ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', 30, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '15', '-pix_fmt', 'yuv420p', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const end = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {}); let was, pic, cur = -1;
  const load = (id, shot, c) => p.evaluate(async ([id, shot, c, ring]) => { for (const k in c) if (c[k] == null) delete c[k]; await window.film.load(id, shot, 1, c); window.film.stage.marker.visible = !!ring; }, [id, shot, c, j.ring]);
  if (j.tongue || j.still) await pose(p, j); else if (!j.picks) await load(j.id, j.shot, { from: j.from, to: j.to, at: j.at ?? (j.from + j.to) / 2, cam: j.cam });
  for (const f of j.picks ?? j.frames) { const k = f.join('_');
    if (k !== was) { if (j.picks && f[0] !== cur) { await load(j.ids[f[0]], 'fixed', { from: 0, cam: j.cam }); cur = f[0]; }
      await p.evaluate(([t, z, ring]) => { const s = window.film.stage; s.marker.visible = !!ring; s.zoom = z; window.film.seek(t); }, j.picks ? [f[1], 1, j.ring] : [...f, j.ring]); pic = await p.screenshot({ type: 'jpeg', quality: 94 }); was = k; }
    if (!ff.stdin.write(pic)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await end; fs.renameSync(tmp, j.out);
}
await Promise.all([...Array(Math.min(+lanes, jobs.length))].map(async () => { let c = await open();
  while (next < jobs.length) { const j = jobs[next++]; for (let go = 0; go < 2; go++) try { await one(c.p, j); if (++done % 10 === 0) console.log(done, 'of', jobs.length); break; } catch (e) { console.log('problem', j.id ?? 'time lapse', j.out, e.message.split('\n')[0]); bad += go; await c.b.close().catch(() => {}); c = await open(); } }
  await c.b.close(); }));
console.log(jobs.length - bad, 'filmed', bad, 'problems'); process.exit(bad ? 1 : 0);
