// The camera crew's camera. Re-films any saved run from any angle.
//   node film.mjs --id L01_0000000000_first_ever --shot face         one clip
//   node film.mjs --id ... --shot low --from 2 --to 5 --slow 4 --zoom 1.5
//   node film.mjs --watch                                            films new runs forever, by itself
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const ROOT = path.dirname(fileURLToPath(import.meta.url)), RUNS = path.join(ROOT, 'runs'), OUT = path.join(ROOT, 'footage');
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : process.argv[i + 1]?.startsWith('--') || process.argv[i + 1] === undefined ? true : process.argv[i + 1]; };
const URL_ = arg('url', 'http://localhost:4600'), W = +arg('width', 1920), H = Math.round(W * 9 / 16), FPS = +arg('fps', 30);
const { chromium } = await import(process.env.PLAYWRIGHT || 'playwright-core').then(m => m.default ?? m);

async function camera() {
  const flags = process.platform === 'darwin' ? ['--use-angle=metal', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
  const o = { args: flags }; let b; try { b = await chromium.launch({ ...o, channel: 'chrome' }); } catch { b = await chromium.launch(o); }
  const p = await b.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await p.goto(URL_ + '/film.html'); await p.waitForFunction('window.ready', null, { timeout: 90000 }); return { b, p };
}
// slow = 4 means 4x slow motion.
export async function film(p, { id, shot = 'follow', from = 0, to, slow = 1, zoom = 1, name }) {
  const dur = await p.evaluate(([i, s, z]) => window.film.load(i, s, z), [id, shot, zoom]);
  from = Math.max(0, from); to = Math.min(dur, to ?? dur); const n = Math.max(1, Math.round((to - from) * slow * FPS));
  const dir = path.join(OUT, id.slice(0, 3)); fs.mkdirSync(dir, { recursive: true });
  const out = path.join(dir, name ?? `${id}_${shot}${slow > 1 ? '_slow' : ''}.mp4`), tmp = out.replace('.mp4', '.part.mp4');
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', FPS, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {});
  for (let i = 0; i < n; i++) { await p.evaluate(t => window.film.seek(t), from + i / FPS / slow); const j = await p.screenshot({ type: 'jpeg', quality: 93 }); if (!ff.stdin.write(j)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await done; fs.renameSync(tmp, out); console.log('filmed', path.relative(ROOT, out)); return out;
}
const read = f => { try { return fs.readFileSync(path.join(RUNS, f), 'utf8').trim().split('\n').filter(Boolean).flatMap(l => { try { return [JSON.parse(l)]; } catch { return []; } }); } catch { return []; } };

// what to film for each run. every fail gets a close up and a slow mo replay.
export function plan(m) {
  const jobs = [{ id: m.id, shot: 'follow' }];
  const fail = m.events.find(e => ['flipped', 'out', 'stuck'].includes(e.type));
  if (fail) {
    const from = fail.t - 1.2, to = fail.t + 1.3;
    jobs.push({ id: m.id, shot: 'low', from, to, slow: 4, name: `${m.id}_FAIL_slow.mp4` });
    jobs.push({ id: m.id, shot: 'face', from: fail.t - .8, to: fail.t + 2.2, name: `${m.id}_FAIL_face.mp4` });
  }
  if (['first_ever', 'day_one', 'passed'].includes(m.tag)) jobs.push({ id: m.id, shot: 'wide' }, { id: m.id, shot: 'face' });
  return jobs;
}
if (arg('watch', false)) {
  const doneF = path.join(RUNS, 'filmed.json'); let done; try { done = new Set(JSON.parse(fs.readFileSync(doneF, 'utf8'))); } catch { done = new Set(); }
  console.log('camera crew is rolling'); let cam = null, idle = 0;
  for (;;) {
    const q = read('film_queue.jsonl').map((j, i) => [`q${i}_${j.id}`, [{ id: j.id, shot: j.shot, slow: j.slow ? 4 : 1 }]]);
    const todo = [...q, ...read('index.jsonl').map(m => [m.id, plan(m)])].find(([k]) => !done.has(k));
    if (!todo) { if (cam && ++idle > 12) { await cam.b.close(); cam = null; } await new Promise(r => setTimeout(r, 5000)); continue; }
    idle = 0;
    try { cam ??= await camera(); for (const j of todo[1]) await film(cam.p, j); }
    catch (e) { console.error('camera problem:', e.message.split('\n')[0]); await cam?.b.close().catch(() => {}); cam = null; const k = 'x' + todo[0]; if (!done.has(k)) { done.add(k); await new Promise(r => setTimeout(r, 5000)); continue; } }
    done.add(todo[0]); fs.writeFileSync(doneF, JSON.stringify([...done]));
  }
} else if (arg('id', false)) {
  const { b, p } = await camera(), num = n => arg(n, undefined) === undefined ? undefined : +arg(n);
  await film(p, { id: arg('id'), shot: arg('shot', 'follow'), from: num('from'), to: num('to'), slow: +arg('slow', 1), zoom: +arg('zoom', 1) }); await b.close();
} else console.log('try: node film.mjs --watch');
