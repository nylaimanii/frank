"""The lesson video: how frank learned to make a burger, for nyla to talk over. No music, no sound, no words, only numbers.
   python lesson_cut.py plan     picks the tries, checks the order, prints the times
   python lesson_cut.py          films what's missing and writes video/lesson_v1.mp4 and video/lesson_script.md
Every step: his first try, time lapse, a fail, time lapse, a better fail, ..., the first time he gets it, his best one.
Inside a step the try number may only go up, order() stops everything if it doesn't. Pieces are kept in footage/lesson."""
import bisect, functools, hashlib, json, random, subprocess as sp, sys, zlib
from pathlib import Path
import numpy as np
import editor as E, lapse, timelapse
from frank import tape
ROOT = Path(__file__).parent; W = ROOT / "footage/lesson"; W.mkdir(parents=True, exist_ok=True); FPS = 30
E.BEAT, E.W, E.HALO = 1., W, True; E.RIGHT[0] = -1                        # editor.py's number layer, but in seconds. the number always sits in the right corner
START = {1: 0, 2: 50604, 3: 71607, 4: 74044, 5: 99482, 6: 116228, 7: 117970, 8: 1501519, 9: 4798080, 10: 5206598}
LAPS, T, ROWS, STEPS = [], [0], [], []                      # T = where we are, in pictures
sec = lambda f: f / FPS; clock = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"
IDX = [json.loads(l) for l in (ROOT / "runs/index.jsonl").read_text().splitlines()]; ATT = {m["id"]: m["attempt"] for m in IDX}; MADE = {m["id"]: m["made"] for m in IDX}
PTS = sorted((m["made"], m["attempt"]) for m in IDX if m["id"][0] == "L")
@functools.lru_cache(None)
def raw(id): return json.loads((ROOT / f"runs/{id}.json").read_text())
def number(id):
    """the real try number inside its step"""
    if id.startswith("jobs/burger_"): return int(id[12:]) - 1           # the whole burger: every filmed try counted through from 0, 89, then 404 with lettuce and tomato, then 1,191 with the pickle
    if id.startswith("jobs/full_old1_"): return 88 + int(id[15:])
    if id.startswith("jobs/full_"): return 492 + int(id[10:])
    if id.startswith("jobs/"):                                      # a finished job, filmed between two practice tries: how many he had done by then
        t = raw(id)["meta"]["made"]; i = bisect.bisect([p[0] for p in PTS], t); (a, x), (b, y) = PTS[i - 1], PTS[i]; n = round(x + (y - x) * (t - a) / (b - a)); return n - max(v for v in START.values() if v <= n)
    if "/P" in id: L, n = int(id.split("_L")[1][:2]), int(id[-7:]); return n - (first2(L) if "/P2_" in id else START[L])
    return ATT[id] - START[int(id[1:3])]
@functools.lru_cache(None)
def first2(L): return tape.index(L, True)[0]["lesson_start"]

def step(name, title): STEPS.append(dict(name=name, title=title, f0=T[0], n=0))
def note(kind, what, **k): ROWS.append(dict(f=T[0], step=STEPS[-1]["name"], kind=kind, what=what, **k))
def add(n, job, num=None, look=None):
    job["out"] = str(W / (hashlib.md5(json.dumps(job, sort_keys=True).encode()).hexdigest()[:14] + ".mp4")); f = T[0]
    E.SEG.append(dict(b0=sec(f), b1=sec(f + n), side=None, job=job)); T[0] += n
    if num is not None: E.NUM.append((sec(f), sec(f + n), num, None))
def shot(id, t0, t1, cam=None, shot="near", hold=0., z=(1, 1), num=True, ring=None, speed=1., keys=None, at=None, rng=None, tongue=False, still=False):
    """one piece of a real try, normal speed. keys = [(second in the video, second in the try), ...] for speeding up"""
    if num:
        dur = len(raw(id)["pos"]) / raw(id)["fps"] - .02; assert t1 <= dur + .35, (id, t1, dur); t1 = min(t1, dur); keys = keys and [(a, min(b, dur)) for a, b in keys]
    keys = keys or [(0, t0), ((t1 - t0) / speed, t1)]; n = round((keys[-1][0] + hold) * FPS); s = np.arange(n) / FPS; t = np.interp(s, [k[0] for k in keys], [k[1] for k in keys])
    L = int(id[1:3]) if id[0] == "L" else int(id.split("_L")[1][:2]) if "_L" in id else 12; zoom = np.interp(s, [0, n / FPS], z)
    job = dict(id=id, shot=shot, cam=cam, at=at, ring=(L <= 4) if ring is None else ring, frames=[[round(float(a), 4), round(float(b), 4)] for a, b in zip(t, zoom)], **{"from": rng[0] if rng else max(0, t0 - .4), "to": rng[1] if rng else t1 + .4})
    if tongue: job["tongue"] = True
    if still: job["still"] = True
    add(n, job, number(id) if num else None); return id

# ---- the time lapses: many real tries one after the other, each 10 to 20 times as fast
@functools.lru_cache(None)
def rows(L, twin):
    r = lapse.knife_rows() if L == 7 else tape.index(L, twin); full = max((m["try"] for m in r if not m["eased"] and not m.get("level")), default=0)
    return [m for m in r if m["seconds"] >= .8 and (L in (7, 8) or not m["eased"] or m["try"] > full)]
def seen(L, twin, m, secs=None):
    """how much of the try he's in the picture, and how much we see his face. secs = only the last part, the one we show"""
    with open(tape.folder(twin) / f"L{L:02d}.bin", "rb") as f: f.seek(m["at"]); p, q, _ = lapse.one(m, zlib.decompress(f.read(m["size"])))
    d = lapse.look(dict(pos=p, quat=q), lapse.CAMS[L]); a = max(0, len(p) - (round(secs * len(p) / m["seconds"]) if secs else 260)); return d["seen"][a:].mean(), d["face"][a:].mean()
def burger_end(i):
    """where a burger try stops in the time lapse: when he falls, or somewhere in it"""
    m = burgers()[i]; bad = [e["t"] for e in m["events"] if e["type"] in ("flipped", "out")]; return min(m["seconds"] - .1, (bad[0] + 1.2) if bad else random.Random(i).uniform(12, m["seconds"] - 1)), bool(bad)
def burger_seen(R, win, k):
    """a try by chance. if he's out of the picture in that one, another one that ended the same way"""
    first = R.choice(win); best = None
    for x in [first] + [w for w in R.sample(win, min(len(win), 12)) if burger_end(w[1])[1] == burger_end(first[1])[1]][:5]:
        d = json.loads((ROOT / f"runs/{x[1]}.json").read_text()); e = burger_end(x[1])[0]; a, b = int(max(0, e - k / 2) * d["fps"]), int(e * d["fps"]); j = d["bodies"].index("torso") if "torso" in d.get("bodies", []) else 0
        q = lapse.look(dict(pos=np.array([p[j] for p in d["pos"][a:b]]), quat=np.array([p[j] for p in d["quat"][a:b]])), lapse.CAMS[12])["seen"].mean()
        if best is None or q > best[0]: best = (q, x)
        if q > .97: break
    return best[1]
BURGERS = {}
def burgers():
    if not BURGERS:
        for f in ("burger", "full_old1", "full"):
            for i, m in enumerate(json.load(open(ROOT / f"runs/jobs/{f}_tries.json"))["tries"], 1): BURGERS[f"jobs/{f}_{i:02d}"] = m
    return BURGERS
FLAG = {f"jobs/{a}_{k:02d}" for a, s in (("burger", (47, 64, 79, 80)), ("full_old1", (18, 88, 111, 113, 237, 249, 271, 402)), ("full", (5, 140, 170, 180, 189, 400, 410, 570, 614, 974, 1073, 1143))) for k in s}
def fly(L, a, b, secs, twin=False, what=""):
    """from try a to try b of the step. which tries show up is drawn by chance, so fails and wins come as often as they really did"""
    n = round(secs * FPS); R = random.Random(f"{L}{a}{b}"); cam = lapse.CAMS[L]; plan, left = [], n
    while left > 0: k = 13 if L == 12 else 10; k = left if left < k + 6 else k; plan.append(k); left -= k
    ids, picks, nums = [], [], []; f0 = T[0]; edges = np.linspace(0, 1, len(plan) + 1)
    if L == 12: pool = [(number(i), i) for i in burgers() if a < number(i) < b and i not in FLAG and not burgers()[i].get("good")]
    else: pool = [(m["try"] - (first2(L) if twin else START[L]), m) for m in rows(L, twin)]; pool = [x for x in pool if a < x[0] < b]
    pool.sort(key=lambda x: x[0]); assert len(pool) >= len(plan), (L, a, b, len(pool), len(plan)); pos = 0
    for j, k in enumerate(plan):
        win = pool[int(edges[j] * len(pool)):max(int(edges[j + 1] * len(pool)), int(edges[j] * len(pool)) + 1)]
        if L == 12: num, i = burger_seen(R, win, k); end = burger_end(i)[0]; v = 15
        else:
            kind = R.choice(win)[1]["end"]; best = None
            same = [x for x in win if x[1]["end"] == kind]
            for num_, m_ in R.sample(same, min(len(same), 80 if L < 5 else 24)):
                s, fc = seen(L, twin, m_, 20 * k / FPS if L < 5 else None); q = min(s, .97) * (5 if L < 5 else 2) + min(fc, .35)
                if best is None or q > best[0]: best = (q, num_, m_)
                if s > .96 and fc > .3: break
            _, num, m = best; i = f"lapse/P{2 if twin else 1}_L{L:02d}_{m['try']:07d}"; end = m["seconds"] - .03
        want = [4, 7][min(j, 1)] if j < 2 else [6, 3.5][j - len(plan) + 2] if j >= len(plan) - 2 else 15     # it gets fast, and slows down again before a big moment
        v = want if L == 12 else max(min(want, 10), min(want, 20, end / (k / FPS))); start = max(0, end - v * k / FPS)
        ids.append(i); picks += [[j, round(min(end, start + v * x / FPS), 3)] for x in range(k)]; nums.append((pos, pos + k, num)); pos += k
    note("lapse", what or "time lapse", a=nums[0][2], b=nums[-1][2], twin=twin, tries=len(ids)); LAPS.append(ids)
    add(n, dict(ids=ids, cam=cam, ring=L <= 4, picks=picks))
    for x, y, num in nums: E.NUM.append((sec(f0 + x), sec(f0 + y), num, None))

def took(f, a, b, extra=""):
    """how long the step really took us, on top of the number while the win is held. h:mm:ss"""
    s = round(b - a); STEPS[-1].update(n=E.NUM[-1][2], time=s, extra=extra); E.TXT.append(dict(b0=sec(T[0] - round(f * FPS)), b1=sec(T[0]), s=f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}", x=1868, y=935, size=46, a="r", c=E.INK, fade=.01))
def order():
    """the number may only go up inside a step, and starts at 0"""
    for i, s in enumerate(STEPS):
        z = STEPS[i + 1]["f0"] if i + 1 < len(STEPS) else T[0]; N = [q[2] for q in sorted(E.NUM) if s["f0"] <= round(q[0] * FPS) < z]
        for x, y in zip(N, N[1:]): assert y >= x, (s["name"], "goes back from", x, "to", y)
        print(f"{s['name']:9} {clock(sec(s['f0']))} to {clock(sec(z))}  {sec(z - s['f0']):5.1f} s  tries {N[0] if N else '-'} to {N[-1] if N else '-'}, {len(N)} shown, only up" if N else f"{s['name']:9} {clock(sec(s['f0']))} to {clock(sec(z))}")
def main():
    from lesson_steps import build, script
    build(); order(); script(); todo, had = [], set()
    for s in E.SEG:
        j = s["job"]
        if not Path(j["out"]).exists() and j["out"] not in had: had.add(j["out"]); todo.append(j)
    print(len(E.SEG), "pieces,", len(todo), "to film,", clock(sec(T[0])), "long", flush=True)
    if "plan" in sys.argv: return
    ids = sorted({i for j in todo for i in j.get("ids", []) + [j.get("id", "")] if i.startswith("lapse/")}); new = [i for i in ids if not (ROOT / f"runs/{i}.json").exists()]; timelapse.unpack(new); print(len(ids), "practice tries opened", flush=True)
    todo.sort(key=lambda j: -len(j.get("picks", j.get("frames", [])))); (W / "list.json").write_text(json.dumps(todo))
    if todo: sp.run(["node", "lesson_film.mjs", str(W / "list.json"), "6"], check=True, cwd=ROOT)
    (W / "cut.txt").write_text("".join(f"file '{s['job']['out']}'\n" for s in E.SEG)); names = E.layer(sec(T[0])); out = ROOT / "video/lesson_v1.mp4"; tmp = W / "lesson_v1.part.mp4"
    sp.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(W / "cut.txt"), "-f", "concat", "-safe", "0", "-i", str(W / "text.txt"), "-filter_complex", "[1]fps=30,format=rgba[t];[0][t]overlay=0:0:format=auto:eof_action=repeat,format=yuv420p[v]", "-map", "[v]", "-an", "-r", "30", "-frames:v", str(len(names)), "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-movflags", "+faststart", str(tmp)], check=True, cwd=W)
    tmp.replace(out); print("done", out, flush=True)
if __name__ == "__main__": sys.modules["lesson_cut"] = sys.modules["__main__"]; main()
