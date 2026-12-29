"""The time lapses. Hundreds of different tries in order, one locked camera, the real try number in the corner.
Every try picks up about where the last one left off, so he seems to keep moving while the number races. It slows down before a big moment,
plays the moment at normal speed, holds a second and speeds up again. The moments are picked by hand (MOMENTS), the tries in between are not.

  python timelapse.py 1             plan it and print what happens when
  python timelapse.py 1 --draft     a small quick version to look at
  python timelapse.py 1 --film      the real one, 1080p, into footage/timelapse/
  python timelapse.py 1 --firsts    the first saved try where each thing happens
  python timelapse.py 1 --score 8   after watching all of it. under 8 stays off the page

The two franks are never mixed in one video.
"""
import argparse, fcntl, functools, json, subprocess, sys, time, zlib
from pathlib import Path
import numpy as np
import lapse
from frank import tape
from frank.lessons import BY_ID

ROOT = Path(__file__).resolve().parent
RUNS, OUT = ROOT / "runs", ROOT / "footage" / "timelapse"
FPS = 30
SECOND = {1, 2, 3, 4}                       # lessons where only the second frank has enough saved tries
FLY = (4, 5.)                                # frames per try and speed when nothing changes
BEFORE = [(5, 4.), (6, 3.2), (8, 2.4), (11, 1.6)]
AFTER = [(9, 1.8), (6, 3.), (5, 4.)]
SLOTS = 230                                  # tries that fly by, about
MOMENTS = json.loads((ROOT / "moments.json").read_text()) if (ROOT / "moments.json").exists() else {}


def load(L):
    """Every try there is of one lesson, from one frank, in order."""
    second = L in SECOND; T = lapse.practice(L, second, {int(x["id"][-7:]) for x in MOMENTS.get(str(L), []) if x["id"].startswith("lapse/")}) + (lapse.recorded(L, second) if L != 2 and L != 3 and L != 4 else []); seen = {}
    for m in sorted(T, key=lambda m: (m["attempt"], m["tape"])): seen.setdefault(m["id"], lapse.look(m, lapse.CAMS[L]))
    return list(seen.values())


def journey():
    """The real frank only, lessons 1 to 7. Few recordings at the start, then every saved try."""
    T = []
    for L in range(1, 8): T += [lapse.look(m, lapse.CAMS["journey"]) for m in lapse.recorded(L, False) + (lapse.practice(L, False) if L >= 5 else [])]
    return sorted(T, key=lambda m: (m["attempt"], m["tape"]))


KINDS = {8: ["raw", "cooked"], 9: ["new", "one done"], 10: ["ketchup", "mustard"], 12: ["patty", "mustard"]}
FOODS = ["tomato", "lettuce", "pickle"]      # about 10 tries of the same food in a row, else it flickers. the last ones have the food of the moment that comes next
food_of = lambda i: next((k[:-2] for k in json.loads((RUNS / f"{i}.json").read_text())["props"] if k.endswith("_0")), None)


def did(m):
    return bool(m.get("good")) if m["lesson"] >= 7 and "good" in m and m["tape"] else len(m["hits"]) >= BY_ID[m["lesson"]].get("goal", 1)


def ends(m):
    t = m["seconds"] if m["tape"] else m.get("bad"); return m["end"] if m["end"] in ("flipped", "out") else "fine", t


@functools.lru_cache
def KNIFE(): return lapse.knife_rows()


@functools.lru_cache
def STEPS_OF(L): return [dict(m, attempt=m["try"], tape=True, good=lapse.got_it(m)) for m in tape.index(L) if m["seconds"] >= .3]


def tally(T, a, b):
    """What really happened in the saved tries from a to b. Not just the ones shown."""
    if T and T[-1]["lesson"] == 7: T = [m for m in T if m["lesson"] != 7] + [dict(m, attempt=m["try"], tape=True) for m in KNIFE()]      # count all of them, also the ones that didn't fit in memory
    if T and T[-1]["lesson"] in KINDS: T = STEPS_OF(T[-1]["lesson"])
    S = [m for m in T if a <= m["attempt"] <= b]
    if not S: return ""
    n = len(S); fell = sum(ends(m)[0] == "flipped" for m in S); off = sum(ends(m)[0] == "out" for m in S); good = sum(len(m["hits"]) >= BY_ID[m["lesson"]].get("goal", 1) if m["lesson"] < 7 else bool(m.get("good")) for m in S); pc = lambda x: f"{100 * x / n:.0f}%"
    return f"out of {n:,} saved tries here, he falls in {pc(fell)}" + (f", goes off the edge in {pc(off)}" if off else "") + f", and does {"the step he is practising" if S[0]["lesson"] in KINDS else "what he has to"} in {pc(good)}"


def fly(T, a, b, plan, before, after, rng, ban, food=None, kinds=FOODS):
    """The tries between two moments: one per slot, picked so each starts where the last one ended. before and after are the states at both ends."""
    pool = [m for m in T if a < m["attempt"] < b and m["id"] not in ban and m["seen"].mean() > .3]
    if len(pool) < 3: return []
    if len(plan) > len(pool): head, tail = len(AFTER), len(BEFORE); n = max(0, len(pool) - head - tail); plan = plan[:head][:len(pool)] + plan[head:head + n] + (plan[-tail:] if len(pool) > head + tail else [])
    cuts = np.linspace(0, len(pool), len(plan) + 1).astype(int); layers = []
    for x, ((n, v), i, j) in enumerate(zip(plan, cuts[:-1], cuts[1:])):
        win = pool[i:max(j, i + 1)]; block = food and kinds[(kinds.index(food) + (len(plan) - 1 - x) // 10) % len(kinds)]; win = [m for m in win if m.get("food") == block] or win if food else win; one = win[rng.integers(len(win))]; kind = "did" if did(one) else ends(one)[0]; win = [win[x] for x in rng.permutation(len(win))[:40]]; S = []; span = n * v / FPS      # the kind of ending is drawn at random, so what you see fits what really happened
        for m in win:
            end, t = ends(m); last = m["seconds"] - .04
            starts = ({max(0, round(last - span, 2))} if m["tape"] and did(m) and m["lesson"] >= 5 else set()) | {round(x, 2) for x in rng.uniform(0, max(.01, last - span), 6)} | {0.} | ({max(0, round(min(t, last) - span + (0 if m["tape"] else .25), 2))} if end != "fine" else set()) | {max(0, round(h - span * .6, 2)) for h in m["hits"][:3]}
            for s in starts:
                e = min(last, s + span); p, q = int(s * 50), int(e * 50)
                if q - p < 4 or m["seen"][p:q + 1].mean() < .98 or m["face"][p:q + 1].mean() < m["cam"].get("face", -9): continue
                hit = end != "fine" and s <= t <= e + .06; good = [h for h in m["hits"] if s <= h <= e]; fits = (kind == "did" and did(m) and good) or (kind == end and hit) or (kind == end == "fine" and not did(m))
                S.append((m, s, e, p, q, .45 * (1 - m["face"][p:q + 1].mean()) - .9 * bool(fits) + .6 * (span - (e - s)) / span))
        if S: layers.append(((n, v), S))
    if not layers: return []
    st = lambda S, k: tuple(np.array([m[key][x[k]] for x in S for m in [x[0]]]) for key in ("s", "fwd", "up"))
    def step(A, B): return 3 * np.linalg.norm(A[0][:, None] - B[0][None], axis=2) + 1.1 * (1 - A[1] @ B[1].T) + .9 * np.abs(A[2][:, None] - B[2][None])
    cost, back = None, []
    for _, S in layers:
        own = np.array([x[5] for x in S]); head = st(S, 3)
        if cost is None: cost = own + (step(before, head)[0] if before is not None else 0); back.append(None)
        else: c = cost[:, None] + step(st(prev, 4), head); k = c.argmin(0); cost = c.min(0) + own; back.append(k)
        prev = S
    if after is not None: cost = cost + step(st(prev, 4), after)[:, 0]
    k = int(cost.argmin()); path = []
    for (sp, S), b_ in zip(reversed(layers), reversed(back)): path.append((sp, S[k])); k = int(b_[k]) if b_ is not None else 0
    return path[::-1]


def plan(key, ban=(), slots=SLOTS):
    slots = 280 if key in (7, 8) else 260 if key in (10, 12) else slots
    T = journey() if key == "journey" else load(key); M = MOMENTS[str(key)]; by = {m["id"]: m for m in T}; rng = np.random.default_rng(7); ids, frames, codes = [], [], []; idx = {}
    def put(m, t): ids.append(m["id"]) if m["id"] not in idx else None; idx.setdefault(m["id"], len(ids) - 1); frames.append([idx[m["id"]], round(float(t), 3)])
    state = lambda m, t: tuple(m[k][min(int(t * 50), len(m["up"]) - 1)][None] if k != "up" else np.array([m[k][min(int(t * 50), len(m["up"]) - 1)]]) for k in ("s", "fwd", "up"))
    M = [dict(x, m=by[x["id"]]) for x in M]; M.sort(key=lambda x: x["m"]["attempt"]); gaps = [sum(a["m"]["attempt"] < m["attempt"] < b["m"]["attempt"] for m in T) for a, b in zip(M, M[1:])]; w = np.sqrt(np.maximum(gaps, 1)); w = w / w.sum(); w = np.minimum(w, .33) if key == "journey" else w      # the knife took most of the tries, but it can't take most of the video
    for k, x in enumerate(M):
        m = x["m"]; a, z = x["from"], min(x["to"], m["seconds"] - .03); start = len(frames)
        for i in range(int(round((z - a) * FPS))): put(m, a + i / FPS)
        for _ in range(int(round(x.get("hold", 0) * FPS))): put(m, z)
        codes.append(dict(start=start, stop=len(frames), first_try=m["attempt"], last_try=m["attempt"], text=x["text"], moment=True))
        if k + 1 == len(M): break
        nx = M[k + 1]; n = max(len(AFTER) + len(BEFORE) + 4, int(slots * w[k])); start = len(frames)
        path = fly(T, m["attempt"], nx["m"]["attempt"], AFTER + [FLY] * (n - len(AFTER) - len(BEFORE)) + BEFORE, state(m, z), state(nx["m"], nx["from"]), rng, set(ban) | {y["id"] for y in M}, food_of(nx["id"]) if nx["m"]["lesson"] == 7 else nx.get("pan"), KINDS.get(nx["m"]["lesson"], FOODS))
        for (f, v), (q, s, e, *_) in path:
            for i in range(f): put(q, s + (e - s) * i / max(1, f - 1) if f * v / FPS > e - s else s + i * v / FPS)
        if path: codes.append(dict(start=start, stop=len(frames), first_try=path[0][1][0]["attempt"], last_try=path[-1][1][0]["attempt"], text=tally(T, m["attempt"] + 1, nx["m"]["attempt"] - 1), moment=False))
    sec = lambda f: round(f / FPS, 1); second = key in SECOND
    return dict(key=key, ids=ids, frames=frames, codes=[dict({"from": sec(c.pop("start")), "to": sec(c.pop("stop"))}, **c) for c in codes], frank="second" if second else "first", source="practice", first=M[0]["m"]["attempt"], last=M[-1]["m"]["attempt"], had=len(T), moments=len(M), cam=lapse.CAMS[key])


def wild(p):
    """Tries where something flies faster than he could ever throw it. Those never go in."""
    bad = set(); used = {}
    for k, t in p["frames"]: used.setdefault(p["ids"][k], []).append(t)
    for i, ts in used.items():
        r = json.loads((RUNS / f"{i}.json").read_text()); a, b = int(min(ts) * 50), int(max(ts) * 50) + 2
        if r["meta"]["lesson"] >= 8 and lapse.through(r) > .05: bad.add(i); print("his tongue goes through the food in this one, so it's out:", i)
        for q in (r.get("props") or {}).values():
            x = np.array(q["pos"])[max(0, a - 1):b]
            if len(x) > 1 and np.linalg.norm(np.diff(x, axis=0), axis=1).max() * 50 > 9 or len(x) and x[:, 2].max() > 1.6: bad.add(i)
    return bad


def steady(key):
    """Plan it, open the tries, throw out the glitchy ones, and plan again until it's clean."""
    ban = set()
    for _ in range(6):
        p = plan(key, ban); unpack(p["ids"]); bad = wild(p); hand = bad & {x["id"] for x in MOMENTS[str(key)]}
        if hand: print("a moment picked by hand has something flying around:", hand)
        if not bad - hand: return p
        ban |= bad; tidy([i for i in p["ids"]])
    return p


clock = lambda s: f"{int(s // 60)}:{int(s % 60):02d}"


def lines(codes):
    n = lambda c: f"try {c['first_try']:,}" if c["first_try"] == c["last_try"] else f"tries {c['first_try']:,} to {c['last_try']:,}"
    return [f"{clock(c['from'])}, {n(c)}, normal speed: {c['text']}" if c["moment"] else f"{clock(c['from'])} to {clock(c['to'])}, {n(c)}: {c['text']}" for c in codes]


def write_codes(f, title, p):
    who = "the real frank" if p["frank"] == "first" else "a second frank, trained from zero the same way. never mixed with the real one"
    f.write_text("\n".join([f"# {title}", "", f"Who: {who}. {len(p['ids'])} different tries, all real, in order. The tries that fly by are picked so one flows into the next, and play about 5 times faster. The moments are at normal speed. When a try stops the instant he falls, the last frame is held.", "", *(f"- {l}" for l in lines(p["codes"]))]) + "\n")


def _ready(): tape.index = functools.lru_cache(tape.index)      # read the long list once per helper, not once per try


def _open(i):
    f = RUNS / f"{i}.json"
    if f.exists(): return
    m = i.split("/")[1].split("_"); f.parent.mkdir(exist_ok=True); t = f.with_suffix(".tmp")
    for go in range(6):                                                     # the second frank's files get copied over themselves every minute, so a read can land halfway
        try: run = tape.expand(int(m[1][1:]), int(m[2]), second=m[0] == "P2"); break
        except (OSError, ValueError, KeyError, zlib.error):
            if go == 5: raise
            time.sleep(3)
    if lapse.pad(run["meta"]["lesson"], dict(end=run["meta"]["end"], hits=[e["t"] for e in run["meta"]["events"] if e["type"] == "reached"])):
        n = len(run["pos"]); grow = lambda o: o + [o[-1]] * lapse.PAD if isinstance(o, list) and len(o) == n else {k: grow(v) for k, v in o.items()} if isinstance(o, dict) else o; run = {k: v if k == "meta" else grow(v) for k, v in run.items()}
    if "pepper" in (run.get("props") or {}) and (run["meta"]["lesson"] == 9 or run["props"]["pepper"]["pos"][0][2] < -1): run["props"].pop("pepper")          # one shaker now: the second one isn't in the kitchen, only its numbers are left
    t.write_text(json.dumps(run, separators=(",", ":"))); t.replace(f)


def unpack(ids):
    """Practice tries are packed small. Turn the ones we need into run files the stage can play, and tidy up after."""
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3, initializer=_ready) as x: list(x.map(_open, [i for i in ids if i.startswith("lapse/")], chunksize=20))


def tidy(ids):
    for i in ids: i.startswith("lapse/") and (RUNS / f"{i}.json").unlink(missing_ok=True)


def film(key, p, draft=False):
    """Three pieces at once, then glued together."""
    n = len(p["frames"]); at = [0, *[round(n * i / 3) for i in (1, 2)], n]; tmp = ROOT / "video" / ".clips"; tmp.mkdir(parents=True, exist_ok=True); parts = []; run = []
    for i, (a, b) in enumerate(zip(at, at[1:])):
        out = tmp / f"lapse_{key}_{'d' if draft else 'f'}{i}.mp4"; f = out.with_suffix(".json"); f.write_text(json.dumps([dict(ids=p["ids"], frames=p["frames"][a:b], cam=p["cam"], out=str(out), size=[640, 360] if draft else [1920, 1080])])); parts.append(out)
        run.append(subprocess.Popen(["nice", "node", "film.mjs", "--jobs", str(f), *(["--samples", "1"] if draft else [])], cwd=ROOT))
    if any([r.wait() for r in run]): raise SystemExit("filming failed")
    lst = tmp / f"lapse_{key}.txt"; lst.write_text("".join(f"file '{x}'\n" for x in parts)); OUT.mkdir(parents=True, exist_ok=True); out = OUT / f"{NAME(key)}{'_draft' if draft else ''}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)], check=True); return out


NAME = lambda key: "lapse_journey" if key == "journey" else f"lapse_L{key:02d}"
TITLE = lambda key: "from his first step to cutting a tomato" if key == "journey" else "practising the burger: the patty, then the mustard" if key == 12 else BY_ID[key]["title"]


def laps(entry=None, key=None, score=None):
    """footage/timelapse/laps.json: what catalog.py puts on the page."""
    f = OUT / "laps.json"
    try: L = json.loads(f.read_text())
    except (OSError, ValueError): L = []
    if entry: L = [e for e in L if e["file"] != entry["file"]] + [entry]
    if score is not None:
        for e in L: e.update(score=score) if e["moment"] == NAME(key) else None
    order = [NAME(7), "lapse_journey"] + [NAME(i) for i in range(1, 13) if i != 7]; L.sort(key=lambda e: order.index(e["moment"])); f.write_text(json.dumps(L, indent=1)); return L


def entry(key, p):
    who = "The real frank." if p["frank"] == "first" else "This is a second frank, trained from zero the same way, because the real one wasn't saving every try yet."
    return dict(file=f"timelapse/{NAME(key)}.mp4", moment=NAME(key), wide=None, group="time lapses", type="time lapse", title=TITLE(key), what=f"{len(p['ids'])} different tries in order, from try {p['first']:,} to try {p['last']:,}. {who}", why=("You can see him get better with the sound off." if key not in KINDS else "He practises the ketchup and the mustard one at a time, so each try is only one of the two." if key == 10 else "He practises two steps of the burger here: first the patty with the cheese onto the bun, then the mustard on the cheese. These are practice tries, not whole burgers. The whole ones have their own clips." if key == 12 else "He practises this in small steps, so most tries start right at the stove, in the middle of the recipe.") + (" From try 254,000 to 1,227,638 he mostly practises small steps, starting next to the knife, so the numbers there aren't his test score." if key in (7, "journey") else ""),
                watch=[dict(t=c["from"], see=c["text"]) for c in p["codes"] if c["moment"]], timecodes=p["codes"], lesson=7 if key == "journey" else key, tries=p["last"], angle="wide", angle_why="one locked camera, close enough to see what he's doing", slow=1, speed="5x, normal speed for the big moments", posed=False, fact=None, step=None, extra=False, run=None,
                secs=round(len(p["frames"]) / FPS, 1), frank=p["frank"], unfinished=False, before_tongue_fix="partly" if key in (7, "journey") else key not in KINDS, score=None)


def firsts(key):
    T = load(key) if key != "journey" else journey(); goal = lambda m: BY_ID[m["lesson"]].get("goal", 1)
    tests = dict(reaches=lambda m: m["hits"], passes=lambda m: len(m["hits"]) >= goal(m) if m["lesson"] != 7 else m.get("good"), edge=lambda m: m["end"] == "out", stays_up=lambda m: m["seconds"] >= 6 and ends(m)[0] == "fine")
    for k, f in tests.items():
        g = [m for m in T if f(m)]; s = [m for m in g if m["seen"].mean() > .97]; show = lambda m: (m["attempt"], m["id"], round(m["seconds"], 1), [round(h, 1) for h in m["hits"][:8]], m["end"])
        print(k, len(g), "of", len(T), "| first ever saved:", *[show(m) for m in g[:1]], "| in the frame all the way:", *[show(m) for m in s[:3]], "... last:", *[show(m) for m in s[-3:]])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("key"); ap.add_argument("--draft", action="store_true"); ap.add_argument("--film", action="store_true"); ap.add_argument("--firsts", action="store_true"); ap.add_argument("--score", type=int); a = ap.parse_args(); key = a.key if a.key == "journey" else int(a.key)
    if a.firsts: firsts(key)
    elif a.score is not None: laps(key=key, score=a.score)
    else:
        lock = open(ROOT / "video" / ".clips" / "lapse.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)      # two at once would clean up each other's tries
        p = steady(key); print(f"{len(p['frames']) / FPS:.0f} s, {len(p['ids'])} tries, {p['frank']} frank, {p['moments']} moments"); print("\n".join(lines(p["codes"])))
        if a.draft or a.film: print(film(key, p, a.draft))
        if a.film: e = entry(key, p); laps(e); write_codes(OUT / f"{NAME(key)}.md", e["title"], p)
        tidy(p["ids"])
