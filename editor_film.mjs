// films the pieces for the new cut (editor.py makes the list). no number and no red target ring in the picture, editor.py puts its own number on
//   node editor_film.mjs list.json [lanes] [samples]     list = [{out, id, shot, cam, from, to, at, w, h, frames: [[second in the run, zoom], ...]}]
import fs from 'node:fs'; import os from 'os'; import { spawn } from 'node:child_process'; import { chromium } from 'playwright-core';
try { os.setPriority(10); } catch {}
const [, , listF, lanes = 4, samples = 16] = process.argv, jobs = JSON.parse(fs.readFileSync(listF, 'utf8')); let next = 0, bad = 0;
const open = async () => { const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--ignore-gpu-blocklist', '--force-color-profile=srgb'] }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto(`http://localhost:4600/film.html?n=${samples}`); await p.waitForFunction('window.ready', null, { timeout: 90000 }); await p.addStyleTag({ content: '.tries{display:none}' }); return { b, p }; };
async function one(p, j) {
  const { w = 1920, h = 1080 } = j; await p.setViewportSize({ width: w, height: h });
  await p.evaluate(async j => { const c = { from: j.from, to: j.to, at: j.at ?? (j.from + j.to) / 2, cam: j.cam }; for (const k in c) if (c[k] == null) delete c[k]; await window.film.load(j.id, j.shot, 1, c); if (j.use) window.film.use(j.use); window.film.stage.marker.visible = false; }, j);
  const tmp = j.out.replace(/\.mp4$/, '.part.mp4'), ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', 30, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '15', '-pix_fmt', 'yuv420p', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {}); let was, pic;
  for (const [t, z] of j.frames) { const k = t + '_' + z; if (k !== was) { await p.evaluate(([t, z]) => { const s = window.film.stage; s.marker.visible = false; s.zoom = z; window.film.seek(t); }, [t, z]); pic = await p.screenshot({ type: 'jpeg', quality: 94 }); was = k; } if (!ff.stdin.write(pic)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await done; fs.renameSync(tmp, j.out);
}
await Promise.all([...Array(Math.min(+lanes, jobs.length))].map(async () => { let c = await open();
  while (next < jobs.length) { const j = jobs[next++]; try { await one(c.p, j); } catch (e) { console.log('problem', j.id, j.out, e.message.split('\n')[0]); bad++; await c.b.close().catch(() => {}); c = await open(); } }
  await c.b.close(); }));
console.log(jobs.length - bad, 'filmed', bad, 'problems'); process.exit(bad ? 1 : 0);
