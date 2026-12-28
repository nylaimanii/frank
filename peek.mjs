// Quick look at moments before filming them for real: a strip of small pictures for each one.
//   node peek.mjs jobs.json out/     jobs = [{id, shot, from, to, at}, ...]. writes out/000.jpg, 001.jpg ... and out/picks.json
import fs from 'node:fs'; import os from 'os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';
import { chromium } from 'playwright-core';
try { os.setPriority(10); } catch {}
const [, , jobsF, out, cols = 6, rows = 2, width = 320, tall = 9 / 16] = process.argv, jobs = JSON.parse(fs.readFileSync(jobsF, 'utf8')), N = cols * rows, W = +width, H = Math.round(W * tall), info = [];
fs.mkdirSync(out, { recursive: true });
const lane = async (k, n) => {
  const b = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--ignore-gpu-blocklist', '--force-color-profile=srgb'] }), p = await b.newPage({ viewport: { width: W, height: H } });
  await p.goto('http://localhost:4600/film.html?n=1'); await p.waitForFunction('window.ready', null, { timeout: 90000 });
  for (let j = k; j < jobs.length; j += n) { const J = jobs[j], name = String(j).padStart(3, '0');
    try { await p.evaluate(([i, s, c, z]) => window.film.load(i, s, z, c), [J.id, J.shot ?? 'near', { from: J.from, to: J.to, at: J.at ?? (J.from + J.to) / 2, cam: J.cam }, J.zoom ?? 1]);
      const d = path.join(out, '.' + name); fs.mkdirSync(d, { recursive: true });
      for (let i = 0; i < N; i++) { await p.evaluate(t => window.film.seek(t), J.from + (J.to - J.from) * i / (N - 1)); await p.screenshot({ type: 'jpeg', quality: 85, path: path.join(d, String(i).padStart(2, '0') + '.jpg') }); }
      info[j] = await p.evaluate(() => window.film.pick()); spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', path.join(d, '%02d.jpg'), '-vf', `tile=${cols}x${rows}`, '-frames:v', '1', path.join(out, name + '.jpg')]); } catch (e) { console.log('problem', J.id, e.message.split('\n')[0]); } }
  await b.close(); };
await Promise.all([lane(0, 2), lane(1, 2)]); fs.writeFileSync(path.join(out, 'picks.json'), JSON.stringify(info)); console.log(jobs.length, 'done');
