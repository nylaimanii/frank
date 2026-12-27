// The camera crew's camera. Re-films any saved run from any angle.
//   node film.mjs --id L01_0000000000_first_ever --shot face         one clip
//   node film.mjs --id ... --shot low --from 2 --to 5 --slow 4 --zoom 1.5
//   node film.mjs --id ... --shot lock --at 2.4 --from 1 --to 4        --at is the moment it goes wrong. tall video: --width 1080 --height 1920
//   node film.mjs --jobs jobs.json                                   many clips, one after another. montage.py uses this
//   node film.mjs --check                                            does any camera move lose him, hit something or jerk?
//   node film.mjs --watch                                            films new runs forever, by itself
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { Cameras, SHOTS, MOVES } from './web/camera.js';
import os from 'os';
try { os.setPriority(10); } catch {}                       // chrome and ffmpeg inherit this, so filming never slows his training down
const ROOT = path.dirname(fileURLToPath(import.meta.url)), RUNS = path.join(ROOT, 'runs'), OUT = path.join(ROOT, 'footage');
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : process.argv[i + 1]?.startsWith('--') || process.argv[i + 1] === undefined ? true : process.argv[i + 1]; };
const URL_ = arg('url', 'http://localhost:4600'), W = +arg('width', 1920), H = +arg('height', Math.round(W * 9 / 16)), FPS = +arg('fps', 30);
let chromium;

export async function camera() {
  chromium ??= (await import(process.env.PLAYWRIGHT || 'playwright-core').then(m => m.default ?? m)).chromium;
  const flags = process.platform === 'darwin' ? ['--use-angle=metal', '--ignore-gpu-blocklist', '--force-color-profile=srgb'] : ['--force-color-profile=srgb', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
  const o = { args: flags }; let b; try { b = await chromium.launch({ ...o, channel: 'chrome' }); } catch { b = await chromium.launch(o); }
  const p = await b.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await p.goto(URL_ + '/film.html' + (arg('samples') ? '?n=' + arg('samples') : '')); await p.waitForFunction('window.ready', null, { timeout: 90000 }); return { b, p };
}
// slow = 4 means 4x slow motion.
export async function film(p, { id, shot = 'wide', from = 0, to, at, slow = 1, zoom = 1, cam, name, out: file, width = W, height = H }) {
  const v = p.viewportSize(); if (v.width !== width || v.height !== height) await p.setViewportSize({ width, height });
  const cut = at == null && to == null ? undefined : { from: Math.max(0, from), to, at, cam }; if (cut) for (const k in cut) if (cut[k] == null) delete cut[k];
  const dur = await p.evaluate(([i, s, z, k]) => window.film.load(i, s, z, k), [id, shot, zoom, cut]), c = await p.evaluate(s => window.film.check(s), shot);
  if (MOVES.includes(shot) && !['spot', 'board', 'pan', 'tip', 'near', 'nearlow', 'nearface'].includes(shot) && (c.lost > .1 || c.hidden > .2)) { console.log(`${shot} would lose him in ${id}, using lock`); await p.evaluate(() => window.film.use('lock')); }
  from = Math.max(0, from); to = Math.min(dur, to ?? dur); const n = Math.max(1, Math.round((to - from) * slow * FPS));
  const dir = file ? path.dirname(file) : path.join(OUT, id.slice(0, 3)); fs.mkdirSync(dir, { recursive: true });
  const out = file ?? path.join(dir, name ?? `${id}_${shot}${slow > 1 ? '_slow' : ''}.mp4`), tmp = out.replace(/\.mp4$/, '.part.mp4');
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', FPS, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {});
  for (let i = 0; i < n; i++) { await p.evaluate(t => window.film.seek(t), from + i / FPS / slow); const j = await p.screenshot({ type: 'jpeg', quality: 93 }); if (!ff.stdin.write(j)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await done; fs.renameSync(tmp, out); console.log('filmed', path.basename(out)); return out;
}
// a time lapse: one frame after another, each from its own try. job = {ids: [run ids], frames: [[which id, second in it], ...], out}
export async function flick(p, { ids, frames, out, cam, size = [1920, 1080] }) {
  const v = p.viewportSize(); if (v.width !== size[0] || v.height !== size[1]) await p.setViewportSize({ width: size[0], height: size[1] });
  fs.mkdirSync(path.dirname(out), { recursive: true }); const tmp = out.replace(/\.mp4$/, '.part.mp4');
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', 30, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((ok, no) => { ff.on('close', c => c ? no(new Error('ffmpeg failed')) : ok()); ff.on('error', no); }); ff.stdin.on('error', () => {}); let cur = -1;
  for (const [k, t] of frames) { if (k !== cur) { await p.evaluate(([i, c]) => window.film.load(i, c ? 'fixed' : 'wide', 1, c ? { from: 0, cam: c } : undefined), [ids[k], cam]); cur = k; } await p.evaluate(t => window.film.seek(t), t); if (!ff.stdin.write(await p.screenshot({ type: 'jpeg', quality: 93 }))) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await done; fs.renameSync(tmp, out); console.log('filmed', path.basename(out));
}
const read = f => { try { return fs.readFileSync(path.join(RUNS, f), 'utf8').trim().split('\n').filter(Boolean).flatMap(l => { try { return [JSON.parse(l)]; } catch { return []; } }); } catch { return []; } };

const PY = fs.existsSync(path.join(ROOT, '.venv/bin/python')) ? path.join(ROOT, '.venv/bin/python') : 'python3';
const mine = ['film.mjs'].map(f => path.join(ROOT, f)), age = () => mine.map(f => { try { return fs.statSync(f).mtimeMs; } catch { return 0; } }).join();
// new recording: catalog.py decides what's worth filming, films it and writes footage/clips.json. new pass: montage.py redoes the edit.
if (arg('watch', false)) {
  const doneF = path.join(RUNS, 'filmed.json'); let done; try { done = new Set(JSON.parse(fs.readFileSync(doneF, 'utf8'))); } catch { done = new Set(); }
  const mark = ks => { for (const k of ks) done.add(k); fs.writeFileSync(doneF, JSON.stringify([...done])); }, sleep = s => new Promise(r => setTimeout(r, s * 1000)), born = age();
  const run = (f, ...more) => new Promise(ok => { const log = fs.openSync(path.join(RUNS, 'camera.log'), 'a'); spawn(PY, ['-u', f, ...more], { cwd: ROOT, stdio: ['ignore', log, log] }).on('close', c => { fs.closeSync(log); console.log(c ? `${f} failed, see runs/camera.log` : `${f} done`); ok(!c); }).on('error', () => ok(false)); });
  console.log('camera crew is rolling'); let edit = !fs.existsSync(path.join(ROOT, 'video', 'rough_cut.mp4')), tries = 0, points = 0; const stamp = f => { try { return fs.statSync(f).mtimeMs; } catch { return 0; } };
  for (;;) {
    if (age() !== born) { console.log('new camera, restarting'); process.exit(0); }   // start.sh brings it right back
    const asked = read('film_queue.jsonl').map((j, i) => [`q${i}_${j.id}`, j]).filter(([k]) => !done.has(k)), fresh = read('index.jsonl').map(m => m.id).filter(k => !done.has(k)); const pts = stamp(path.join(ROOT, 'video/turning_points.json')) + stamp(path.join(RUNS, 'tries/second/turning_points.json'));
    if (asked.length) { let cam; for (const [k, j] of asked) { try { cam ??= await camera(); await film(cam.p, { id: j.id, shot: j.shot, slow: j.slow ? 4 : 1 }); } catch (e) { console.error('camera problem:', e.message.split('\n')[0]); await cam?.b.close().catch(() => {}); cam = null; } mark([k]); } await cam?.b.close().catch(() => {}); }
    if (fresh.length || asked.length || pts !== points) {
      points = pts;
      if (await run('catalog.py') || ++tries > 3) { tries = 0; mark(fresh); if (fresh.some(k => /^L\d+_\d+_passed$/.test(k))) edit = true; } else { await sleep(20); continue; }
    } else if (edit) { edit = !(await run('montage.py', '--tell')) && ++tries < 3; if (!edit) tries = 0; }
    await sleep(5);
  }
} else if (arg('check', false)) {
  let bad = 0; for (const f of fs.readdirSync(RUNS).filter(f => /^L\d.*\.json$/.test(f)).sort()) { const run = JSON.parse(fs.readFileSync(path.join(RUNS, f), 'utf8'));
    for (const s of [...SHOTS, ...MOVES]) for (const aspect of [16 / 9, 9 / 16]) { const c = new Cameras(run, { aspect, cut: s === 'spot' ? { from: 0, to: 2 } : undefined }).check(s); if (c.solid || c.jerk > 14 || (SHOTS.includes(s) && (c.lost || c.hidden > .02))) { bad++; console.log(f, aspect > 1 ? 'wide' : 'tall', JSON.stringify(c)); } } }
  console.log(bad ? bad + ' problems' : 'every move is clean'); process.exit(bad ? 1 : 0);
} else if (arg('jobs', false)) {
  const jobs = JSON.parse(fs.readFileSync(arg('jobs'), 'utf8')); let cam = await camera(), failed = 0;
  for (const j of jobs) for (let go = 0; go < 2; go++) { try { await (j.frames ? flick : film)(cam.p, j); break; } catch (e) { console.error('camera problem:', j.id, j.shot, e.message.split('\n')[0]); await cam.b.close().catch(() => {}); cam = await camera(); failed += go; } }
  await cam.b.close(); process.exit(failed ? 1 : 0);
} else if (arg('id', false)) {
  const { b, p } = await camera(), num = n => arg(n, undefined) === undefined ? undefined : +arg(n);
  await film(p, { id: arg('id'), shot: arg('shot', 'wide'), from: num('from'), to: num('to'), at: num('at'), slow: +arg('slow', 1), zoom: +arg('zoom', 1) }); await b.close();
} else console.log('try: node film.mjs --watch');
