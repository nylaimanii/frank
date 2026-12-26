// The camera crew's camera. Re-films any saved run from any angle.
//   node film.mjs --id L01_0000000000_first_ever --shot face         one clip
//   node film.mjs --id ... --shot low --from 2 --to 5 --slow 4 --zoom 1.5
//   node film.mjs --id ... --shot lock --at 2.4 --from 1 --to 4        --at is the moment it goes wrong. tall video: --width 1080 --height 1920
//   node film.mjs --jobs jobs.json                                   many clips, one after another. montage.py uses this
//   node film.mjs --check                                            does any camera move lose him, hit something or jerk?
//   node film.mjs --watch                                            films new runs forever, by itself
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { Cameras, SHOTS, MOVES } from './web/camera.js';
const ROOT = path.dirname(fileURLToPath(import.meta.url)), RUNS = path.join(ROOT, 'runs'), OUT = path.join(ROOT, 'footage');
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : process.argv[i + 1]?.startsWith('--') || process.argv[i + 1] === undefined ? true : process.argv[i + 1]; };
const URL_ = arg('url', 'http://localhost:4600'), W = +arg('width', 1920), H = +arg('height', Math.round(W * 9 / 16)), FPS = +arg('fps', 30);
let chromium;

async function camera() {
  chromium ??= (await import(process.env.PLAYWRIGHT || 'playwright-core').then(m => m.default ?? m)).chromium;
  const flags = process.platform === 'darwin' ? ['--use-angle=metal', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
  const o = { args: flags }; let b; try { b = await chromium.launch({ ...o, channel: 'chrome' }); } catch { b = await chromium.launch(o); }
  const p = await b.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await p.goto(URL_ + '/film.html'); await p.waitForFunction('window.ready', null, { timeout: 90000 }); return { b, p };
}
// slow = 4 means 4x slow motion.
export async function film(p, { id, shot = 'follow', from = 0, to, at, slow = 1, zoom = 1, name, out: file, width = W, height = H }) {
  const v = p.viewportSize(); if (v.width !== width || v.height !== height) await p.setViewportSize({ width, height });
  const cut = at == null && to == null ? undefined : { from: Math.max(0, from), to, at }; if (cut) for (const k in cut) if (cut[k] == null) delete cut[k];
  const dur = await p.evaluate(([i, s, z, k]) => window.film.load(i, s, z, k), [id, shot, zoom, cut]), c = await p.evaluate(s => window.film.check(s), shot);
  if (MOVES.includes(shot) && shot !== 'spot' && (c.lost > .1 || c.hidden > .2)) { console.log(`${shot} would lose him in ${id}, using lock`); await p.evaluate(() => window.film.use('lock')); }
  from = Math.max(0, from); to = Math.min(dur, to ?? dur); const n = Math.max(1, Math.round((to - from) * slow * FPS));
  const dir = file ? path.dirname(file) : path.join(OUT, id.slice(0, 3)); fs.mkdirSync(dir, { recursive: true });
  const out = file ?? path.join(dir, name ?? `${id}_${shot}${slow > 1 ? '_slow' : ''}.mp4`), tmp = out.replace(/\.mp4$/, '.part.mp4');
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', FPS, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {});
  for (let i = 0; i < n; i++) { await p.evaluate(t => window.film.seek(t), from + i / FPS / slow); const j = await p.screenshot({ type: 'jpeg', quality: 93 }); if (!ff.stdin.write(j)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await done; fs.renameSync(tmp, out); console.log('filmed', path.relative(ROOT, out)); return out;
}
const read = f => { try { return fs.readFileSync(path.join(RUNS, f), 'utf8').trim().split('\n').filter(Boolean).flatMap(l => { try { return [JSON.parse(l)]; } catch { return []; } }); } catch { return []; } };

// what to film for each run. fails.py finds the moments: each gets a locked shot in real time, a face, and the best one a slow mo replay.
const PY = fs.existsSync(path.join(ROOT, '.venv/bin/python')) ? path.join(ROOT, '.venv/bin/python') : 'python3';
function moments(id) { const r = spawnSync(PY, ['fails.py', '--id', id], { cwd: ROOT, encoding: 'utf8' }); try { return JSON.parse(r.stdout); } catch { console.error('fail finder:', (r.stderr || '').trim().split('\n').pop()); return null; } }
export function fails(m) {
  const jobs = [], id = m.id; let found = moments(id);
  if (!found) { const e = m.events.find(e => ['flipped', 'out', 'stuck'].includes(e.type)); found = e ? [{ kind: 'fail', t: e.t, from: Math.max(0, e.t - 2), to: e.t + 2 }] : []; }
  found.slice(0, 3).forEach((f, i) => {
    const tag = `${id}_${f.kind}_${Math.round(f.t * 10)}`, c = { id, at: f.t, from: f.from, to: f.to };
    jobs.push({ ...c, shot: ['fall', 'slide'].includes(f.kind) || /goes off/.test(f.facts) ? 'follow' : 'lock', name: `${tag}_real.mp4` }, { ...c, shot: 'face', name: `${tag}_face.mp4` });
    if (!i) jobs.push({ ...c, shot: 'low', from: Math.max(0, f.t - .6), to: Math.min(f.to, f.t + .8), slow: 4, name: `${tag}_slow.mp4` });
  });
  return jobs;
}
export function plan(m) {
  const id = m.id, jobs = [{ id, shot: 'follow' }];
  if (['first_ever', 'day_one', 'passed'].includes(m.tag)) jobs.push({ id, shot: 'wide' }, { id, shot: 'face' });
  return jobs;
}
const mine = ['film.mjs', 'web/camera.js'].map(f => path.join(ROOT, f)), age = () => mine.map(f => { try { return fs.statSync(f).mtimeMs; } catch { return 0; } }).join();
if (arg('watch', false)) {
  const doneF = path.join(RUNS, 'filmed.json'); let done; try { done = new Set(JSON.parse(fs.readFileSync(doneF, 'utf8'))); } catch { done = new Set(); }
  console.log('camera crew is rolling'); let cam = null, idle = 0, cutting = null; const born = age();
  // a new recording of a passed lesson means the edit is out of date
  const montage = () => { if (cutting) { cutting = 'again'; return; } cutting = 'on'; const log = fs.openSync(path.join(RUNS, 'montage.log'), 'a'); spawn(PY, ['-u', 'montage.py'], { cwd: ROOT, stdio: ['ignore', log, log] }).on('close', c => { fs.closeSync(log); console.log(c ? 'montage failed, see runs/montage.log' : 'montage rebuilt'); const more = cutting === 'again'; cutting = null; if (more) montage(); }); };
  for (;;) {
    if (age() !== born && !cutting) { console.log('new camera moves, restarting'); await cam?.b.close().catch(() => {}); process.exit(0); }   // start.sh brings it right back
    const q = read('film_queue.jsonl').map((j, i) => [`q${i}_${j.id}`, () => [{ id: j.id, shot: j.shot, slow: j.slow ? 4 : 1 }]]), runs = read('index.jsonl');
    const todo = [...q, ...runs.map(m => ['fails_' + m.id, () => fails(m)]), ...runs.map(m => [m.id, () => plan(m)])].find(([k]) => !done.has(k));   // fails always go first
    if (!todo) { if (cam && ++idle > 12) { await cam.b.close(); cam = null; } await new Promise(r => setTimeout(r, 5000)); continue; }
    idle = 0;
    try { cam ??= await camera(); for (const j of todo[1]()) await film(cam.p, j); }
    catch (e) { console.error('camera problem:', e.message.split('\n')[0]); await cam?.b.close().catch(() => {}); cam = null; const k = 'x' + todo[0]; if (!done.has(k)) { done.add(k); await new Promise(r => setTimeout(r, 5000)); continue; } }
    done.add(todo[0]); fs.writeFileSync(doneF, JSON.stringify([...done]));
    if (/^L\d+_\d+_passed$/.test(todo[0])) montage();
  }
} else if (arg('check', false)) {
  let bad = 0; for (const f of fs.readdirSync(RUNS).filter(f => /^L\d.*\.json$/.test(f)).sort()) { const run = JSON.parse(fs.readFileSync(path.join(RUNS, f), 'utf8'));
    for (const s of [...SHOTS, ...MOVES]) for (const aspect of [16 / 9, 9 / 16]) { const c = new Cameras(run, { aspect, cut: s === 'spot' ? { from: 0, to: 2 } : undefined }).check(s); if (c.solid || c.jerk > 14 || (SHOTS.includes(s) && (c.lost || c.hidden > .02))) { bad++; console.log(f, aspect > 1 ? 'wide' : 'tall', JSON.stringify(c)); } } }
  console.log(bad ? bad + ' problems' : 'every move is clean'); process.exit(bad ? 1 : 0);
} else if (arg('jobs', false)) {
  const jobs = JSON.parse(fs.readFileSync(arg('jobs'), 'utf8')); let cam = await camera(), failed = 0;
  for (const j of jobs) for (let go = 0; go < 2; go++) { try { await film(cam.p, j); break; } catch (e) { console.error('camera problem:', j.id, j.shot, e.message.split('\n')[0]); await cam.b.close().catch(() => {}); cam = await camera(); failed += go; } }
  await cam.b.close(); process.exit(failed ? 1 : 0);
} else if (arg('id', false)) {
  const { b, p } = await camera(), num = n => arg(n, undefined) === undefined ? undefined : +arg(n);
  await film(p, { id: arg('id'), shot: arg('shot', 'follow'), from: num('from'), to: num('to'), at: num('at'), slow: +arg('slow', 1), zoom: +arg('zoom', 1) }); await b.close();
} else console.log('try: node film.mjs --watch');
